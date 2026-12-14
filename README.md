![Sound & Track](docs/title.svg)

**English** · [简体中文](README.zh-CN.md)

# Can you hear which corner it is?

[Listen to six seconds](data/v2/audio/02a16a9d92145104.wav) and [look at the track](data/v2/maps/151.png). Which turn is the driver passing at **3.00 seconds**? Give a probability for every numbered turn.

**v2 · 283 real onboard clips · 17 circuits · 31 drivers · 2023–2026.** The release draws from 81 recordings of practice, qualifying and races. Each WAV contains recorded engine sound. [Questions](data/v2/questions.jsonl) · [Answers, video URLs and timestamps](data/v2/pairs.jsonl) · [Drivers and teams](data/v2/coverage.json) · [Metrics](data/v2/metrics.json)

## Astra Medium vs. baselines

**GPT-6.3 Astra (medium) identified the exact turn in 99 of 283 clips.** The correct turn made its top three in 180 clips. Its first choice placed the car in the correct timing sector 153 times.

![All 283 clips. Astra Medium leads Vector, PNG and Random with 34.98% turn Top-1, 63.60% Top-3, 54.06% sector accuracy, 1.975 NLL and 0.799 Brier.](docs/results/overall.svg)

Astra received the map, the original WAV and the English prompt in a fresh context for every question. It returned a probability for every turn. Grouping those probabilities by sector raised sector accuracy to **57.60%**. The chart uses the sector of the top-ranked turn.

<details>
<summary>Compare all five methods on the same 70 clips from 2024</summary>

![2024 only. Astra and Vector tie at 34.29% Top-1. Reference scores 22.86% Top-1, 38.57% Top-3 and 38.57% sector accuracy.](docs/results/reference.svg)

Reference uses labeled 2023 recordings from the same circuit, with a uniform fallback for four missing circuits. Its test set covers only 2024, so this comparison uses the 2024 results for every method.

</details>

[Season trends](#results-by-season) · [Astra run and scores](docs/results/astra-medium.json) · [Baseline scores](data/v2/metrics.json)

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

PNG learns speed profiles from audio and compares them with geometry traced from pixels. Vector receives untimed geometry directly. Random uses a seeded, nearly uniform distribution with random ordering. These three hold out a whole circuit per fold. The baseline probabilities are heuristic and uncalibrated.

To add a method, copy [the template](methods/_template/) to `methods/my_method/`, implement `fit(train)` and `predict(query)`, then run `python -m soundntrack run --method my_method`. Return `Prediction(probabilities=values)` or `Prediction.from_scores(logits)`. The in-process runner is for trusted baselines and reuses the fitted model per fold. Use `blind` for external inference.

## Results by season

![Season accuracy for Astra, Vector, PNG and Random. Astra's turn Top-1 was 48.00% in 2023, 34.29% in 2024, 32.81% in 2025 and 24.32% in 2026.](docs/results/seasons.svg)

Astra's Top-1 fell from **48.00%** in 2023 to **24.32%** in 2026. The circuits, drivers, sessions and audio mixes vary by season, so these results cannot isolate the effect of the 2026 regulations.

## Data and reproduction

Regenerate the figures from the saved scores with `python docs/results/render.py`.

Across all four seasons the set covers 31 driver codes and 15 contemporary team names, including rebrands. Coverage varies by season. Each map contains at least three drivers, at least one absent turn and one turn sampled three or more times. Clips from the same video never overlap. The [curation code](synthesis/curate.py) uses randomized selection with coverage constraints. This is a curated distribution. Timing labels are estimates derived from RPM alignment and location, with uncertainty near cuts and closely spaced turns.

For a byte-checked rebuild, place the original audio files named by YouTube ID in `data/originals/`. The same recording format and decoder are required. [Read the build guide](synthesis/README.md) to add laps and [the v2 notes](docs/v2.md) for alignment and sampling.

```bash
python -m pip install -r synthesis/requirements.txt
python -m synthesis.replay --audio data/originals --out data/replayed
python -m soundntrack verify --data data/replayed
```

The [original 283 clips](data/real/) and [feature pack](data/pilot/) remain available via `--data data/real` and `--data data/pilot`. v2 retains 56 of those clips and adds 227. Treat the releases as overlapping. For historical results and the older ranked submission format see [the pilot](docs/pilot.md) and [the original code](https://github.com/NiJingzhe/soundntrack/tree/2b49892). This is an independent research project.
