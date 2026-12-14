"""Data contract. Only Query objects enter a method at test time."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

PROBABILITY_PROMPT = (
    "Using only the circuit map and this six-second onboard recording, estimate which "
    "numbered turn the car passes at 3.00 seconds. Treat this question independently. "
    "Return a probability for every numbered turn on the map, in order from T1 to TN. "
    "Each probability must be between 0 and 1 and their sum must be 1. "
    'Return only a JSON object of the form {"probabilities":[p1,...,pN]} with numeric values.'
)

PROMPT = (
    "根据赛道图与 6 秒车载音频，判断第 3.00 秒车辆正经过图中哪个编号弯道，"
    "以及所属计时段。按可能性从高到低给出 1 至 3 个不同弯号。"
    '只返回 JSON，格式为 {"sector":整数,"turns":[整数,...]}。sector 取 1、2 或 3。'
)


@dataclass(frozen=True)
class Features:
    descriptors: np.ndarray
    retrieval: np.ndarray
    profiles: np.ndarray
    sectors: tuple[int, ...]


@dataclass(frozen=True)
class Query:
    image: Path | None
    audio: Path | None
    prompt: str
    geometry: Path | None = None
    cached: Features | None = None


@dataclass(frozen=True)
class Example:
    query: Query
    turn: int
    sector: int


@dataclass(frozen=True)
class Prediction:
    probabilities: list[float]

    @classmethod
    def from_scores(cls, scores):
        scores = np.asarray(scores, dtype=float)
        weights = np.exp(scores - scores.max())
        return cls((weights / weights.sum()).tolist())


def read(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write(path, items):
    with Path(path).open("w", encoding="utf-8", newline="\n") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False, allow_nan=False) + "\n")


def index(path):
    records = read(path)
    result = {r["id"]: r for r in records}
    if not result or len(records) != len(result):
        raise ValueError(f"Empty file or duplicate IDs in {path}")
    return result


class Dataset:
    def __init__(self, root):
        self.root = Path(root)
        self.probabilities_required = (self.root / "protocol.json").is_file()
        self.cached = (self.root / "features.npz").exists()
        if self.cached:
            self.load_features()
        else:
            self.load_media()
        if self.years.keys() != self.questions.keys():
            raise ValueError("Year splits must partition the questions")
        for ident, q in self.questions.items():
            a = self.answers[ident]
            sectors = self.sectors[q["image"]]
            if set(q) != {"id", "image", "audio", "prompt"}:
                raise ValueError(f"Unexpected question fields for {ident}")
            if (
                type(a["turn"]) is not int
                or not 1 <= a["turn"] <= len(sectors)
                or type(a["sector"]) is not int
                or a["sector"] not in (1, 2, 3)
                or a["sector"] != sectors[a["turn"] - 1]
            ):
                raise ValueError(f"Answer outside the map for {ident}")

    def load_features(self):
        labels = index(self.root / "labels.jsonl")
        self.profiles = json.loads((self.root / "profiles.json").read_text(encoding="utf-8"))
        self.years = {i: r["year"] for i, r in labels.items()}
        self.answers = {i: {k: r[k] for k in ("id", "sector", "turn")} for i, r in labels.items()}
        self.questions = {
            i: dict(
                id=i,
                image=r["circuit"],
                audio=None,
                prompt=PROBABILITY_PROMPT if self.probabilities_required else PROMPT,
            )
            for i, r in labels.items()
        }
        self.maps = sorted({q["image"] for q in self.questions.values()})
        self.sectors = {im: self.profiles[im]["sector"] for im in self.maps}
        with np.load(self.root / "features.npz", allow_pickle=False) as pack:
            self.rows = {i: k for k, i in enumerate(pack["ids"].tolist())}
            self.descriptors = pack["descriptors"]
            self.retrieval = pack["retrieval"]
        if (
            self.rows.keys() != labels.keys()
            or self.descriptors.shape != (len(labels), 540)
            or self.retrieval.shape != (len(labels), 1920)
        ):
            raise ValueError("Audio feature and label IDs or dimensions differ")

    def load_media(self):
        self.questions = index(self.root / "questions.jsonl")
        # A release carries only the public pair manifest. Local builds retain
        # extra telemetry and alignment diagnostics under private/.
        self.pairs_path = self.root / "pairs.jsonl"
        if self.pairs_path.is_file():
            self.answers = {
                i: {"id": i, **row["answer"]} for i, row in index(self.pairs_path).items()
            }
        else:
            self.pairs_path = self.root / "private/pairs.jsonl"
            self.answers = index(self.root / "private/answers.jsonl")
        if self.questions.keys() != self.answers.keys():
            raise ValueError("Answer and question IDs differ")
        self.maps = sorted({q["image"] for q in self.questions.values()})
        self.sectors = {
            im: json.loads(self.geometry(im).read_text(encoding="utf-8"))["sector"]
            for im in self.maps
        }
        self.years = {}
        for path in sorted((self.root / "splits").glob("[0-9][0-9][0-9][0-9].txt")):
            for ident in path.read_text(encoding="utf-8").splitlines():
                if ident in self.years:
                    raise ValueError(f"Repeated split entry {ident}")
                self.years[ident] = int(path.stem)

    def geometry(self, im):
        return self.root / "geometry" / (Path(im).stem + ".json")

    def query(self, ident, vector=False):
        q = self.questions[ident]
        if self.cached:
            j = self.rows[ident]
            g = self.profiles[q["image"]]
            cache = Features(
                self.descriptors[j],
                self.retrieval[j],
                np.asarray(g["vector" if vector else "png"]),
                tuple(g["sector" if vector else "png_sector"]),
            )
            return Query(None, None, q["prompt"], cached=cache)
        return Query(
            self.root / q["image"],
            self.root / q["audio"],
            q["prompt"],
            self.geometry(q["image"]) if vector else None,
        )

    def example(self, ident, vector=False):
        a = self.answers[ident]
        return Example(self.query(ident, vector), a["turn"], a["sector"])

    def ids(self, year=None):
        selected = [i for i in self.questions if year is None or self.years[i] == year]
        if not selected:
            raise ValueError(f"No questions for year {year}")
        return selected


def manifests(root, pairs):
    """Finalize a dataset. Private metadata never goes into questions.jsonl."""
    pairs = sorted(pairs, key=lambda p: p["id"])
    if not pairs or len({p["id"] for p in pairs}) != len(pairs):
        raise ValueError("Need nonempty, unique clips")
    (root / "private").mkdir(exist_ok=True)
    (root / "splits").mkdir(exist_ok=True)
    write(root / "private/pairs.jsonl", pairs)
    write(root / "private/answers.jsonl", [dict(id=q["id"], **q["answer"]) for q in pairs])
    write(
        root / "questions.jsonl",
        [{k: q[k] for k in ["id", "image", "audio", "prompt"]} for q in pairs],
    )
    for year in sorted({p["provenance"]["year"] for p in pairs}):
        ids = [p["id"] for p in pairs if p["provenance"]["year"] == year]
        (root / "splits" / f"{year}.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    groups = {
        im: [p["id"] for p in pairs if p["image"] == im]
        for im in sorted({p["image"] for p in pairs})
    }
    (root / "splits" / "by_circuit.json").write_text(
        json.dumps(groups, indent=2) + "\n", encoding="utf-8"
    )
    return Dataset(root)
