"""Create self-contained Harbor tasks from the benchmark's real media."""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from ..dataset import write
from ..score import evaluate_turn, score

HERE = Path(__file__).resolve().parent
TIP = "You may use tools to analyze the provided map and recording. Pay particular attention to racing physics."
ARTIFACT = "/logs/artifacts/answer.json"


def selected(data, year=None, limit=None):
    if data.cached:
        raise ValueError("Harbor requires original WAV and PNG files.")
    ids = data.ids(year)
    if limit is not None and not 1 <= limit <= len(ids):
        raise ValueError(f"Select between 1 and {len(ids)} questions.")
    return ids[:limit]


def task_name(data, ident):
    q = data.query(ident)
    digest = hashlib.sha256(ident.encode())
    for path in (q.audio, q.image):
        digest.update(path.read_bytes())
    return "snd-" + digest.hexdigest()[:16]


def export(data, ids, out):
    if out.exists():
        raise ValueError(f"Choose a new task directory. {out} already exists.")
    for ident in ids:
        q = data.query(ident)
        folder = out / task_name(data, ident)
        env = folder / "environment"
        tests = folder / "tests"
        solution = folder / "solution"
        env.mkdir(parents=True)
        tests.mkdir()
        solution.mkdir()
        shutil.copyfile(HERE / "task.toml", folder / "task.toml")
        shutil.copyfile(HERE / "Dockerfile", env / "Dockerfile")
        shutil.copyfile(q.image, env / "map.png")
        shutil.copyfile(q.audio, env / "clip.wav")
        instruction = (
            f"{q.prompt}\n\n"
            "Use only /app/map.png and /app/clip.wav. No external lookup or other examples. "
            f"Write your JSON object to {ARTIFACT}.\n\n"
            f"## Tips\n\n{TIP}\n"
        )
        (folder / "instruction.md").write_text(instruction, encoding="utf-8", newline="\n")
        sectors = data.sectors[data.questions[ident]["image"]]
        answer = {k: data.answers[ident][k] for k in ("turn", "sector")}
        truth = {"sectors": sectors, "answer": answer}
        (tests / "truth.json").write_text(json.dumps(truth), encoding="utf-8")
        for file in [HERE / "test.sh", HERE / "verify.py", HERE.parent / "score.py"]:
            shutil.copyfile(file, tests / file.name)
        one_hot = [int(i + 1 == answer["turn"]) for i in range(len(sectors))]
        oracle = json.dumps({"probabilities": one_hot})
        (solution / "solve.sh").write_text(
            f"#!/bin/bash\nset -eu\necho '{oracle}' > {ARTIFACT}\n",
            encoding="utf-8",
            newline="\n",
        )
        for script in (tests / "test.sh", solution / "solve.sh"):
            script.chmod(0o755)
    print(f"Wrote {len(ids)} Harbor tasks to {out}", flush=True)


def command(out, agent, model, concurrency):
    if concurrency < 1:
        raise ValueError("--concurrency must be positive.")
    args = [
        "harbor",
        "run",
        "--path",
        str(out / "tasks"),
        "--agent",
        agent,
        "--n-concurrent",
        str(concurrency),
        "--jobs-dir",
        str(out),
        "--job-name",
        "job",
        "--max-retries",
        "0",
    ]
    if agent == "codex":
        if not model:
            raise ValueError("Specify --model openai/<model> for Codex.")
        args += [
            "--model",
            model,
            "--agent-kwarg",
            "reasoning_effort=medium",
            "--agent-kwarg",
            "disable_web_search=true",
        ]
    return args


def collect(data, ids, job, out):
    """Recompute every reward locally and require a complete, single-attempt run."""
    expected = {task_name(data, ident): ident for ident in ids}
    predictions = {}
    for path in sorted(job.glob("*/result.json")):
        trial = json.loads(path.read_bytes())
        name = trial["task_name"]
        if name not in expected or expected[name] in predictions:
            raise ValueError(f"Unexpected or duplicate trial {name}")
        ident = expected[name]
        if trial.get("exception_info") or not trial.get("verifier_result"):
            raise ValueError(f"Failed trial {name}. Check {path}.")
        rewards = trial["verifier_result"]["rewards"]
        if not rewards or rewards.get("valid") != 1:
            raise ValueError(f"Missing or invalid prediction for {name}")
        artifact = path.parent / "artifacts" / ARTIFACT.lstrip("/")
        obj = json.loads(artifact.read_bytes())
        if not isinstance(obj, dict) or set(obj) != {"probabilities"}:
            raise ValueError(f"Unexpected output for {name}")
        sectors = data.sectors[data.questions[ident]["image"]]
        row = evaluate_turn(obj["probabilities"], sectors, data.answers[ident])
        if any(row[k] != rewards.get(k) for k in ("top1", "top3", "sector")):
            raise ValueError(f"Verifier mismatch for {name}")
        predictions[ident] = dict(id=ident, **obj)
    if len(predictions) != len(ids):
        raise ValueError(f"Found {len(predictions)} of {len(ids)} valid trials in {job}")
    rows = [predictions[i] for i in ids]
    metrics = score(data, rows, ids)
    out.mkdir(exist_ok=True, parents=True)
    write(out / "predictions.jsonl", rows)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if not isinstance(v, dict)}))


def main(data, args):
    ids = selected(data, args.year, args.limit)
    if args.action == "export":
        return export(data, ids, args.out)
    if args.action == "score":
        return collect(data, ids, args.job, args.out)
    cmd = command(args.out, args.agent, args.model, args.concurrency)
    if args.out.exists():
        raise ValueError("Choose a new --out directory for each run.")
    export(data, ids, args.out / "tasks")
    subprocess.run(cmd, check=True)
    collect(data, ids, args.out / "job", args.out)
