"""Render the bilingual README figures from the scored runs. Standard library only."""

import argparse
import base64
import json
import math
import struct
import textwrap
import wave
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data" / "v2"
NIGHT, PAPER, LIME = "#101727", "#fbf8ec", "#ccff41"
MUTED, GRID = "#b9cbe0", "#35445e"
COLORS = {
    "astra": LIME,
    "vector": "#81dafa",
    "png": "#ff7455",
    "random": "#96a7c2",
    "reference": "#ffcc76",
}
NAMES = {
    "astra": "GPT-6.3 Astra · Medium",
    "vector": "Vector",
    "png": "PNG",
    "random": "Random",
    "reference": "Reference",
}
METRICS = ("top1", "top3", "sector")
CENTERS = (257, 633, 1009)
BASE = json.loads((DATA / "metrics.json").read_bytes())
ASTRA = json.loads((HERE / "astra-medium.json").read_bytes())["metrics"]
AGENT = json.loads((HERE / "astra-agentic.json").read_bytes())
COVERAGE = json.loads((DATA / "coverage.json").read_bytes())
YEARS = sorted(ASTRA["per_year"])
EXAMPLE = json.loads((HERE / "example.json").read_bytes())
KINDS = {"overall": 768, "reference": 811, "seasons": 626, "astra": 935, "baseline": 941, "paired": 718}


def artwork():
    """Reuse the vector car and checkered flag from the repository wordmark."""
    banner = (HERE.parent / "title.svg").read_text(encoding="utf-8")
    car = banner.split("<!-- Top-down open-wheel car. -->")[1].split("</g>")[0]
    car = car[car.index(">") + 1 :]
    tire = banner.split('<g id="tire">')[1].split("</g>")[0]
    checks = banner.split('<pattern id="checks"')[1].split("</pattern>")[0]
    return f"""<pattern id="checks"{checks}</pattern>
    <g id="tire">{tire}</g><g id="car">{car}</g>"""


