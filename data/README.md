# Sound & Track · Dataset / 数据集

[English guide](../README.md) · [中文指南](../README.zh-CN.md) · [Sampling and alignment / 抽样与对齐](../docs/v2.md)

The [283 questions](v2/questions.jsonl) pair [WAV recordings](v2/audio/) with [PNG maps](v2/maps/). The [answer manifest](v2/pairs.jsonl) includes source videos and clip timestamps. Keep answers, other questions and [geometry](v2/geometry/) out of independent model calls.

单题只提供一张地图、一段六秒录音和英文提示词。每个编号弯道都要给出概率，按 T1 到 TN 排列，总和为 1。控制器为结果添加题目 ID。所有题目独立预测并锁定后再评分。

## Predictions

The model returns one JSON object with only a `probabilities` array. The evaluation controller adds `id`. Submit one JSONL row per selected question. This example uses the ten-turn [Spielberg map](v2/maps/19.png).

```json
{"id":"22eaf969b278e3f2","probabilities":[0.022,0.105,0.008,0.01,0.025,0.02,0.025,0.02,0.735,0.03]}
```

```bash
python -m soundntrack verify
python -m soundntrack preview
python -m soundntrack run --method png
python -m soundntrack score runs/v2/png/predictions.jsonl
```

## Sources

Data provenance is documented in the [pair manifest](v2/pairs.jsonl), [OpenF1](https://openf1.org/docs/) and the [MultiViewer circuit service](https://api.multiviewer.app/api/v1/circuits/39/2024). The media directory contains short audio excerpts and maps drawn from circuit coordinates. Full recordings and raw telemetry feeds are excluded. No license to third-party material is granted by this repository. Check the [Formula 1 guidelines](https://www.formula1.com/en/information/guidelines.4EOKE9RRqevL4niTK9kWyt) and relevant source terms before use or redistribution. This project is independent of Formula 1 and the data providers.
