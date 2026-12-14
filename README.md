![Sound & Track](docs/title.svg)

**English** · [简体中文](README.zh-CN.md)

# Can you hear which corner it is?

[Listen to six seconds](data/v2/audio/02a16a9d92145104.wav) and [look at the track](data/v2/maps/151.png). Which turn is the driver passing at **3.00 seconds**? Give a probability for every numbered turn.

**v2 · 283 real onboard clips · 17 circuits · 31 drivers · 2023–2026.** The release draws from 81 recordings of practice, qualifying and races. Each WAV contains recorded engine sound. [Questions](data/v2/questions.jsonl) · [Answers, video URLs and timestamps](data/v2/pairs.jsonl) · [Drivers and teams](data/v2/coverage.json) · [Metrics](data/v2/metrics.json)

## Quick start

Use Python 3.12 in a virtual environment. A normal clone includes the WAVs and PNGs.

```bash
git clone https://github.com/NiJingzhe/soundntrack.git
cd soundntrack
python -m pip install -r requirements.txt
python -m soundntrack verify
python -m soundntrack preview
python -m soundntrack run --method all
python -m soundntrack score runs/v2/png/predictions.jsonl
```

Open `data/v2/demo.html` to play. The demo contains answers. Each run writes configuration, predictions and metrics to `runs/<dataset>/<method>/`.

```python
from soundntrack.dataset import Dataset

data = Dataset("data/v2")
question = data.query(data.ids()[0])
print(question.image, question.audio, question.prompt)
```

## Independent evaluation

Use a fresh context for each question. Each model sees only one PNG, one WAV and the [English prompt](soundntrack/dataset.py). Never use other test items, turn quotas, answer files, source lookup or shared prediction state. The public set is for development. Keep scored test sources and labels private.

```bash
python -m soundntrack blind --out runs/blind01 --adapter python /absolute/path/to/adapter.py
python -m soundntrack run --method png --param trees=100 --out runs/experiment
python -m soundntrack run --method reference --reference-year 2025 --test-year 2026
```

The blind runner shuffles the items. For each one it starts the adapter in a fresh directory containing `map.png` and `clip.wav`, writes the prompt to stdin, and expects a single JSON object on stdout with one field, `probabilities`. Its value is an array of N numbers from T1 through TN. They must be finite, in [0,1], and sum to one within 1e−6. The controller adds the ID, records each answer before continuing and scores only at the end. Use a new output directory each time. A fresh process cannot prevent access to shared files or remote conversation history. Use an isolated worker for untrusted code.

The offline scorer expects exactly one JSONL row per selected ID with fields `id` and `probabilities`. Use `--year 2026` on both blind and score to select only that year. Top‑1 and Top‑3 rank probabilities, breaking ties by smaller turn number. Sector uses the top turn. `sector_marginal` instead sums probabilities within each sector. NLL averages −ln(max(p_true, 1e−15)). Brier averages the sum of squared errors over all turns against the one-hot target. Lower is better for both losses.

## Baselines

| Method | Clips | Turn Top‑1 | Turn Top‑3 | Sector | NLL ↓ | Brier ↓ |
|---|---:|---:|---:|---:|---:|---:|
| png | 283 | 20.85% | 52.30% | 42.05% | 2.364 | 0.886 |
| random | 283 | 6.36% | 19.79% | 35.69% | 2.714 | 0.933 |
| reference | 70 | 22.86% | 38.57% | 38.57% | 2.859 | 0.888 |
| vector | 283 | 21.91% | 55.48% | 43.46% | 2.338 | 0.882 |

PNG learns speed profiles from audio and compares them with geometry traced from pixels. Vector receives untimed geometry directly. Random uses a seeded, nearly uniform distribution with random ordering. These three hold out a whole circuit per fold. Reference uses labeled audio from the same circuit in 2023 to identify turns in 2024, with a uniform fallback for four missing circuits. It has a different test population. The probabilities are heuristic and uncalibrated. [See results per season and track](data/v2/metrics.json).

To add a method, copy [the template](methods/_template/) to `methods/my_method/`, implement `fit(train)` and `predict(query)`, then run `python -m soundntrack run --method my_method`. Return `Prediction(probabilities=values)` or `Prediction.from_scores(logits)`. The in-process runner is for trusted baselines and reuses the fitted model per fold. Use `blind` for external inference.

## Data and reproduction

| Season | Clips | Drivers | Team names |
|---|---:|---:|---:|
| 2023 | 75 | 18 | 10 |
| 2024 | 70 | 15 | 9 |
| 2025 | 64 | 12 | 9 |
| 2026 | 74 | 17 | 9 |

Across all four seasons the set covers 31 driver codes and 15 contemporary team names, including rebrands. Coverage varies by season. Each map contains at least three drivers, at least one absent turn and one turn sampled three or more times. Clips from the same video never overlap. The [curation code](synthesis/curate.py) uses randomized selection with coverage constraints. This is a curated distribution. Timing labels are estimates derived from RPM alignment and location, with uncertainty near cuts and closely spaced turns.

For a byte-checked rebuild, place the original audio files named by YouTube ID in `data/originals/`. The same recording format and decoder are required. [Read the build guide](synthesis/README.md) to add laps and [the v2 notes](docs/v2.md) for alignment and sampling.

```bash
python -m pip install -r synthesis/requirements.txt
python -m synthesis.replay --audio data/originals --out data/replayed
python -m soundntrack verify --data data/replayed
```

The [original 283 clips](data/real/) and [feature pack](data/pilot/) remain available via `--data data/real` and `--data data/pilot`. v2 retains 56 of those clips and adds 227. Treat the releases as overlapping. For historical results and the older ranked submission format see [the pilot](docs/pilot.md) and [the original code](https://github.com/NiJingzhe/soundntrack/tree/2b49892). This is an independent research project.
