![Sound & Track](docs/title.svg)

[English](README.md) · **简体中文**

# 听声识弯

先[听一段六秒的车载录音](data/v2/audio/02a16a9d92145104.wav)，再[看赛道图](data/v2/maps/151.png)。**第 3.00 秒，车手正在经过哪个弯？** 请为图中每个编号弯道给出概率。

**v2 共 283 条真实录音，覆盖 17 条赛道、31 位车手和 2023–2026 四个赛季。** 录音取自 81 份练习赛、排位赛和正赛视频，全部使用实录声音。[题目](data/v2/questions.jsonl) · [答案、视频与时间戳](data/v2/pairs.jsonl) · [车手与车队](data/v2/coverage.json) · [评测结果](data/v2/metrics.json)

[用 Harbor 和 Codex 跑题](#harbor-和-codex) · [试跑基线](#快速开始) · [接入新方法](#接入新方法)

## GPT-6.3 Astra 用工具能多答对多少题？

**同样的 283 题，Astra Medium 直接答对 99 题，开放 Python 并加上赛车物理提示后答对 182 题。** 17 条赛道的 Top‑1 都有提升。逐题看，有 103 题从错变对，20 题从对变错。正确弯号排进前三的从 180 题增至 253 题，计时段答对的从 153 题增至 209 题。

![同一批题，弯道 Top‑1 从 34.98% 升到 64.31%，Top‑3 从 63.60% 升到 89.40%，计时段从 54.06% 升到 73.85%。](docs/results/paired.zh-CN.svg)

两轮都用原生 Codex 子代理，每题独立上下文，模型、medium 推理强度、PNG 和原生 WAV 输入相同。直接作答组允许用算术归一化概率。第二轮增加了[英文物理提示](#harbor-和-codex)和本地 Python 分析，283 题都用到了 Python，共成功调用 434 次。两项改动同时发生，结果只能说明组合效果。图中的 95% 区间按整条赛道重采样 20,000 次，反映这批公开赛道之间的差异。

这两轮实测在原生子代理中完成，各题使用独立目录，文件访问范围由指令约束。下方 Harbor 方案使用 Docker 隔离，由工具读取文件。[实验记录](docs/results/astra-agentic.json) · [逐题调用次数](docs/results/astra-tools.jsonl) · [直接作答的概率](docs/results/astra-medium.jsonl) · [工具组的概率](docs/results/astra-agentic.jsonl)

```bash
python -m soundntrack score docs/results/astra-agentic.jsonl
python -m soundntrack compare docs/results/astra-medium.jsonl docs/results/astra-agentic.jsonl
```

## Astra Medium 直接作答与基线对比

**GPT-6.3 Astra 在 medium 推理强度下，283 题中有 99 题准确猜中弯号。** 180 题的正确弯号进入前三，153 题的首选弯道落在正确计时段。

**PNG** 从图片里识别赛道形状和弯号，**Vector** 直接读取画图用的赛道坐标。两者使用同一套音频模型，放在一起比较，就能看出从图片还原赛道这一步对成绩的影响。

![全部 283 题中，Astra Medium 的弯道 Top-1 为 34.98%，Top-3 为 63.60%，计时段准确率为 54.06%，NLL 为 1.975，Brier 为 0.799，五项均优于 Vector、PNG 和 Random。](docs/results/overall.zh-CN.svg)

上方竖柱看答对了多少，越高越好。下方横条看概率给得准不准。**NLL** 关注模型给正确弯道分了多少概率，给得越低，惩罚越大。**Brier** 把所有弯道的概率误差平方后加总。两项都是越低越好，刻度不同，请在各自的图内比较。

图中按首选弯道判定计时段。若将同一计时段的概率加总后再选，Astra 的计时段准确率升至 **57.60%**。

**为什么还有第二张图？** Reference 用 2023 年的带标签录音预测 2024 年的弯道。为了让五种方法回答相同的问题，下图只比较它们在 2024 年这 70 题上的表现。

<details>
<summary>展开查看五种方法在 2024 年同一批 70 题上的表现</summary>

![2024 年，Astra 和 Vector 的弯道 Top-1 均为 34.29%。Reference 的 Top-1 为 22.86%，Top-3 和计时段准确率均为 38.57%。](docs/results/reference.zh-CN.svg)

有四条赛道缺少 2023 年的参考录音，Reference 为这些赛道的每个弯道分配相同概率。

</details>

[Astra 的输入和输出](#astra-的输入和输出) · [基线如何预测弯道](#基线如何预测弯道) · [分赛季表现](#分赛季表现) · [Astra 成绩](docs/results/astra-medium.json) · [基线成绩](data/v2/metrics.json)

## Astra 的输入和输出

可以先听这段[六秒 WAV](data/v2/audio/22eaf969b278e3f2.wav)，再看[有十个弯的赛道图](data/v2/maps/19.png)。每道题都新建独立上下文，Astra 收到 PNG 图片、WAV 音频和[英文提示词](soundntrack/dataset.py)。图里的波形和第 3 秒标线方便读者定位，模型直接听录音，不提供遥测或往年参考圈。

![Astra Medium 单题示例。英文提示词要求判断第 3.00 秒经过哪个弯。模型返回十个弯道的概率，其中 T9 最高，为 73.5%。](docs/results/astra.zh-CN.svg)

模型只返回**一个 JSON 对象**，唯一字段是 `probabilities`。按 T1 到 TN 的顺序，每个弯给一个介于 0 和 1 之间的数，总和为 1。控制器补上题目 ID，评分器据此计算弯道排名和计时段。这道题的第九个数是 0.735，代表模型把 **73.5%** 的概率给了 **T9**，与[真实标签](data/v2/pairs.jsonl)一致。

## 基线如何预测弯道

**回归树只接收音频特征。** 训练时，地图提供正确弯道的目标速度曲线。预测时，地图提供所有弯道的候选曲线，供模型逐一比较。

![PNG 和 Vector 的训练与推理过程。回归树把 540 维音频特征映射为 31 个速度值，再与新赛道上每个弯的模拟速度曲线比较。](docs/results/baseline.zh-CN.svg)

1. **从地图得到速度曲线。** [PNG](methods/png/pixels.py) 识别弯号和标记点，沿彩色赛道追踪路线，再根据比例尺将像素换算成米。[Vector](methods/vector/) 直接读取赛道坐标和弯道位置。两种方法都用赛道曲率、抓地力、制动和加速限制[模拟各弯的速度变化](methods/_physics.py)。这些曲线不含实测车速。
2. **用其他赛道训练。** 将[录音](methods/_features.py)分成 12 个半秒窗口，统计各频带能量和音高等信息，得到 540 维特征。用已知弯号选出目标速度曲线，每 0.2 秒取一个点，共 31 个速度值。每棵树按音频特征分支，叶节点保存落到这里的训练样本的平均目标曲线。预测时，ExtraTrees 将 220 棵树的输出逐点取平均。
3. **在新赛道逐弯匹配。** 比较预测曲线与各弯曲线的速度、相对均速的偏差和相邻采样点的速度变化，再用 softmax 将误差转为概率，误差越小，概率越高。同一道题里，PNG 给 **T7 分了 17.50%**，给正确答案 **T9 分了 10.31%**。图中只画了两个弯的曲线，实际比较了全部十个弯。[查看示例数据](docs/results/example.json)

[Random](methods/random/) 用固定种子随机排列弯号，概率接近均匀分布。[Reference](methods/reference/) 把测试录音的频谱与往年同赛道的带标签录音做比较，每个弯保留最高相似度。这些基线的概率均未经校准。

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

## Harbor 和 Codex

[下载全部 283 个 Harbor 任务](https://github.com/NiJingzhe/soundntrack/releases/download/harbor-v2/soundntrack-v2-harbor.zip) · [发行说明与 SHA-256](https://github.com/NiJingzhe/soundntrack/releases/tag/harbor-v2)

解压后得到 `tasks/`，可直接用于 `harbor run -p tasks`。下面的命令可从仓库生成同样的任务。

每个 [Harbor 任务](https://docs.harborframework.com/tasks/overview) 只给一张图和一段真实录音。默认用 **Codex**，推理强度为 medium，每题限时十分钟。英文提示鼓励模型使用工具，尤其要考虑赛车物理。

> You may use tools to analyze the provided map and recording. Pay particular attention to racing physics.

在装有 Docker 和 Compose 的 Linux 或 WSL 环境中，先按快速开始安装仓库依赖，再用两题标准答案检查整条流程。这一步不需要模型凭据。

```bash
python -m pip install harbor==0.28.0
python -m soundntrack harbor run --agent oracle --limit 2 --out runs/check
```

实测时在宿主环境配置 `OPENAI_API_KEY`，把 `MODEL` 设成账号可通过 Codex 调用的模型名，格式为 `openai/<model>`。默认跑全部 283 题。可加 `--limit 2` 试跑两题，每次使用新的输出目录。

```bash
python -m soundntrack harbor run --model "$MODEL" --out runs/codex
python -m soundntrack score runs/codex/predictions.jsonl
```

容器提供 `/app/map.png`、`/app/clip.wav`、Codex CLI 和 Python，预装 NumPy、SciPy、SoundFile、Pillow、Matplotlib、OpenCV。Codex 通过工具分析文件。容器只允许访问 OpenAI API，关闭网页搜索。独立的离线评分容器读取 `/logs/artifacts/answer.json`，检查格式并计算弯道 Top‑1、Top‑3 和计时段准确率。本地汇总器逐题复核，只有每道题恰好一份有效答案时才生成 `predictions.jsonl` 和 `metrics.json`。

也可以将 283 个独立任务全部导出，直接交给 [Harbor](https://docs.harborframework.com/agents/pre-integrated-agents) 的其他 harness。下例用 Codex 展示原生命令。想单测一个赛季，在导出和汇总时都加上 `--year 2026`。构建模型环境时只使用 `environment/`，把 `tests/` 和 `solution/` 留在评测端。

```bash
python -m soundntrack harbor export --out runs/tasks
harbor run -p runs/tasks -a codex -m "$MODEL" --ak reasoning_effort=medium --ak disable_web_search=true --max-retries 0 --jobs-dir runs --job-name custom
python -m soundntrack harbor score --job runs/custom --out runs/rescored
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

## 接入新方法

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
