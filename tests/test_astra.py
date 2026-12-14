import hashlib
import json
import unittest
from pathlib import Path

from soundntrack.compare import compare
from soundntrack.dataset import Dataset, read
from soundntrack.harbor import TIP
from soundntrack.score import score


class PairedReportTests(unittest.TestCase):
    def test_published_scores(self):
        root = Path("docs/results")
        data = Dataset("data/v2")
        ids = data.ids()
        distributions = []
        for name in ["astra-medium", "astra-agentic"]:
            report = json.loads((root / f"{name}.json").read_bytes())
            path = root / f"{name}.jsonl"
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), report["config"]["prediction_sha256"]
            )
            predictions = read(path)
            self.assertEqual(score(data, predictions, ids), report["metrics"])
            distributions.append(predictions)
        self.assertEqual(compare(data, *distributions, ids), report["comparison"])
        self.assertEqual(report["config"]["tip"], TIP)
        usage = read(root / "astra-tools.jsonl")
        self.assertCountEqual([r["id"] for r in usage], ids)
        self.assertEqual(sum(r["calls"] for r in usage), report["usage"]["calls"])
        self.assertEqual(sum(r["successful"] for r in usage), report["usage"]["successful"])
