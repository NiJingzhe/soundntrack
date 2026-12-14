import math
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from soundntrack.blind import blind
from soundntrack.compare import compare
from soundntrack.dataset import PROBABILITY_PROMPT, Dataset, read
from soundntrack.score import score, validate


class ProbabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = Dataset("data/v2")

    def test_strict(self):
        for bad in (
            [],
            [0.5, 0.4],
            [1.1, -0.1],
            [0, True],
            [0, float("nan")],
            [float("inf"), 0],
            ["0", 1],
            {"1": 1},
        ):
            with self.assertRaises(ValueError):
                validate(bad, 2)
        i = self.data.ids()[0]
        with self.assertRaises(ValueError):
            score(self.data, [dict(id=i)], [i])

    def test_paired_change(self):
        ids = self.data.ids()
        perfect, wrong = [], []
        for ident in ids:
            n = len(self.data.sectors[self.data.questions[ident]["image"]])
            target = self.data.answers[ident]["turn"] - 1
            p = [int(i == target) for i in range(n)]
            perfect.append(dict(id=ident, probabilities=p))
            wrong.append(dict(id=ident, probabilities=p[1:] + p[:1]))
        change = compare(self.data, wrong, perfect[::-1], ids)
        self.assertEqual(change["top1"]["ci95_pp"], [100, 100])
        self.assertEqual(change["top1"]["gained"], len(ids))
        self.assertEqual(change["top1"]["lost"], 0)
        with self.assertRaises(ValueError):
            compare(self.data, wrong, perfect[1:], ids)

    def test_metrics(self):
        d = self.data
        i = d.ids()[0]
        n = len(d.sectors[d.questions[i]["image"]])
        p = [0.0] * n
        p[d.answers[i]["turn"] - 1] = 1.0
        stats = score(d, [dict(id=i, probabilities=p)], [i])
        for k in ("top1", "top3", "sector", "sector_marginal"):
            self.assertEqual(stats[k], 1)
        for k in ("nll", "brier"):
            self.assertEqual(stats[k], 0)
        uniform = score(d, [dict(id=i, probabilities=[1 / n] * n)], [i])
        self.assertAlmostEqual(uniform["nll"], math.log(n), places=5)
        self.assertAlmostEqual(uniform["brier"], 1 - 1 / n, places=5)

    def test_blind(self):
        d = self.data
        i = d.ids()[0]
        n = len(d.sectors[d.questions[i]["image"]])
        script = f"""
import json, sys
from pathlib import Path
assert sorted(p.name for p in Path.cwd().iterdir()) == ['clip.wav','map.png']
assert sys.stdin.read() == {PROBABILITY_PROMPT!r}
print(json.dumps(dict(probabilities=[1/{n}]*{n})))
"""
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp, patch.object(d, "ids", return_value=[i]):
            command = [sys.executable, "-c", script]
            dest = Path(tmp) / "one"
            self.assertEqual(blind(d, dest, command)["n"], 1)
            self.assertEqual(read(dest / "predictions.jsonl")[0]["id"], i)
            with self.assertRaises(FileExistsError):
                blind(d, dest, command)

    def test_release(self):
        data = self.data
        self.assertEqual(len(data.ids()), 283)
        self.assertEqual(set(data.years.values()), {2023, 2024, 2025, 2026})
        self.assertTrue(PROBABILITY_PROMPT.isascii())
        self.assertEqual({q["prompt"] for q in data.questions.values()}, {PROBABILITY_PROMPT})
        pairs = read(data.pairs_path)
        windows = defaultdict(list)
        for row in pairs:
            p = row["provenance"]
            self.assertEqual(
                round(p["clip_end_s"] * 16000) - round(p["clip_start_s"] * 16000), 96000
            )
            windows[p["video"]].append((p["clip_start_s"], p["clip_end_s"]))
        for source in windows.values():
            intervals = sorted(source)
            for (_, end), (start, _) in zip(intervals, intervals[1:]):
                self.assertLessEqual(end, start)
        codes = {row["provenance"]["code"] for row in pairs}
        self.assertEqual(
            codes,
            set(
                "VER NOR PIA RUS SAI HAM MAG LAW ALB BEA CAM PER GAS LEC HAD STR COL ZHO ALO ANT HUL BOR TSU OCO LIN DOO DEV HIR RIC SAR BOT".split()
            ),
        )
        self.assertEqual(len({r["provenance"]["team"] for r in pairs}), 15)
        for im in data.maps:
            rows = [r for r in pairs if r["image"] == im]
            bins = Counter(r["answer"]["turn"] for r in rows)
            self.assertLess(len(bins), len(data.sectors[im]))
            self.assertGreater(max(bins.values()), 2)
            self.assertGreaterEqual(len({r["provenance"]["code"] for r in rows}), 3)
