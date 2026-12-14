![Sound & Track](docs/title.svg)

**English** · [简体中文](README.zh-CN.md)

# Can you hear which corner it is?

[Listen to six seconds](data/v2/audio/02a16a9d92145104.wav) and [look at the track](data/v2/maps/151.png). Which turn is the driver passing at **3.00 seconds**? Give a probability for every numbered turn.

**v2 · 283 real onboard clips · 17 circuits · 31 drivers · 2023–2026.** The release draws from 81 recordings of practice, qualifying and races. Each WAV contains recorded engine sound. [Questions](data/v2/questions.jsonl) · [Answers, video URLs and timestamps](data/v2/pairs.jsonl) · [Drivers and teams](data/v2/coverage.json) · [Metrics](data/v2/metrics.json)

[Run with Harbor and Codex](#harbor-and-codex) · [Try the baselines](#quick-start) · [Add a method](#add-a-method)

## Does Python help GPT-6.3 Astra?

**Astra Medium identified 182 of 283 turns with Python and a racing-physics tip, up from 99 with direct answers.** Top-1 increased on all 17 circuits. The tool-assisted run got 103 previously missed turns right and lost 20 previous hits. Top-3 rose from 180 to 253 hits and timing sector from 153 to 209.

![Direct vs. tool-assisted on the same 283 clips. Top-1 improved from 34.98% to 64.31%, Top-3 from 63.60% to 89.40% and sector from 54.06% to 73.85%.](docs/results/paired.svg)

Both runs used fresh native Codex subagents with the same model, medium reasoning, PNG and native WAV input. The direct run allowed arithmetic to normalize probabilities. The second added the [English physics tip](#harbor-and-codex) and local Python. All 283 questions used Python, with 434 successful calls. This measures the combined change. The 95% intervals resample whole circuits 20,000 times and describe variation across circuits in this public set.

The subagents used separate folders with access restricted by instruction. The Docker tasks below use isolated file inputs. These scores come from the native subagent runs. [Run details](docs/results/astra-agentic.json) · [Python calls per question](docs/results/astra-tools.jsonl) · [Direct predictions](docs/results/astra-medium.jsonl) · [Tool-assisted predictions](docs/results/astra-agentic.jsonl)

```bash
python -m soundntrack score docs/results/astra-agentic.jsonl
python -m soundntrack compare docs/results/astra-medium.jsonl docs/results/astra-agentic.jsonl
```

## Direct Astra Medium vs. baselines

**GPT-6.3 Astra (medium) identified the exact turn in 99 of 283 clips.** The correct turn made its top three in 180 clips. Its first choice placed the car in the correct timing sector 153 times.

The **PNG** baseline traces the circuit from the image. **Vector** reads the track coordinates directly. Both use the same audio model, so comparing them shows how much the map-reading step matters.

![All 283 clips. Astra Medium leads Vector, PNG and Random with 34.98% turn Top-1, 63.60% Top-3, 54.06% sector accuracy, 1.975 NLL and 0.799 Brier.](docs/results/overall.svg)

The vertical bars show accuracy. Higher is better. The horizontal bars score the probabilities. **NLL** penalizes assigning little probability to the true turn. **Brier** adds up the squared errors across all turns. Lower is better for both. Compare methods within each metric, since the two scales differ.

The chart uses the sector of the top-ranked turn. Adding the probabilities of all turns in each sector raised Astra’s sector accuracy to **57.60%**.

**Why a second chart?** Reference uses labeled 2023 clips to predict 2024 turns. Only 70 of the 283 questions are from 2024, so the comparison below scores all five methods on those same 70 clips.

<details>
<summary>Compare all five methods on the same 70 clips from 2024</summary>

![2024 only. Astra and Vector tie at 34.29% Top-1. Reference scores 22.86% Top-1, 38.57% Top-3 and 38.57% sector accuracy.](docs/results/reference.svg)

Four circuits lacked 2023 examples. Reference assigned each turn equal probability on those circuits.

</details>

[Astra inputs and output](#astra-inputs-and-output) · [How the baselines work](#how-the-baselines-work) · [Season trends](#results-by-season) · [Astra scores](docs/results/astra-medium.json) · [Baseline scores](data/v2/metrics.json)

## Astra inputs and output

Try this [six-second WAV](data/v2/audio/22eaf969b278e3f2.wav) with its [ten-turn PNG](data/v2/maps/19.png). Each Astra call receives the image, the audio itself and the [English prompt](soundntrack/dataset.py) in a fresh context. The waveform below marks 3.00 seconds for the reader. Astra gets no telemetry, answer choices beyond the map, or earlier laps.

![One Astra Medium example. The English prompt asks which turn the car passes at 3.00 seconds. The model assigns all ten turns probabilities, with T9 highest at 73.5%.](docs/results/astra.svg)

Return **one JSON object** containing only `probabilities`. Include one number in [0, 1] per numbered turn, in order from T1 to TN, summing to 1. The controller adds the question ID. The scorer derives the ranked turns and timing sector. In this example the ninth number, 0.735, makes **T9** the top prediction. The [recorded answer](data/v2/pairs.jsonl) is T9.

## How the baselines work

**Only audio features enter the regression trees.** The map supplies a training target for the labeled turn and a set of candidate curves at test time.

![Training and inference for PNG and Vector. The trees map 540 audio features to a 31-point speed curve. On a held-out track the model compares this curve with every simulated turn.](docs/results/baseline.svg)

1. **Read the circuit.** [PNG](methods/png/pixels.py) identifies numbered markers, follows the colored track and converts pixels to meters using the scale bar. [Vector](methods/vector/) reads the underlying coordinates and marker positions. Both use curvature, grip, braking and acceleration limits to [simulate speed](methods/_physics.py) around each turn. These curves contain no measured lap speeds.
2. **Train on other circuits.** Split each [recording](methods/_features.py) into twelve half-second windows. Summarize frequency-band energy and pitch to get 540 features. The labeled turn selects a target curve of 31 speeds spaced 0.2 seconds apart. Each tree splits on audio features and stores the average target curve at each leaf. ExtraTrees averages the predictions of 220 regression trees.
3. **Match a new recording.** Compare the predicted curve with every candidate using speed, speed relative to the mean and changes between samples. Smaller errors get more probability through softmax. On the same example, PNG favors **T7 (17.50%)** over the true **T9 (10.31%)**. The figure shows two curves for clarity. All ten were scored. [Example data](docs/results/example.json)

[Random](methods/random/) gives a seeded random ordering with nearly uniform probabilities. [Reference](methods/reference/) compares the test clip’s spectrum with labeled recordings from the same circuit in the earlier season. It keeps the best similarity for each turn. The baseline probabilities are uncalibrated.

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

## Harbor and Codex

[Download all 283 Harbor tasks](https://github.com/NiJingzhe/soundntrack/releases/download/harbor-v2/soundntrack-v2-harbor.zip) · [Release and SHA-256](https://github.com/NiJingzhe/soundntrack/releases/tag/harbor-v2)

The ZIP unpacks to `tasks/` for direct use with `harbor run -p tasks`. The commands below build the same tasks from the repository.

Each [Harbor task](https://docs.harborframework.com/tasks/overview) contains one real recording and its map. **Codex** is the default harness. The agent gets ten minutes, medium reasoning and an English tip.

> You may use tools to analyze the provided map and recording. Pay particular attention to racing physics.

Use Linux or WSL with Docker and Compose. From the cloned repository, after installing the quick start dependencies, try the two-question oracle check. It uses the answer key to test the pipeline and needs no model credentials.

```bash
python -m pip install harbor==0.28.0
python -m soundntrack harbor run --agent oracle --limit 2 --out runs/check
```

For model inference, configure `OPENAI_API_KEY` in the host environment and set `MODEL` to an API model you can use with Codex, in `openai/<model>` format. The full run makes 283 independent agent trials. Add `--limit 2` for a small pilot and use a fresh output directory each time.

```bash
python -m soundntrack harbor run --model "$MODEL" --out runs/codex
python -m soundntrack score runs/codex/predictions.jsonl
```

The container provides `/app/map.png`, `/app/clip.wav`, Codex CLI and Python with NumPy, SciPy, SoundFile, Pillow, Matplotlib and OpenCV. Codex works with files through tools. The agent can reach the OpenAI API. Web search is disabled. A separate offline verifier reads `/logs/artifacts/answer.json` and scores validity, Turn Top-1, Turn Top-3 and sector. The local collector checks each reward and writes `predictions.jsonl` and `metrics.json` only for complete runs with one valid answer per question.

To use another harness, export all 283 standalone tasks and pass the directory to [Harbor](https://docs.harborframework.com/agents/pre-integrated-agents). Score the resulting job with the same selection flags. Use `--year 2026` on export and score to select one season. Only the `environment/` directory belongs in the agent image. Keep `tests/` and `solution/` on the evaluator side.

```bash
python -m soundntrack harbor export --out runs/tasks
harbor run -p runs/tasks -a codex -m "$MODEL" --ak reasoning_effort=medium --ak disable_web_search=true --max-retries 0 --jobs-dir runs --job-name custom
python -m soundntrack harbor score --job runs/custom --out runs/rescored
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

## Add a method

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
