![Sound & Track](docs/title.svg)

**English** · [简体中文](README.zh-CN.md)

# Can you hear which corner it is?

A driver brakes, downshifts and picks up the throttle. Given the circuit map and six seconds of onboard audio, predict **the numbered turn and timing sector at 3.00 seconds**.

**283 real clips · 20 pole laps · 10 circuits · 2023 and 2024.** Every clip comes from a [Formula 1 onboard video](data/pilot/sources.json). No generated engine audio is used. [Listen to a 6-second WAV](https://raw.githubusercontent.com/NiJingzhe/soundntrack/main/data/real/audio/0130e729d1a5a8cd.wav) · [See its track map](data/real/maps/151.png) · [Watch the source](https://www.youtube.com/watch?v=rweng8ZTfm4&t=51s) · [Clip timestamps](data/pilot/index.csv).

| I want to… | Start here |
| --- | --- |
| Train and score on real recording features | [Quick start](#quick-start) |
| Read the dataset or submit predictions | [Data format](#data-format) |
| Listen or use the maps and WAVs | [Play the benchmark](#play-the-benchmark) |
| Add laps | [Build from recordings](#build-from-recordings) |
| Run my own model | [Add a method](#add-a-method) |

## Quick start

Use Python 3.12 from the repository root. The default CPU workflow retrains the models on **precomputed features from the real clips and maps**. It runs offline after installation. The same 283 samples are included as [WAVs](data/real/audio/) paired with [10 PNG maps](data/real/maps/). A normal clone includes both formats.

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

## Play the benchmark

```bash
python -m soundntrack preview
python -m soundntrack verify --data data/real
python -m soundntrack run --data data/real --method png
```

Open `data/real/demo.html` in a browser to play the quiz offline. The preview uses the included audio and images. No source video, API access or reconstruction step is needed.

Use [questions.jsonl](data/real/questions.jsonl) for blind inference. Each row links a six-second mono PCM16 WAV at 16 kHz to a numbered map. Resolve both paths relative to `data/real/`. The [paired manifest](data/real/pairs.jsonl) adds the turn, sector and original video timestamps for evaluation.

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

data = Dataset("data/real")
q = data.query(data.ids()[0])
print(q.audio, q.image, q.prompt)
# Switch to Dataset("data/pilot") for the same IDs with precomputed features.
```

The [feature pack](data/pilot/) contains a 540-value audio descriptor and a 1,920-value spectral template per clip, plus candidate speed profiles with 31 points per turn. The map profile is a physics estimate. Each model receives the selected kind of profile. Feature rows are keyed by ID. [Labels](data/pilot/labels.jsonl) and timestamps are public for reproducibility. Keep test labels, timestamps, source metadata and neighboring clips out of model inputs.

For external models, use one JSON object per question. Supply an integer sector and one to three distinct turn numbers in ranked order. Missing, duplicate and invalid predictions fail validation.

```json
{"id":"0130e729d1a5a8cd","sector":2,"turns":[12,11,13]}
```

## Build from recordings

To regenerate the dataset or add new laps, supply authorized lap recordings in `data/raw/audio/<id>.<ext>`. Match IDs in [sources.json](data/pilot/sources.json). Each recording must include the full timed lap with a little padding. Use an empty output directory.

```bash
python -m pip install -r synthesis/requirements.txt
python -m soundntrack collect timing
python -m soundntrack collect maps
python -m soundntrack build --out data/rebuilt
python -m soundntrack verify --data data/rebuilt --deep
```

For more laps, add a unique source ID, track, year, driver number, session key and lap number to a copy of the catalog. Pass `--sources my_sources.json` consistently to collection, build and deep verification. [Step-by-step guide](synthesis/README.md)

## Add a method

```bash
python -c "import shutil; shutil.copytree('methods/_template','methods/my_method')"
python -m soundntrack run --method my_method --param turn=1
python -m soundntrack score runs/pilot/my_method/predictions.jsonl
```

Implement `Method.fit(train)` and `Method.predict(query)` in the new package. Return `Prediction(sector=1, turns=[1, 2, 3])`. Each training example has a query, turn and sector. The runner instantiates a fresh model for each fold. Set `protocol` to `unseen` or `reference`. Use `query.cached` for precomputed features or `query.image`, `query.audio` and `query.prompt` with `--data data/real`. Declare `uses_geometry=True` for vector experiments.

[Method template](methods/_template/) · [Data contract](soundntrack/dataset.py) · [Evaluation loop](soundntrack/runner.py) · [Scoring](soundntrack/score.py)

Run `python -m unittest discover -s tests -v` to test the workflow. This is an independent research project. [Source and reuse notes](docs/pilot.md#sources).
