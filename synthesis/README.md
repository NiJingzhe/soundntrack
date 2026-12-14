# Build more real pairs · 制作更多真实题

[v2](../docs/v2.md) 包含完整单圈和剪辑片段。按已发布的时间戳复核全部 WAV 可运行 `python -m synthesis.replay --audio data/originals`。下文是完整单圈流程，新建数据集使用英文概率题面。

[现有 283 道题](../data/real/)已包含音频和地图。直接运行 `python -m soundntrack preview` 即可试听。以下流程用于从真实整圈录音、计时和地图制作更多题。每条记录对应一个完整飞行圈。先从单圈测试，再增加来源。

## One lap

Use a recording you have permission to process. Place it in `data/raw/audio/39-2024.webm` for this example. WAV, FLAC, Opus, M4A and MP4 are also accepted. Leave a few seconds before and after the flying lap. Avoid cuts or a speed change. Run commands at the repository root.

```bash
python -m pip install -r synthesis/requirements.txt
python -m soundntrack collect timing --id 39-2024
python -m soundntrack collect maps --id 39-2024
python -m soundntrack build --id 39-2024 --out data/monza
python -m soundntrack verify --data data/monza --deep --id 39-2024
python -m soundntrack preview --data data/monza
```

打开 `data/monza/demo.html`。单圈可用来试听和核验定位。留赛道训练至少需要两条赛道，跨年检索需要同赛道两个年份。去掉所有 `--id` 选项即可选择完整目录。使用新的空输出目录，避免残留旧片段或拆分。

## Add recordings

Copy [sources.json](../data/pilot/sources.json) to `data/my_sources.json`. Append objects like the one below. Pass the same `--sources data/my_sources.json` to collect, build and deep verification. An optional suffix in the ID distinguishes multiple drivers or laps. Use a new ID if a source changes.

```json
{
  "id": "39-2024",
  "track": "Monza",
  "year": 2024,
  "driver": "Norris",
  "number": 4,
  "session": 9586,
  "lap": 11,
  "video": "https://www.youtube.com/watch?v=pr1kXumP3dk"
}
```

- id 由 OpenF1 的 circuit_key、年份和可选后缀组成。例如 `39-2024-4-Q3`。同赛道使用相同的 track 名称，跨年需核对布局与弯号是否一致。不同布局请分别构建。
- 用 [OpenF1 sessions](https://api.openf1.org/v1/sessions?year=2024&session_name=Qualifying) 查询 session_key，再用 [laps](https://api.openf1.org/v1/laps?session_key=9586&driver_number=4) 核对车号、圈号和用时。排位赛圈号与正赛圈号不同。
- `collect timing` 获取 laps、car_data 和 location。地图端点无法直接读取时，按 OpenF1 meetings 的 circuit_info_url 保存相应公开 JSON 到 `data/raw/maps/<id>.json`。同一目录已存在的文件将复用。用 `--raw` 可指定独立缓存。
- 音轨默认由使用者提供。仅当来源允许下载且你具备权限时，才使用可选的 `collect audio`。本地音轨每个 id 只放一个文件。首次构建还会下载并校验 [Silero VAD](https://github.com/snakers4/silero-vad) 模型。
- 先核实音频覆盖完整单圈，额外时长合计 2.1 至 180 秒。时间轴的原点和音频解码版本可能改变 ID，请保持题面、答案、预测和来源版本一致。

## Build, inspect, export

```bash
python -m soundntrack collect timing --sources data/my_sources.json
python -m soundntrack collect maps --sources data/my_sources.json
python -m soundntrack build --sources data/my_sources.json --out data/expanded
python -m soundntrack verify --data data/expanded --deep --sources data/my_sources.json
python -m soundntrack run --data data/expanded --method png
python -m soundntrack export --data data/expanded --out data/expanded_features
python -m soundntrack run --data data/expanded_features --method png
```

[同步](sync.py) 通过 RPM 阶次与音频频谱拟合视频偏移。[定位](locate.py) 对齐车身位置与地图，通过速度积分处理交叉桥和计时线附近的歧义。[构建](build.py) 过滤不稳定片段，再以过弯标记为中心截取 6 秒。地图通过 [render.py](render.py) 绘制。跨年沿用同一布局及分段边界。

查看 `private/alignment.jsonl`、`private/excluded.jsonl` 和 `private/pairs.jsonl`，抽查中心帧、位置残差、分段归属和视频链接。若某圈同步失败，先检查圈号、比赛场次、视频剪辑和录音覆盖。详见[试验记录](../docs/pilot.md)。

Export writes descriptors, candidate profiles and labels only. Keep the catalog and provenance separately for auditing. Check redistribution permissions before sharing any new data.
