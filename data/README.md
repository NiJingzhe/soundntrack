# 数据怎么用

默认使用 [v2](v2/)，题面为英文。详情见[独立评测说明](../README.zh-CN.md)和[抽样方法](../docs/v2.md)。以下介绍旧版，执行旧版命令时请显式指定 `--data data/real` 或 `--data data/pilot`。

## 真实图音对 · data/real

克隆后可以直接读取 [283 段 WAV](real/audio/) 与 [10 张 PNG](real/maps/)。[无标签题面](real/questions.jsonl) 和 [带标签配对清单](real/pairs.jsonl) 按 ID 与特征版一一对应。赛道图由地图坐标绘制，同赛道的两年共用一张。

```bash
python -m soundntrack preview
python -m soundntrack verify --data data/real
python -m soundntrack run --data data/real --method all
```

在浏览器中打开 `data/real/demo.html` 试听和答题。预览页含答案，不应交给受测系统。

## 预计算特征 · data/pilot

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

## 图音数据目录

由[真实单圈流程](../synthesis/README.md)生成。下表路径相对数据集根目录。

| 文件 | 内容 |
| --- | --- |
| `questions.jsonl` | 每行一个 UTF-8 JSON，字段为 id、image、audio、prompt |
| `maps/*.png` | 1500 × 960 赛道图，含编号、方向、分段颜色和 200 m 比例尺 |
| `audio/*.wav` | 6 秒，16 kHz，单通道 PCM16，96,000 个采样点 |
| `splits/by_circuit.json`、`splits/YYYY.txt` | 赛道分组及每个年份的 ID |
| `geometry/*.json` | 绘图用的等距坐标、弯标里程、分段边界及各弯计时段。矢量实验使用 |
| `pairs.jsonl` | 发布版图音配对、答案和可追溯的来源与时间戳 |
| `private/` | 自行构建时生成，含完整配对、答案、同步质量和被剔除候选 |

跑外部评测时只把当前题的 PNG、WAV 和 prompt 交给模型，ID 由调用方回填。避免提供完整视频、题集索引、上一题的预测、拆分、几何文件、文档示例或答案页。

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

也可以用 `Dataset(root).query(id)` 获取未标注问题，或用 `Dataset(root).example(id)` 获取带标签训练题。发布版 `provenance` 记录采集来源、年份、车手、圈号和片段起止时间。本地重建后 `private/pairs.jsonl` 额外提供中心附近的速度、转速、挡位和残差。

## Predictions

One line per evaluated ID. The first turn is the top-1 guess. Use one to three distinct integers in descending confidence order and an integer sector in 1..3.

```json
{"id":"0130e729d1a5a8cd","sector":2,"turns":[12,11,13]}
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
