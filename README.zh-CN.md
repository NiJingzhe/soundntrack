![Sound & Track · 听声识弯](docs/title.svg)

[English](README.md) · **简体中文**

# 听声识弯

听到连续降挡、短暂收油、重新加速。给你一张赛道图和 6 秒车载录音，能否判断赛车在 **第 3.00 秒** 经过哪个编号弯道、属于哪个计时段？

**283 段真实录音，20 个杆位圈，10 条赛道，覆盖 2023、2024 两个赛季。** 全部录音来自 [F1 官方车载视频](data/pilot/sources.json)，没有合成引擎声。[试听第 1 题的 6 秒 WAV](https://raw.githubusercontent.com/NiJingzhe/soundntrack/main/data/real/audio/0130e729d1a5a8cd.wav) · [查看对应赛道图](data/real/maps/151.png) · [观看原视频](https://www.youtube.com/watch?v=rweng8ZTfm4&t=51s) · [查看各题时间戳](data/pilot/index.csv)

[数据怎么用](data/README.md) · [如何制作更多题](synthesis/README.md) · [如何跑模型和接入新方法](methods/README.md) · [实验记录与局限](docs/pilot.md)

## 快速开始

推荐使用 Python 3.12。默认使用从真实音频和地图提取的特征，在 CPU 上重新训练并评分。安装依赖后即可离线运行。克隆仓库时会同时下载 [283 个 WAV 文件](data/real/audio/) 和 [10 张赛道图](data/real/maps/)，无需另行获取视频。

```bash
git clone https://github.com/NiJingzhe/soundntrack.git
cd soundntrack
python -m venv .venv
```

macOS 或 Linux 运行 `source .venv/bin/activate`。Windows PowerShell 运行 `.venv\Scripts\Activate.ps1`。

```bash
python -m pip install -r requirements.txt
python -m soundntrack verify
python -m soundntrack run --method all
```

每个方法的配置、逐题预测和分数分别写入 `runs/<数据集>/<方法>/` 下的 `config.json`、`predictions.jsonl` 和 `metrics.json`。使用 `--out` 保存不同实验。

```bash
python -m soundntrack run --method png --param trees=100 --param jobs=1 --out runs/experiment
python -m soundntrack score runs/experiment/png/predictions.jsonl
python -m soundntrack run --method reference --reference-year 2023 --test-year 2024
python -m soundntrack score runs/pilot/reference/predictions.jsonl --year 2024
```

## 试听和直接评测

```bash
python -m soundntrack preview
python -m soundntrack verify --data data/real
python -m soundntrack run --data data/real --method png
```

用浏览器打开生成的 `data/real/demo.html` 就能离线答题。每段 WAV 为 6 秒，16 kHz 单声道 PCM16。用 [questions.jsonl](data/real/questions.jsonl) 盲测，图音路径均以 `data/real/` 为根目录。[pairs.jsonl](data/real/pairs.jsonl) 额外提供弯号、计时段和原视频时间戳，适合训练和核验。

## 真实录音实验

| 方法 | 评测方式 | 题数 | 弯号首选 | 弯号前三 | 计时段 |
| --- | --- | ---: | ---: | ---: | ---: |
| 均匀猜测的理论期望 | 留出赛道 | 283 | 6.75% | 20.25% | — |
| [PNG 与音频](methods/png/) | 留出赛道 | 283 | **28.27%** | 62.19% | 49.47% |
| [矢量地图与音频](methods/vector/) | 留出赛道 | 283 | 27.92% | 65.37% | 50.53% |
| [跨年参考检索](methods/reference/) | 同赛道 2023 → 2024 | 143 | 74.13% | 85.31% | 81.12% |

**留出赛道** 每次留出一条赛道的两年数据，其余九条用来训练。PNG 方法识别路面与弯号，根据曲率、制动和抓地约束估算每个弯的速度曲线，再用 ExtraTrees 学习从音频预测曲线。矢量方法直接读取无时间戳的赛道坐标。[随机方法](methods/random/)无放回抽取弯号，单次得分会与理论期望有差异。

**跨年参考检索** 允许使用同一赛道 2023 年已知弯号的录音，按时频模板相似度匹配。单看 2024 年的 143 道题，留出赛道的 PNG 方法答对 41 道，允许参考后答对 106 道。这是两种不同的评测条件。相邻片段可能重叠，请勿按片段随机切分。

[完整结果](data/pilot/metrics.json) · [实验依赖版本](data/pilot/environment.txt)

## 读取一道题

```python
from soundntrack.dataset import Dataset

data = Dataset("data/real")
q = data.query(data.ids()[0])
print(q.audio, q.image, q.prompt)
# 使用 Dataset("data/pilot") 读取相同 ID 的预计算特征。
```

每题有 540 维声音描述、1,920 维检索模板。地图特征包含每个候选弯道的 31 点理论速度曲线。[标签](data/pilot/labels.jsonl)及时间索引用于复现与核验。评测时请隔离答案、视频时间、来源和相邻片段。

外部方法按 ID 每题输出一行 JSON，计时段为 1 至 3 的整数，按置信度提交一至三个不重复的弯号。

```json
{"id":"0130e729d1a5a8cd","sector":2,"turns":[12,11,13]}
```

## 从整圈录音重建或扩充题集

重建时，将有权使用的完整单圈录音按 [sources.json](data/pilot/sources.json) 中的 id 放入 `data/raw/audio/<id>.<扩展名>`，圈前后保留少量余量。构建时指定空目录。

```bash
python -m pip install -r synthesis/requirements.txt
python -m soundntrack collect timing
python -m soundntrack collect maps
python -m soundntrack build --out data/rebuilt
python -m soundntrack verify --data data/rebuilt --deep
```

扩充题集时复制目录清单，填写新录音的赛道、年份、车号、会话和圈号，在采集、构建、深度校验时传入同一个 `--sources my_sources.json`。[详细步骤](synthesis/README.md)

## 接入新方法

```bash
python -c "import shutil; shutil.copytree('methods/_template','methods/my_method')"
python -m soundntrack run --method my_method --param turn=1
python -m soundntrack score runs/pilot/my_method/predictions.jsonl
```

在新目录内实现 `Method.fit(train)` 和 `Method.predict(query)`，返回 `Prediction(sector=1, turns=[1, 2, 3])`。每一折都会创建新的模型。用 `protocol` 选择 `unseen` 或 `reference`。默认特征版读取 `query.cached`，用 `--data data/real` 读取 `query.image`、`query.audio` 和 `query.prompt`。使用矢量几何需声明 `uses_geometry=True`。

[方法模板](methods/_template/) · [数据接口](soundntrack/dataset.py) · [拆分与训练](soundntrack/runner.py) · [评分器](soundntrack/score.py)

运行 `python -m unittest discover -s tests -v` 检查工作流。本项目为独立研究原型。[来源与使用说明](docs/pilot.md#sources)
