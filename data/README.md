# 数据怎么用

## 公开版 · data/pilot

默认读取 **283 段真实车载录音的特征**，无需联网或下载视频。特征文件没有可播放的 PCM 波形。所有样本均可用 [index.csv](pilot/index.csv) 中的 id、source_id、起止秒数和 [sources.json](pilot/sources.json) 回查原视频。

| 文件 | 内容 |
| --- | --- |
| [features.npz](pilot/features.npz) | ids 对应 283 行，descriptors 每行 540 维，retrieval 每行 1920 维。分别来自 12 个时间窗上的频带与音高统计，以及按频带去均值、归一化的 64 × 30 时频表示 |
| [profiles.json](pilot/profiles.json) | 每条赛道的两种地图解析结果，含弯号对应的计时段及每弯 31 点理论速度曲线。由地图形状估计，未使用目标试题的实际车速作为预测输入 |
| [labels.jsonl](pilot/labels.jsonl) | 公开研究用标签和拆分信息。circuit 字段是分组标识，保留原图相对路径作为名称 |
| [metrics.json](pilot/metrics.json) | 四种方法的分数，包括各赛道得分、置换结果和区间 |

```python
from soundntrack.dataset import Dataset
data = Dataset("data/pilot")
item = data.query(data.ids()[0])
print(item.cached.descriptors.shape, item.cached.profiles.shape)
```

## 本地原始输入版 · data/real

由[真实单圈流程](../synthesis/README.md)生成。下表路径相对数据集根目录。

| 文件 | 内容 |
| --- | --- |
| `questions.jsonl` | 每行一个 UTF-8 JSON，字段为 id、image、audio、prompt |
| `maps/*.png` | 1500 × 960 赛道图，含编号、方向、分段颜色和 200 m 比例尺 |
| `audio/*.wav` | 6 秒，16 kHz，单通道 PCM16，96,000 个采样点 |
| `splits/by_circuit.json`、`splits/YYYY.txt` | 赛道分组及每个年份的 ID |
| `geometry/*.json` | 绘图用的等距坐标、弯标里程、分段边界及各弯计时段。矢量实验使用 |
| `private/answers.jsonl` | 每个 ID 的 sector 和 turn |
| `private/pairs.jsonl` | 图音对、答案和来源，供审核或制作训练子集 |
| `private/alignment.jsonl`、`private/excluded.jsonl` | 真实录音构建的同步质量与被剔除候选 |

`private/` 是数据用途标记。跑外部评测时只把当前题的 PNG、WAV 和 prompt 交给模型，ID 由调用方回填。避免提供完整视频、题集索引、上一题的预测、拆分、几何文件、文档示例或答案页。

## Read one pair

```python
from pathlib import Path
import json
import soundfile as sf

root = Path("data/real")
with (root / "questions.jsonl").open(encoding="utf-8") as f:
    item = json.loads(next(f))
image_bytes = (root / item["image"]).read_bytes()
samples, rate = sf.read(root / item["audio"])
print(item["id"], item["prompt"], len(samples) / rate)
```

也可以用 `Dataset(root).query(id)` 获取未标注问题，或用 `Dataset(root).example(id)` 获取带标签训练题。真实数据的 `provenance` 记录 OpenF1 会话、车手、圈号、UTC 圈起、片段起止时间、中心时刻及附近速度、转速、挡位和残差。

## Predictions

One line per evaluated ID. The first turn is the top-1 guess. Use one to three distinct integers in descending confidence order and an integer sector in 1..3.

```json
{"id":"0130e729d1a5a8cd","sector":2,"turns":[3,4,2]}
```

```bash
python -m soundntrack run --method png
python -m soundntrack score runs/pilot/png/predictions.jsonl
python -m soundntrack run --method reference
python -m soundntrack score runs/pilot/reference/predictions.jsonl --year 2024
```

全量评测必须覆盖所有 ID。仅在单年评测时传入 `--year`。重复、缺失、多余 ID，空列表，越界或重复弯号都将报错。用 `--data` 指定数据集，两条命令的目录须一致。

- `top1` 和 `top3` 分别为首选正确率、提交列表覆盖率。
- `sector` 单独判断计时段，`joint` 要求首选与计时段均正确。
- `within_one` 要求首选弯号与答案绝对差不超过 1，不做首尾环绕。
- `macro_top1` 为各赛道首选正确率的等权平均。其余总分按题数平均。
- `run` 另记录均匀猜测期望、同赛道同年置换 2,000 次的首选均值和按赛道重采样 10,000 次的描述性区间。详细结果在每次运行的 `metrics.json` 中。
