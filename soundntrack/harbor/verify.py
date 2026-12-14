"""Runs in a separate Harbor verifier with only the published answer artifact."""

import json
from pathlib import Path

from score import evaluate_turn


def verify(artifact, truth):
    reward = {"valid": 0, "top1": 0, "top3": 0, "sector": 0}
    try:
        if not artifact.is_file() or artifact.stat().st_size > 65536:
            return reward
        obj = json.loads(artifact.read_bytes())
        if not isinstance(obj, dict) or set(obj) != {"probabilities"}:
            return reward
        metrics = evaluate_turn(obj["probabilities"], truth["sectors"], truth["answer"])
    except (ValueError, OSError, RecursionError):
        return reward
    return dict(valid=1, **{k: int(metrics[k]) for k in ("top1", "top3", "sector")})


if __name__ == "__main__":
    truth = json.loads(Path(__file__).with_name("truth.json").read_bytes())
    rewards = verify(Path("/logs/artifacts/answer.json"), truth)
    Path("/logs/verifier/reward.json").write_text(json.dumps(rewards) + "\n")