class Figure:
    def __init__(self, zh, kind):
        self.zh = zh
        self.kind = kind
        self.models = list(COLORS)[: 5 if kind == "reference" else 4]
        self.h = KINDS[kind]
        self.out = []
        self.add = self.out.append

    def tr(self, en, zh):
        return zh if self.zh else en

    def text(self, x, y, label, size, color=PAPER, anchor="start", italic=False):
        style = ' font-style="italic"' if italic else ""
        if self.zh and any(ord(c) > 0x2FFF for c in str(label)):
            style += ' font-family="Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif"'
        if anchor == "middle" and "%" in str(label):
            style += f' stroke="{NIGHT}" stroke-width="4" stroke-linejoin="round" paint-order="stroke fill"'
        self.add(
            f'<text x="{x:g}" y="{y:g}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{style}>{escape(str(label))}</text>'
        )

    def header(self):
        title = {
            "overall": self.tr("OVERALL RESULTS", "全量评测"),
            "paired": self.tr("TOOL USE", "工具辅助评测"),
            "reference": self.tr("2024 SUBSET", "2024 年子集"),
            "seasons": self.tr("BY SEASON", "分赛季表现"),
            "astra": self.tr("ASTRA MEDIUM", "Astra 独立评测"),
            "baseline": self.tr("PNG & VECTOR", "PNG 与 Vector"),
        }[self.kind]
        info = {
            "overall": self.tr(
                f"{ASTRA['n']} CLIPS   /   2023–2026", f"{ASTRA['n']} 题   /   2023–2026"
            ),
            "reference": self.tr(
                f"{ASTRA['per_year']['2024']['n']} OF {ASTRA['n']} CLIPS",
                f"全部 {ASTRA['n']} 题中的 {ASTRA['per_year']['2024']['n']} 题",
            ),
            "seasons": self.tr("ASTRA VALUES SHOWN", "标注数值为 Astra 准确率"),
            "paired": self.tr(f"{ASTRA['n']} MATCHED CLIPS", f"同一批 {ASTRA['n']} 题"),
            "astra": self.tr("ONE QUESTION", "单题输入与输出"),
            "baseline": self.tr("SPEED ESTIMATION", "速度曲线匹配"),
        }[self.kind]
        description = {
            "paired": self.tr(
                "Astra Medium, direct vs. Python with a physics tip. Paired changes in percentage points.",
                "Astra Medium 直接作答与加入物理提示、开放 Python 后的配对比较。差值单位为百分点。",
            ),
            "astra": self.tr(
                "Map, audio and English prompt with Astra's ten probabilities.",
                "地图、音频、英文提示词和 Astra 的十个概率。",
            ),
            "baseline": self.tr(
                "Trees predict speed from audio. The map provides a speed curve per turn.",
                "树模型从录音估计速度，地图提供每个弯道的模拟速度曲线。",
            ),
        }.get(
            self.kind,
            self.tr(
                "Turn Top-1, Turn Top-3 and sector accuracy. Lime indicates Astra Medium.",
                "图中依次为弯道 Top-1、弯道 Top-3 和计时段准确率。荧光绿代表 Astra Medium。",
            ),
        )
        self.add(f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1240" height="{self.h}" viewBox="0 0 1240 {self.h}" role="img" aria-labelledby="title desc">
  <title id="title">Sound &amp; Track · {escape(title)}</title>
  <desc id="desc">{description}</desc>
  <defs>
    {artwork()}
    <pattern id="grid" patternUnits="userSpaceOnUse" width="40" height="40">
      <path d="M0 40V0H40" stroke="#1d293e" fill="none"/><circle r="1.5" fill="#344058"/>
    </pattern>
    <clipPath id="frame"><rect width="1240" height="{self.h}" rx="25"/></clipPath>
  </defs>
  <g clip-path="url(#frame)" font-family="Arial, Helvetica, Microsoft YaHei, PingFang SC, sans-serif" font-weight="700">
    <path fill="{NIGHT}" d="M0 0h1240v{self.h}H0z"/>
    <path fill="url(#grid)" d="M0 0h1240v{self.h}H0z"/>
    <path d="M0 0H1240V96H0Z" fill="#172338"/>
    <path d="M0 91H1240" stroke="#40516a" stroke-width="3"/>
    <path d="M0 91H327" stroke="#ff593c" stroke-width="7" stroke-dasharray="18 8"/>
    <g transform="translate(47 32) skewX(-12)"><rect width="54" height="36" fill="url(#checks)"/></g>
    <path d="M540 48h32l9-10 10 21 12-32 11 43 12-59 11 70 12-50 12 28 11-16 12 5h56" stroke="{LIME}" stroke-linejoin="round" fill="none" stroke-width="4"/>
    <path d="M699 32h45M687 64h59" stroke="#7b933f" stroke-width="3"/>
    <use xlink:href="#car" transform="translate(793 47) scale(.75)"/>""")
        self.text(119, 64, title, 39, italic=not self.zh)
        self.text(1197, 57, info, 24, MUTED, "end")

    def legend(self):
        positions = (63, 464, 742, 1002) if len(self.models) == 4 else (38, 391, 622, 826, 1016)
        legend = {
            "astra": self.tr("Audio + map image", "录音 + 赛道图"),
            "vector": self.tr("Audio + track XY", "录音 + 赛道坐标"),
            "png": self.tr("Audio + pixels", "录音 + 地图像素"),
            "random": self.tr("Random order", "随机排序"),
            "reference": self.tr("2023 clips", "匹配 2023 年录音"),
        }
        for x, key in zip(positions, self.models):
            self.add(f'<path d="M{x} 136l7-24h30l-7 24Z" fill="{COLORS[key]}"/>')
            self.text(x + 49, 133, NAMES[key], 25, COLORS[key] if key == "astra" else PAPER)
            self.text(x + 49, 159, legend[key], 19, MUTED)

    def metric_axis(self):
        names = self.tr(
            ("TURN TOP-1", "TURN TOP-3", "SECTOR"), ("弯道 Top-1", "弯道 Top-3", "计时段")
        )
        for center, name in zip(CENTERS, names):
            self.text(center, 203, name, 28, PAPER, "middle", not self.zh)
        upper, scale = (100, 2.1) if self.kind == "paired" else (80, 2.8)
        for pct in range(0, upper + 1, 20):
            y = 462 - scale * pct
            self.text(71, y + 7, f"{pct}%", 19, MUTED, "end")
            for center in CENTERS:
                stroke = "#7183a0" if pct == 0 else GRID
                self.add(
                    f'<path d="M{center - 175} {y:g}h350" stroke="{stroke}" stroke-width="2"/>'
                )

    def paired(self):
        blue = COLORS["vector"]
        labels = (
            (85, LIME, self.tr("Direct · Astra Medium", "直接作答 · Astra Medium")),
            (628, blue, self.tr("Python + physics tip · Astra Medium", "Python + 物理提示 · Astra Medium")),
        )
        for x, c, label in labels:
            self.add(f'<path d="M{x} 124h29v27h-29Z" fill="{c}"/>')
            self.text(x + 45, 146, label, 25)
        self.metric_axis()
        for metric, center in zip(METRICS, CENTERS):
            pair = AGENT["comparison"][metric]
            for dx, color, row in [(-65, LIME, ASTRA), (65, blue, AGENT["metrics"])]:
                x, y = center + dx, 462 - row[metric] * 210
                self.add(f'<path d="M{x-48} 462V{y:.1f}h96V462Z" fill="{color}"/>')
                self.text(x, y - 12, f"{row[metric]:.2%}", 24, color, "middle")
            a, b = pair["ci95_pp"]
            change = pair["delta_pp"]
            self.text(center, 518, f"{change:+.2f}" + self.tr(" pp", " 个百分点"), 32, PAPER, "middle")
            gained, lost = pair["gained"], pair["lost"]
            self.text(center, 559, self.tr(f"{gained} gained · {lost} lost", f"改对 {gained} 题 · 改错 {lost} 题"), 23, MUTED, "middle")
            self.text(center, 599, f"95% CI  [{a:+.2f}, {b:+.2f}]", 22, MUTED, "middle")
        self.add(f'<path d="M50 633H1190" stroke="{GRID}" stroke-width="2"/>')
        note = self.tr(
            "Change with Python and the physics tip. Intervals resample all 17 circuits as groups.",
            "差值为工具组减去直接作答组。95% 区间按 17 条赛道分组重采样估计。",
        )
        self.text(620, 680, note, 23, PAPER, "middle")

    def comparison(self):
        scores = {"astra": ASTRA, **{key: BASE[key]["metrics"] for key in self.models[1:]}}
        if self.kind == "reference":
            scores = {key: r["per_year"]["2024"] for key, r in scores.items()}
        if len({r["n"] for r in scores.values()}) != 1:
            raise ValueError("Inconsistent sample counts")
        step = 350 / len(scores)
        w = step - 18
        for metric, center in zip(METRICS, CENTERS):
            for i, (key, row) in enumerate(scores.items()):
                x = center - 175 + step * (i + 0.5)
                height = 280 * row[metric]
                y = 462 - height
                fill = COLORS[key]
                self.add(
                    f'<path fill="{fill}" d="M{x - w / 2:.2f} 462v{-height + 6:.2f}l6-6h{w - 6:g}V462Z"/>'
                )
                self.text(
                    x, y - 10, f"{row[metric]:.2%}", 21 if len(scores) == 4 else 19, fill, "middle"
                )
        self.add(f'<path fill="#152136" d="M0 494h1240v{self.h - 494}H0z"/>')
        self.add('<path d="M620 518V' + str(self.h - 24) + '" stroke="#394b67" stroke-width="2"/>')
        for left, metric, ceiling in [(48, "nll", 3), (664, "brier", 1)]:
            self.text(left, 539, "NLL" if metric == "nll" else "BRIER", 28, italic=True)
            if metric == "nll":
                self.text(left + 76, 538, self.tr("Log loss", "正确弯道的对数损失"), 20)
            else:
                self.text(left + 108, 538, self.tr("Squared error", "所有弯道的平方误差"), 20)
            self.text(left + 524, 538, self.tr("LOWER IS BETTER", "越低越好"), 20, MUTED, "end")
            for i, (key, row) in enumerate(scores.items()):
                y = 560 + i * 43
                value = row[metric]
                length = 414 * value / ceiling
                self.add(f'<path fill="#293954" d="M{left} {y}h414v31H{left}z"/>')
                self.add(f'<path fill="{COLORS[key]}" d="M{left} {y}h{length:.2f}l-9 31H{left}z"/>')
                self.text(left + 12, y + 23, "Astra" if key == "astra" else NAMES[key], 21, NIGHT)
                self.text(left + 524, y + 24, f"{value:.3f}", 24, COLORS[key], "end")

    def seasons(self):
        for metric, center in zip(METRICS, CENTERS):
            xs = [center - 144 + i * 96 for i in range(4)]
            for x, year in zip(xs, YEARS):
                self.text(x, 500, year, 21, MUTED, "middle")
            for key in reversed(self.models):
                scores = ASTRA if key == "astra" else BASE[key]["metrics"]
                points = [
                    (x, 462 - 280 * scores["per_year"][year][metric]) for x, year in zip(xs, YEARS)
                ]
                coords = " ".join(f"{x},{y:.2f}" for x, y in points)
                width = 6 if key == "astra" else 3.5
                self.add(
                    f'<polyline points="{coords}" stroke="{COLORS[key]}" fill="none" stroke-linejoin="round" stroke-width="{width}"/>'
                )
                for (x, y), year in zip(points, YEARS):
                    self.add(
                        f'<circle cx="{x}" cy="{y:.2f}" r="{width + 2}" stroke="{NIGHT}" stroke-width="2" fill="{COLORS[key]}"/>'
                    )
                    if key == "astra":
                        # Keep the highlighted label clear of the other curves, even at crossings.
                        highest = max(
                            s["per_year"][year][metric]
                            for s in [ASTRA, *(BASE[k]["metrics"] for k in self.models[1:])]
                        )
                        top = min(y - 20, 462 - 280 * highest - 18)
                        self.text(
                            x, top, f"{scores['per_year'][year][metric]:.2%}", 20, LIME, "middle"
                        )
        self.add('<path fill="#172338" d="M0 526h1240v100H0z"/>')
        for index, year in enumerate(YEARS):
            counts = COVERAGE[year]
            x = 155 + 310 * index
            if index:
                self.add(f'<path d="M{x - 155} 543l-14 64" stroke="#40516a" stroke-width="2"/>')
            n = counts["n"]
            drivers = len(counts["drivers"])
            teams = len(counts["teams"])
            self.text(
                x, 567, self.tr(f"{year}  /  {n} clips", f"{year}  /  {n} 题"), 24, PAPER, "middle"
            )
            self.text(
                x,
                599,
                self.tr(f"{drivers} drivers · {teams} teams", f"{drivers} 位车手 · {teams} 支车队"),
                20,
                MUTED,
                "middle",
            )

    def astra(self):
        """Display one original input pair and the exact model response."""
        tr = self.tr
        q = next(
            row
            for row in map(json.loads, (DATA / "questions.jsonl").read_bytes().splitlines())
            if row["id"] == EXAMPLE["id"]
        )
        if q["prompt"] != json.loads((HERE / "astra-medium.json").read_bytes())["config"]["prompt"]:
            raise ValueError("Example and run prompts differ")
        self.text(49, 142, tr("01   MAP IMAGE", "01   赛道图"), 26, COLORS["vector"])
        self.text(504, 142, tr("02   ONBOARD AUDIO", "02   车载录音"), 26, LIME)
        self.text(1190, 141, "WAV  /  16 kHz  /  6 s", 22, MUTED, "end")
        img = base64.b64encode((DATA / q["image"]).read_bytes()).decode("ascii")
        self.add(
            f'<image x="49" y="161" width="350" height="224" xlink:href="data:image/png;base64,{img}"/>'
        )
        self.text(451, 290, "+", 55, MUTED, "middle")
        with wave.open(str(DATA / q["audio"]), "rb") as wav:
            if wav.getparams()[:4] != (1, 2, 16000, 96000):
                raise ValueError("Expected six seconds of mono PCM16")
            pcm = struct.unpack("<96000h", wav.readframes(96000))
        peak = max(map(abs, pcm))
        self.add('<rect x="500" y="161" width="692" height="224" rx="14" fill="#18263c"/>')
        for j in range(160):
            amplitude = 86 * max(map(abs, pcm[600 * j : 600 * (j + 1)])) / peak
            self.add(
                f'<path d="M{528 + 4 * j} {260 - amplitude:.1f}v{2 * amplitude:.1f}" stroke="{LIME}" stroke-width="3"/>'
            )
        self.add(
            '<path d="M846 175v156" stroke="#ff7455" stroke-width="4"/><path d="M834 172h24l-12 16Z" fill="#ff7455"/>'
        )
        self.text(524, 365, "0 s", 21, MUTED)
        self.text(
            846, 365, tr("3.00 s  /  TARGET", "3.00 秒  /  目标时刻"), 23, COLORS["png"], "middle"
        )
        self.text(1170, 365, "6 s", 21, MUTED, "end")
        self.add('<rect y="408" width="1240" height="230" fill="#19273c"/>')
        self.text(
            49, 446, tr("03   ENGLISH PROMPT", "03   英文提示词原文"), 26, COLORS["reference"]
        )
        prompt_lines = textwrap.wrap(
            q["prompt"], width=95, break_long_words=False, break_on_hyphens=False
        )
        if len(prompt_lines) > 5:
            raise ValueError("Reflow prompt before rendering")
        for j, line in enumerate(prompt_lines):
            self.add(
                f'<text x="49" y="{484 + 32 * j}" font-size="24" font-weight="400" fill="{PAPER}">{escape(line)}</text>'
            )
        self.text(49, 681, tr("04   JSON OUTPUT", "04   JSON 输出"), 26, LIME)
        self.text(
            1190,
            681,
            tr(
                "T1 → T10    /    0 ≤ p ≤ 1    /    SUM = 1",
                "T1 至 T10    /    0 ≤ p ≤ 1    /    总和为 1",
            ),
            22,
            MUTED,
            "end",
        )
        p = EXAMPLE["astra"]
        geometry = DATA / "geometry" / (Path(q["image"]).stem + ".json")
        n = len(json.loads(geometry.read_bytes())["sector"])
        for values in (p, EXAMPLE["png"]):
            if (
                len(values) != n
                or n != 10
                or not math.isclose(sum(values), 1)
                or not all(0 <= v <= 1 for v in values)
            ):
                raise ValueError("Expected ten probabilities in the example")
        output = json.dumps({"probabilities": p}, separators=(",", ":"))
        self.add(
            f'<text x="49" y="726" font-family="Consolas, monospace" font-size="23" fill="{PAPER}">{escape(output)}</text>'
        )
        self.add('<path d="M50 865H1190" stroke="#50617d" stroke-width="2"/>')
        for j, value in enumerate(p):
            x = 107 + 114 * j
            height = max(1.5, 120 * value)
            color = LIME if value == max(p) else COLORS["vector"]
            self.add(
                f'<rect x="{x - 34}" y="{865 - height:g}" width="68" height="{height:g}" fill="{color}"/>'
            )
            self.text(x, 855 - height, f"{value:.1%}", 21, color, "middle")
            self.text(x, 904, f"T{j + 1}", 22, PAPER, "middle")

    def baseline(self):
        """Training has a labeled target. Test time has a bank of candidate curves."""
        tr = self.tr
        blue = COLORS["vector"]
        orange = COLORS["png"]

        def box(x, y, w, title, sub, color):
            self.add(
                f'<rect x="{x}" y="{y}" width="{w}" height="85" rx="11" fill="#19283f" stroke="#3c4d68" stroke-width="2"/>'
            )
            self.text(x + w / 2, y + 34, title, 24, color, "middle")
            self.text(x + w / 2, y + 65, sub, 20, PAPER, "middle")

        def arrow(x, y, color):
            self.add(
                f'<path d="M{x} {y}h46m-12-10 12 10-12 10" stroke="{color}" stroke-width="4" fill="none" stroke-linejoin="round"/>'
            )

        def merge(y):
            for offset, color in [(0, LIME), (110, blue)]:
                self.add(
                    f'<path d="M815 {y + offset}H842V{y + 55}" fill="none" stroke="{color}" stroke-width="4"/>'
                )
            arrow(842, y + 55, PAPER)

        self.text(48, 141, tr("01   TRAIN ON OTHER CIRCUITS", "01   在其他赛道上训练"), 28, PAPER)
        self.text(
            1193,
            141,
            tr("Known turn → one target curve", "已知弯号，取出对应的目标曲线"),
            22,
            MUTED,
            "end",
        )
        box(48, 166, 290, tr("Training audio", "训练录音"), tr("6 seconds", "6 秒车载声音"), LIME)
        box(
            408,
            166,
            396,
            tr("X   /   540 audio features", "X   /   540 维音频特征"),
            tr("Band energy and pitch", "频带能量、音高与变化"),
            LIME,
        )
        box(
            48,
            276,
            290,
            tr("Map + turn label", "地图 + 正确弯号"),
            tr("PNG or Vector", "PNG 或 Vector"),
            blue,
        )
        box(
            408,
            276,
            396,
            tr("y   /   31 simulated speeds", "y   /   31 个模拟速度值"),
            tr("Physics model at the labeled turn", "物理模型模拟该弯的速度变化"),
            blue,
        )
        arrow(348, 208, LIME)
        arrow(348, 318, blue)
        merge(208)
        box(
            898,
            221,
            294,
            tr("Fit 220 trees", "训练 220 棵回归树"),
            "ExtraTrees   X → y",
            COLORS["reference"],
        )
        self.add('<path d="M48 391h1144" stroke="#485975" stroke-width="2"/>')
        self.text(48, 438, tr("02   TEST ON A NEW CIRCUIT", "02   在新赛道上预测"), 28, PAPER)
        self.text(
            1193,
            438,
            tr("Unknown turn → compare every candidate", "弯号未知，逐弯比较曲线"),
            22,
            MUTED,
            "end",
        )
        box(
            48,
            462,
            290,
            tr("New audio", "待测录音"),
            tr("540 features", "同样提取 540 维特征"),
            LIME,
        )
        box(
            408,
            462,
            396,
            tr("Fitted trees", "训练好的回归树"),
            tr("Predict one 31-point speed curve", "估计一条含 31 个点的速度曲线"),
            LIME,
        )
        box(
            48,
            572,
            290,
            tr("New map", "待测赛道图"),
            tr("Pixels or coordinates", "像素或坐标"),
            blue,
        )
        box(
            408,
            572,
            396,
            tr("Physics model", "物理模型"),
            tr("Simulate a curve for each turn", "为每个弯模拟一条速度曲线"),
            blue,
        )
        arrow(348, 504, LIME)
        arrow(348, 614, blue)
        merge(504)
        box(
            898,
            517,
            294,
            tr("Match curves", "比较曲线"),
            tr("Errors → probabilities", "误差 → 各弯概率"),
            COLORS["reference"],
        )
        self.add('<path d="M0 689h1240v252H0Z" fill="#172338"/>')
        self.text(48, 731, tr("03   PNG EXAMPLE", "03   PNG 实例"), 24)
        for x, label, color in [
            (310, tr("Audio", "录音估计"), LIME),
            (475, "T7", orange),
            (575, "T9", blue),
        ]:
            self.add(f'<path d="M{x} 724h27" stroke="{color}" stroke-width="5"/>')
            self.text(x + 38, 731, label, 20, color)
        self.text(703, 731, tr("Highest probabilities", "概率最高的三个弯"), 24)
        for v in [40, 60, 80]:
            y = 890 - 2.5 * (v - 30)
            self.text(121, y + 7, f"{v} m/s", 18, MUTED, "end")
            self.add(f'<path d="M136 {y}h507" stroke="#41516c" stroke-width="2"/>')
        self.add(
            '<path d="M389 750v140" stroke="#9bacc4" stroke-width="2" stroke-dasharray="5 5"/>'
        )
        for x, label in [(136, "0 s"), (389, "3 s"), (643, "6 s")]:
            self.text(x, 917, label, 19, MUTED, "middle")
        for values, color in [
            (EXAMPLE["candidate_speed_mps"]["7"], orange),
            (EXAMPLE["candidate_speed_mps"]["9"], blue),
            (EXAMPLE["audio_speed_mps"], LIME),
        ]:
            points = " ".join(
                f"{136 + i * 16.9:.1f},{890 - 2.5 * (v - 30):.1f}" for i, v in enumerate(values)
            )
            self.add(
                f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="4" stroke-linejoin="round"/>'
            )
        ranked = sorted(enumerate(EXAMPLE["png"], 1), key=lambda item: -item[1])
        for j, (turn, p) in enumerate(ranked[:3]):
            y = 760 + j * 52
            self.text(703, y + 21, f"T{turn}", 22)
            self.add(
                f'<path d="M770 {y}h307v25H770Z" fill="#314361"/><path d="M770 {y}h{p * 1535:.1f}v25H770Z" fill="{orange}"/>'
            )
            self.text(1193, y + 21, f"{p:.2%}", 22, PAPER, "end")

    def render(self):
        self.header()
        if self.kind == "astra":
            self.astra()
        elif self.kind == "baseline":
            self.baseline()
        elif self.kind == "paired":
            self.paired()
        else:
            self.legend()
            self.metric_axis()
            if self.kind == "seasons":
                self.seasons()
            else:
                self.comparison()
        self.add("</g>\n</svg>\n")
        result = "\n".join(self.out)
        ET.fromstring(result)
        return result.encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail on stale figures")
    args = parser.parse_args()
    for kind in KINDS:
        for zh in (False, True):
            path = HERE / (kind + (".zh-CN" if zh else "") + ".svg")
            content = Figure(zh, kind).render()
            if args.check:
                if path.read_bytes() != content:
                    raise SystemExit(f"Regenerate {path} with python docs/results/render.py")
            else:
                path.write_bytes(content)
