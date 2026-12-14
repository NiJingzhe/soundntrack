import tempfile
import unittest
from pathlib import Path

from soundntrack.__main__ import parameters
from soundntrack.dataset import Dataset, read
from soundntrack.export import export
from soundntrack.runner import available, evaluate, folds
from soundntrack.score import score
from soundntrack.verify import verify


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.media = Dataset("data/v2")
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        export(cls.media, Path(tmp.name))
        cls.data = Dataset(tmp.name)

    def test_sample(self):
        verify(self.data)
        self.assertEqual(len(self.data.ids()), 283)
        q = self.data.query(self.data.ids()[0])
        self.assertIsNone(q.geometry)
        self.assertFalse(hasattr(q, "turn"))
        self.assertEqual(q.cached.descriptors.shape, (540,))
        self.assertIsNone(q.audio)

    def test_media_matches_feature_pack(self):
        media = self.media
        self.assertFalse(media.cached)
        self.assertEqual(media.ids(), self.data.ids())
        self.assertEqual(media.answers, self.data.answers)
        self.assertEqual(media.years, self.data.years)
        self.assertEqual(media.maps, self.data.maps)
        self.assertEqual(len(media.maps), 17)
        wavs = set()
        maps = set()
        for ident in media.ids():
            q = media.query(ident)
            self.assertIsNone(q.cached)
            self.assertEqual(q.audio.name, ident + ".wav")
            self.assertEqual(q.image, media.root / self.data.questions[ident]["image"])
            wavs.add(q.audio)
            maps.add(q.image)
        self.assertEqual(wavs, set((media.root / "audio").glob("*.wav")))
        self.assertEqual(maps, set((media.root / "maps").glob("*.png")))

    def test_protocols(self):
        data = self.data
        for mode in ("unseen", "reference"):
            tested = []
            for train, test in folds(data, mode, 2023, 2024):
                self.assertTrue(set(train).isdisjoint(test))
                train_maps = {data.questions[i]["image"] for i in train}
                test_maps = {data.questions[i]["image"] for i in test}
                self.assertEqual(len(test_maps), 1)
                if mode == "unseen":
                    self.assertTrue(test_maps.isdisjoint(train_maps))
                else:
                    if train:
                        self.assertEqual(train_maps, test_maps)
                        self.assertEqual({data.years[i] for i in train}, {2023})
                    else:
                        self.assertFalse(
                            any(
                                data.questions[i]["image"] == next(iter(test_maps))
                                for i in data.ids(2023)
                            )
                        )
                tested.extend(test)
            self.assertCountEqual(tested, data.ids(2024 if mode == "reference" else None))
        with self.assertRaises(ValueError):
            list(folds(data, "reference", 2024, 2023))

    def test_invalid_predictions(self):
        data = self.data
        perfect = []
        for i, a in data.answers.items():
            n = len(data.sectors[data.questions[i]["image"]])
            p = [0.0] * n
            p[a["turn"] - 1] = 1.0
            perfect.append(dict(id=i, probabilities=p))
        self.assertEqual(score(data, perfect, data.ids())["joint"], 1)
        for bad in [perfect[1:], perfect[1:] + perfect[1:2]]:
            with self.assertRaises(ValueError):
                score(data, bad, data.ids())
        for patch in [dict(probabilities=[]), dict(extra=True), dict(probabilities=[1])]:
            with self.assertRaises(ValueError):
                score(data, [perfect[0] | patch] + perfect[1:], data.ids())

    def test_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("png", "vector", "random", "reference"):
                self.assertIn(name, available())
                options = parameters(["trees=4", "jobs=1"]) if name in ("png", "vector") else {}
                result = evaluate(self.data, name, Path(tmp), options)
                preds = read(Path(tmp) / name / "predictions.jsonl")
                ids = self.data.ids(2024 if name == "reference" else None)
                self.assertEqual(result["n"], len(ids))
                self.assertEqual(score(self.data, preds, ids)["top1"], result["top1"])
