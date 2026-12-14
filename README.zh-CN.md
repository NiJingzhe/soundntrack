![Sound & Track](docs/title.svg)

[English](README.md) · **简体中文**

# 听声识弯

先[听一段六秒的车载录音](data/v2/audio/02a16a9d92145104.wav)，再[看赛道图](data/v2/maps/151.png)。**第 3.00 秒，车手正在经过哪个弯？** 请为图中每个编号弯道给出概率。

**v2 共 283 条真实录音，覆盖 17 条赛道、31 位车手和 2023–2026 四个赛季。** 录音取自 81 份练习赛、排位赛和正赛视频，全部使用实录声音。[题目](data/v2/questions.jsonl) · [答案、视频与时间戳](data/v2/pairs.jsonl) · [车手与车队](data/v2/coverage.json) · [评测结果](data/v2/metrics.json)

## Astra Medium 与基线对比

**GPT-6.3 Astra 在 medium 推理强度下，283 题中有 99 题准确猜中弯号。** 180 题的正确弯号进入前三，153 题的首选弯道落在正确计时段。

![全部 283 题中，Astra Medium 的弯道 Top-1 为 34.98%，Top-3 为 63.60%，计时段准确率为 54.06%，NLL 为 1.975，Brier 为 0.799，五项均优于 Vector、PNG 和 Random。](docs/results/overall.zh-CN.svg)

每题为 Astra 新建独立上下文，只提供地图、原始 WAV 和英文题面，让它给出所有弯道的概率。图中按首选弯道判定计时段。若将同一计时段的概率加总后再选，准确率升至 **57.60%**。

<details>
<summary>展开查看五种方法在 2024 年同一批 70 题上的表现</summary>

![2024 年，Astra 和 Vector 的弯道 Top-1 均为 34.29%。Reference 的 Top-1 为 22.86%，Top-3 和计时段准确率均为 38.57%。](docs/results/reference.zh-CN.svg)

Reference 使用 2023 年同赛道的带标签录音，缺少参考的四条赛道回退到均匀分布。它只评测 2024 年的题目，所以这里也只取其他方法在这 70 题上的成绩。

</details>

[分赛季表现](#分赛季表现) · [Astra 配置与成绩](docs/results/astra-medium.json) · [基线成绩](data/v2/metrics.json)

## 快速开始

推荐使用 Python 3.12 虚拟环境。克隆后即可获得 WAV 和 PNG。

```bash
git clone https://github.com/NiJingzhe/soundntrack.git
cd soundntrack
python -m pip install -r requirements.txt
python -m soundntrack verify
python -m soundntrack preview
python -m soundntrack run --method all
python -m soundntrack score runs/v2/png/predictions.jsonl
```

打开 `data/v2/demo.html` 自测。页面内含答案。每次实验会把配置、逐题预测与成绩写入 `runs/<数据集>/<方法>/`。

```python
from soundntrack.dataset import Dataset

data = Dataset("data/v2")
question = data.query(data.ids()[0])
print(question.image, question.audio, question.prompt)
```

## 逐题独立评测

每道题使用全新上下文，只提供一张地图、一段录音和[统一英文题面](soundntrack/dataset.py)。禁止利用其他测试题、弯号配额、共享预测缓存、答案文件或反查原视频。公开集供开发和复现，正式盲测需保密题源和标签。

```bash
python -m soundntrack blind --out runs/blind01 --adapter python /absolute/path/to/adapter.py
python -m soundntrack run --method png --param trees=100 --out runs/experiment
python -m soundntrack run --method reference --reference-year 2025 --test-year 2026
```

`blind` 随机打乱题序，为每道题新建进程和临时目录。目录中只有 `map.png` 和 `clip.wav`，英文题面通过标准输入传入。适配器只向标准输出写一个 JSON 对象，唯一字段 `probabilities` 为 T1 到 TN 的概率数组。每个数必须有限且在 [0,1] 之间，总和与 1 的误差最多为 1e−6。控制器补上 ID，写入本题结果后才发下一题，最后统一评分。每次运行需指定新目录。进程隔离无法阻止访问共享文件或复用远端对话，运行不受信任的代码时需另设沙箱。

离线评分文件使用 JSONL，每行只有 `id` 和 `probabilities`，每题恰好一行。可在 blind 和 score 两端加 `--year 2026` 单测该年。弯道按概率降序排列，同分时小弯号优先。主计时段准确率按第一名弯道所属计时段计算，`sector_marginal` 则把同段概率相加后选最高段。NLL 取正确弯道概率的负自然对数再求均值，概率下限为 1e−15。Brier 将各弯概率与独热标签的平方差求和，再对题目取平均。两项损失均为越低越好。

## 基线

PNG 从像素还原弯道几何，再与音频预测的速度曲线比较。Vector 直接读取无时间戳的几何。Random 用固定种子生成接近均匀分布的随机排名。三者每折留出整条赛道。基线概率由启发式规则转换，未经校准。

接入新方法时，把[模板](methods/_template/)复制到 `methods/my_method/`，实现 `fit(train)` 与 `predict(query)`，返回 `Prediction(probabilities=values)` 或 `Prediction.from_scores(logits)`。运行 `python -m soundntrack run --method my_method`。进程内基线每折复用训练好的模型，适合可信代码，外部推理请走 `blind`。

## 分赛季表现

![Astra、Vector、PNG 和 Random 的分赛季准确率。Astra 从 2023 年到 2026 年的弯道 Top-1 依次为 48.00%、34.29%、32.81%、24.32%。](docs/results/seasons.zh-CN.svg)

Astra 的弯道 Top-1 从 2023 年的 **48.00%** 降至 2026 年的 **24.32%**。各赛季的赛道、车手、场次和音频混音也有变化，单凭这些成绩无法区分新规则的影响。

## 数据和复现

运行 `python docs/results/render.py` 可根据已保存的评测结果重新生成中英文图表。

四季合并去重后有 31 位车手，按录音当时的车队名称计有 15 个，包含改名。各年覆盖不同。每张地图至少有三位车手，至少一个弯没出现、一个弯出现三次以上。同一视频内的选中片段互不重叠。[抽样代码](synthesis/curate.py)在满足覆盖条件的前提下随机选题。弯道标签通过引擎转速和位置数据估计，剪辑点和密集弯道附近仍可能有误差。

要按字节复核现有数据，请将与构建时格式相同的原录音按 YouTube ID 命名，放入 `data/originals/`，使用相同解码器。扩充题目请看[构建指南](synthesis/README.md)和[v2 对齐与抽样说明](docs/v2.md)。

```bash
python -m pip install -r synthesis/requirements.txt
python -m synthesis.replay --audio data/originals --out data/replayed
python -m soundntrack verify --data data/replayed
```

[旧版 283 条](data/real/)和[旧版特征](data/pilot/)仍可通过 `--data data/real` 及 `--data data/pilot` 读取。v2 保留了其中 56 条，另加 227 条。两个版本存在交集，切勿直接分作训练集和测试集。[历史实验](docs/pilot.md) · [旧版代码和提交格式](https://github.com/NiJingzhe/soundntrack/tree/2b49892)
