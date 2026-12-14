![Sound & Track](docs/title.svg)

**English** · [简体中文](README.zh-CN.md)

# Can you hear which corner it is?

A driver brakes, downshifts and picks up the throttle. Given the circuit map and six seconds of onboard audio, predict **the numbered turn and timing sector at 3.00 seconds**.

**283 real clips · 20 pole laps · 10 circuits · 2023 and 2024.** Every clip comes from a [Formula 1 onboard video](data/pilot/sources.json). No generated engine audio is used. [Listen to the source of the first question](https://www.youtube.com/watch?v=rweng8ZTfm4&t=51s) or [look up any clip by timestamp](data/pilot/index.csv).

| I want to… | Start here |
| --- | --- |
| Train and score on real recording features | [Quick start](#quick-start) |
| Read the dataset or submit predictions | [Data format](#data-format) |
| Play clips, process WAVs or add laps | [Build from recordings](#build-from-recordings) |
| Run my own model | [Add a method](#add-a-method) |

## Quick start

Use Python 3.12 from the repository root. The default CPU workflow retrains the models on **precomputed features from the real clips and maps**. It runs offline after installation. The public repository omits broadcast media and raw telemetry.

```bash
git clone https://github.com/NiJingzhe/soundntrack.git
cd soundntrack
python -m venv .venv
```

Activate with `source .venv/bin/activate` on macOS/Linux or `.venv\Scripts\Activate.ps1` in PowerShell.

```bash
python -m pip install -r requirements.txt
python -m soundntrack verify
python -m soundntrack run --method all
```

Each run writes `config.json`, `predictions.jsonl` and `metrics.json` to `runs/<dataset>/<method>/`. Use `--out` for a separate experiment. Run a single method or rescore a prediction file with the same entry point.

```bash
python -m soundntrack run --method png --param trees=100 --param jobs=1 --out runs/experiment
python -m soundntrack score runs/experiment/png/predictions.jsonl
python -m soundntrack run --method reference --reference-year 2023 --test-year 2024
python -m soundntrack score runs/pilot/reference/predictions.jsonl --year 2024
```

## Pilot results

| Method | Evaluation | Clips | Turn top-1 | Turn top-3 | Sector |
| --- | --- | ---: | ---: | ---: | ---: |
| Uniform expectation | Unseen circuit | 283 | 6.75% | 20.25% | — |
| [PNG + audio](methods/png/) | Unseen circuit | 283 | **28.27%** | 62.19% | 49.47% |
| [Vector + audio](methods/vector/) | Unseen circuit | 283 | 27.92% | 65.37% | 50.53% |
| [Reference retrieval](methods/reference/) | Same circuit, 2023 → 2024 | 143 | 74.13% | 85.31% | 81.12% |

**Unseen circuit.** Each fold holds out one circuit across both years. The PNG model traces the road from the rendered image and estimates speed profiles using curvature and simplified braking and grip limits. ExtraTrees learns to predict those profiles from audio. The vector variant uses untimed geometry directly. The [random baseline](methods/random/) samples numbered turns without replacement. Its single-run score varies around the theoretical expectation.

**Reference retrieval.** This separate task permits labeled recordings from the same circuit in 2023. The method ranks templates by spectral similarity. On the same 143 questions from 2024, the unseen-circuit PNG model gets 41 correct and reference retrieval gets 106. Adjacent clips can overlap. Avoid random clip splits.

[Full results](data/pilot/metrics.json) · [Pilot environment](data/pilot/environment.txt) · [Provenance and limitations](docs/pilot.md)

## Data format

```python
from soundntrack.dataset import Dataset

data = Dataset("data/pilot")
q = data.query(data.ids()[0])
print(q.cached.descriptors.shape, q.cached.profiles.shape)
```

The [feature pack](data/pilot/) contains a 540-value audio descriptor and a 1,920-value spectral template per clip, plus candidate speed profiles with 31 points per turn. The map profile is a physics estimate. Each model receives the selected kind of profile. Feature rows are keyed by ID. [Labels](data/pilot/labels.jsonl) and timestamps are public for reproducibility. Keep test labels, timestamps, source metadata and neighboring clips out of model inputs.

For external models, use one JSON object per question. Supply an integer sector and one to three distinct turn numbers in ranked order. Missing, duplicate and invalid predictions fail validation.

```json
{"id":"0130e729d1a5a8cd","sector":2,"turns":[12,11,13]}
```

## Build from recordings

For playback, direct multimodal inference or a new audio encoder, supply authorized lap recordings in `data/raw/audio/<id>.<ext>`. Match IDs in [sources.json](data/pilot/sources.json). Each recording must include the full timed lap with a little padding. Use an empty output directory.

```bash
python -m pip install -r synthesis/requirements.txt
python -m soundntrack collect timing
python -m soundntrack collect maps
python -m soundntrack build --out data/real
python -m soundntrack verify --data data/real --deep
python -m soundntrack preview --data data/real
python -m soundntrack run --data data/real --method all
```

Open `data/real/demo.html` for the local quiz. For more laps, add a unique source ID, track, year, driver number, session key and lap number to a copy of the catalog. Pass `--sources my_sources.json` consistently to collection, build and deep verification. [Step-by-step guide](synthesis/README.md)

## Add a method

```bash
python -c "import shutil; shutil.copytree('methods/_template','methods/my_method')"
python -m soundntrack run --method my_method --param turn=1
python -m soundntrack score runs/pilot/my_method/predictions.jsonl
```

Implement `Method.fit(train)` and `Method.predict(query)` in the new package. Return `Prediction(sector=1, turns=[1, 2, 3])`. Each training example has a query, turn and sector. The runner instantiates a fresh model for each fold. Set `protocol` to `unseen` or `reference`. Use `query.cached` for precomputed features or `query.image`, `query.audio` and `query.prompt` for the local media workflow. Declare `uses_geometry=True` for vector experiments.

[Method template](methods/_template/) · [Data contract](soundntrack/dataset.py) · [Evaluation loop](soundntrack/runner.py) · [Scoring](soundntrack/score.py)

Run `python -m unittest discover -s tests -v` to test the workflow. This is an independent research project. [Source and reuse notes](docs/pilot.md#sources).
