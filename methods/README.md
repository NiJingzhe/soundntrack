# Methods · 接入预测方法

[English instructions](../README.md) · [中文说明](../README.zh-CN.md)

Copy [the template](_template/) into a new Python package under this directory. Use `Method.fit(train)` to learn from labeled examples and `Method.predict(query)` to output one independent distribution. No test IDs, source lookup, answer keys or cross-question state are permitted. The default data are real WAV and PNG pairs. Pass `--data data/pilot` for the legacy feature pack.

```python
from soundntrack.dataset import Prediction

def predict(self, query):
    scores = self.model(query.image, query.audio, query.prompt)
    return Prediction.from_scores(scores)
```

`Prediction.from_scores` uses softmax. If the model already outputs probabilities use `Prediction(probabilities=list(values))`. The order is T1 through TN. The scorer computes the timing sector from the highest-ranked turn.

| Method | Protocol | Inputs |
|---|---|---|
| [png](png/) | unseen | WAV and PNG, speed regression |
| [vector](vector/) | unseen | WAV and vector geometry |
| [random](random/) | unseen | Seeded random order over visible turns |
| [reference](reference/) | reference | Earlier same-circuit labeled examples and test WAV and PNG |

```bash
python -m soundntrack run --method png --param trees=100 --param jobs=1
python -m soundntrack run --method reference --reference-year 2025 --test-year 2026
python -m soundntrack score runs/v2/reference/predictions.jsonl --year 2026
```

将模板复制到新方法目录。每折用带标签的训练例子拟合模型，每题返回从 T1 到 TN 的完整概率数组。跨赛道协议会留出整条赛道。参考年协议只使用同赛道往年样本，缺模板的赛道按均匀分布回退并记入配置。外部模型请使用 [blind](../soundntrack/blind.py) 接口，每题创建新上下文，禁止跨题共享推理信息。
