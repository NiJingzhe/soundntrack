# 运行 baseline 与接入新方法

仓库根目录执行 `python -m soundntrack run --method all`。默认读取 `data/pilot`。默认数据是 283 段真实录音的特征，模型每折重新训练。若要直接读 WAV 和 PNG，先按[构建指南](../synthesis/README.md)生成 `data/real`，再加 `--data data/real`。

| 方法 | 输入与实现 | 默认参数 |
| --- | --- | --- |
| [png](png/) | 识别 PNG 上的弯号、圆点、方向顺序、路面和比例尺，重建曲线，再将音频预测与各弯的理论速度曲线匹配 | trees=220、jobs=3、seed=12 |
| [vector](vector/) | 同一回归器，使用无时间戳的地图几何，省去图片解析 | 同上 |
| [reference](reference/) | 用同赛道较早年份的标注音频做模板，按时频相似度给弯号排序，相同弯号只保留最佳模板 | reference-year=2023、test-year=2024 |
| [random](random/) | 从图中识别出的所有弯号里均匀无放回采样，计时段由首选弯号查图 | seed=12 |

共享部分见 [音频特征](_features.py) 与 [物理模型](_physics.py)。PNG 解析针对本项目的固定版式，最多识别 30 个数字弯号。

```bash
python -m soundntrack run --method png --param trees=64 --param jobs=1 --out runs/ablation
python -m soundntrack run --method vector
python -m soundntrack run --method reference --reference-year 2023 --test-year 2024
python -m soundntrack run --method random --param seed=123
```

每个方法在输出目录下有自己的子目录，其中 `config.json` 保存方法、协议与显式参数，`predictions.jsonl` 为逐题记录，`metrics.json` 为分数。相同路径再次运行会更新结果。用不同的 `--out` 保存多个版本。

## Add a method

Copy the [_template](_template/) directory to `methods/my_method/`. The CLI discovers packages with a public Python identifier and an `__init__.py`. No registry or changes to the scorer are needed.

```bash
python -c "import shutil; shutil.copytree('methods/_template', 'methods/my_method')"
python -m soundntrack run --method my_method --param turn=1
python -m soundntrack score runs/pilot/my_method/predictions.jsonl
```

公开特征版中 query.cached.descriptors 是 540 维音频向量，query.cached.retrieval 是归一化时频向量。query.cached.profiles 每行对应一个弯道，query.cached.sectors 与之同序。query.image、query.audio 和 query.geometry 均为 None。切换到本地原始输入版时 query.cached 为 None。

修改 `methods/my_method/__init__.py` 导出的 `Method`。模板默认恒猜 S1/T1，方便先验证输入输出。

```python
from soundntrack.dataset import Example, Query, Prediction


class Method:
    protocol = "unseen"
    uses_geometry = False

    def __init__(self, turn=1):
        self.turn = turn

    def fit(self, train: list[Example]) -> None:
        # Each item has query, turn and sector. Zero-shot models can skip training.
        pass

    def predict(self, query: Query) -> Prediction:
        # Replace this guess using query.image, query.audio and query.prompt.
        return Prediction(sector=1, turns=[self.turn])
```

- `query.image` 与 `query.audio` 在本地原始输入版中是 pathlib.Path，`prompt` 是字符串。主任务 `geometry` 为 None。返回 Python 原生整数。外部模型响应应先解析和校验，再构造 Prediction。
- `protocol="unseen"` 每折留出一整条赛道，其他赛道的题和标签交给 fit。需要至少两条赛道。每题独立调用 predict。每一折重新实例化模型。
- `protocol="reference"` 只把同赛道参考年的标签交给 fit，测试年晚于参考年，每条测试赛道都要有对应模板。最终只评测试年。
- `uses_geometry=True` 将绘图几何路径传给模型，必须标为独立实验。若方法需要额外数据，请记录所用信息。
- `--param name=value` 可重复，按 JSON 数值、布尔、数组或普通字符串传入构造函数，仅对单个方法生效。请勿在参数中放入私密信息。
- 本地接口隔离了训练与预测的参数，未提供沙箱。方法不得读取保留数据、原始视频、其他测试题或缓存的测试标签。若用外部推理程序，参照[文件接口](../data/README.md#predictions)单独评分。

使用 `python -m unittest discover -s tests -v` 检查拆分和评分约束。贡献新方法时建议同时附上可运行的小样例、依赖、随机种子、所用协议与实际命令。
