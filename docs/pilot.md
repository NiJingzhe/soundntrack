# Pilot · 真实录音实验

Twenty qualifying pole laps from the official Formula 1 channel, one per circuit in each of 2023 and 2024. The benchmark uses the original onboard mix, including mechanical, wind and kerb sounds. Audio processing consists of decoding, downmixing, resampling, clipping, gain adjustment and 10 ms edge fades. All 283 clips have been checked against the original recordings. No engine sound was generated.

| 赛道 | 2023 / 2024 | 题数 |
| --- | --- | ---: |
| Monza | Sainz / Norris | 22 |
| Spielberg | Verstappen / Verstappen | 19 |
| Sakhir | Verstappen / Verstappen | 27 |
| Suzuka | Verstappen / Verstappen | 34 |
| Silverstone | Verstappen / Russell | 33 |
| Hungaroring | Hamilton / Norris | 28 |
| Catalunya | Verstappen / Norris | 28 |
| Yas Marina | Verstappen / Norris | 32 |
| Melbourne | Verstappen / Verstappen | 28 |
| Miami | Perez / Verstappen | 32 |

[Clip index](../data/pilot/index.csv) · [Sources](../data/pilot/sources.json) · [Scores by circuit](../data/pilot/metrics.json)

## Quality checks

- 以 20 ms 步长寻找转速谐波的同步峰，分段复核。视频片头偏移 2.36 至 5.80 秒，分段峰值相对整圈峰值的偏差最大 0.14 秒。这只衡量内部一致性。
- 圈起时刻及位置有近似误差。弯号依据车身轨迹经过地图数字标记的插值时刻，可能与最低车速点、实际弯心相差一段距离。计时段依据当圈分段时间相加确定。
- 从 298 个数字标记候选中剔除 15 个。6 段超出单圈，4 个相邻标记相隔不足 1 秒，3 个位置插值间隔大于 0.75 秒，2 个巴林 T5 距离分段线不到 0.65 秒。保留录音语音检测的最大帧概率为 0.076，筛查可能漏检。
- 逐题核对切片波形、圈号、时间、地图和计时段，并抽查 2024 蒙扎 T1、T4、T8、T11 中心帧。其余为自动标注。打包特征和本地媒体两种模式在本次环境中四个方法的逐题预测一致。
- 283 道题来自 20 条原始音轨，邻近弯可能重叠。未覆盖正赛车流、进出站和任意直道时间。独立留出赛道时 PNG 首选命中 80/283，前三覆盖 176/283。检索条件下 2024 有 3 道题缺少同弯参考模板。
- The task is exploratory. The public labels make this an open development benchmark. Avoid using clip order, timestamps, held-out labels or source footage as shortcuts. Feature mode tests the learned mapping on precomputed inputs. Use `--data data/real` for direct inference on the [included clips and maps](../data/real/).

## Sources

Data provenance is documented in the [recording catalog](../data/pilot/sources.json), [OpenF1](https://openf1.org/docs/) and the [MultiViewer circuit service](https://api.multiviewer.app/api/v1/circuits/39/2024). The media directory contains short audio excerpts and maps drawn from circuit coordinates. Full recordings and raw telemetry feeds are excluded. No license to third-party material is granted by this repository. Check the [Formula 1 guidelines](https://www.formula1.com/en/information/guidelines.4EOKE9RRqevL4niTK9kWyt) and relevant source terms before use or redistribution. This project is independent of Formula 1 and the data providers.

Related work includes [F1Audio](https://zenodo.org/records/21186137). This pilot was assembled independently.
