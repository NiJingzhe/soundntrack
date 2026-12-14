import json
import runpy
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from soundntrack import harbor
from soundntrack.__main__ import parse
from soundntrack.dataset import Dataset, read
from soundntrack.score import score


class HarborTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = Dataset("data/v2")
        cls.ids = harbor.selected(cls.data, limit=2)

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.tasks = self.root / "tasks"
        self.job = self.root / "job"
        self.output = self.root / "output"
        harbor.export(self.data, self.ids, self.tasks)

    def task(self, ident):
        return self.tasks / harbor.task_name(self.data, ident)

    def test_defaults(self):
        with patch.object(sys, "argv", ["soundntrack", "harbor", "run", "--out", "runs/x"]):
            args = parse()
        self.assertEqual(args.agent, "codex")
        cmd = harbor.command(args.out, args.agent, "openai/example", args.concurrency)
        for value in ("codex", "reasoning_effort=medium", "disable_web_search=true"):
            self.assertIn(value, cmd)
        with self.assertRaises(ValueError):
            harbor.selected(self.data, limit=0)
        with self.assertRaises(ValueError):
            harbor.export(self.data, self.ids, self.tasks)

    def test_isolation(self):
        for ident in self.ids:
            task = self.task(ident)
            q = self.data.query(ident)
            config = tomllib.loads((task / "task.toml").read_text())
            self.assertEqual(config["verifier"]["environment_mode"], "separate")
            self.assertEqual(config["verifier"]["network_mode"], "no-network")
            self.assertEqual(config["environment"]["allowed_hosts"], ["api.openai.com"])
            self.assertEqual(config["environment"]["network_mode"], "allowlist")
            env = task / "environment"
            self.assertEqual({p.name for p in env.iterdir()}, {"map.png", "clip.wav", "Dockerfile"})
            self.assertEqual((env / "clip.wav").read_bytes(), q.audio.read_bytes())
            self.assertEqual((env / "map.png").read_bytes(), q.image.read_bytes())
            prompt = (task / "instruction.md").read_text()
            self.assertIn(q.prompt, prompt)
            self.assertIn(harbor.TIP, prompt)
            self.assertNotIn(ident, prompt)
            self.assertNotIn(ident, task.name)

    def verifier(self, ident):
        tests = self.task(ident) / "tests"
        with patch.object(sys, "path", [str(tests), *sys.path]), patch.dict(sys.modules):
            verify = runpy.run_path(str(tests / "verify.py"))["verify"]
        return verify, json.loads((tests / "truth.json").read_bytes())

    def test_invalid_submission(self):
        verify, truth = self.verifier(self.ids[0])
        n = len(truth["sectors"])
        path = self.root / "answer.json"
        empty = dict(valid=0, top1=0, top3=0, sector=0)
        self.assertEqual(verify(path, truth), empty)
        for bad in (
            "broken",
            json.dumps({"probabilities": [1]}),
            json.dumps({"probabilities": [0] * n}),
            json.dumps({"probabilities": [True] + [0] * (n - 1)}),
            json.dumps({"probabilities": [1 / n] * n, "turn": 1}),
        ):
            path.write_text(bad)
            self.assertEqual(verify(path, truth), empty)

    def trial(self, ident, suffix):
        name = self.task(ident).name
        trial = self.job / (name + "__" + suffix)
        artifact = trial / "artifacts/logs/artifacts/answer.json"
        artifact.parent.mkdir(parents=True)
        verify, truth = self.verifier(ident)
        n = len(truth["sectors"])
        p = [1 / n] * n
        artifact.write_text(json.dumps(dict(probabilities=p)))
        rewards = verify(artifact, truth)
        result = dict(task_name=name, exception_info=None, verifier_result=dict(rewards=rewards))
        (trial / "result.json").write_text(json.dumps(result))
        return dict(id=ident, probabilities=p)

    def test_one_trial_per_item(self):
        rows = [self.trial(self.ids[0], "one")]
        with self.assertRaisesRegex(ValueError, "1 of 2"):
            harbor.collect(self.data, self.ids, self.job, self.output)
        rows.append(self.trial(self.ids[1], "two"))
        harbor.collect(self.data, self.ids, self.job, self.output)
        self.assertEqual(read(self.output / "predictions.jsonl"), rows)
        self.assertEqual(
            json.loads((self.output / "metrics.json").read_bytes()),
            score(self.data, rows, self.ids),
        )
        self.trial(self.ids[1], "again")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            harbor.collect(self.data, self.ids, self.job, self.output)
