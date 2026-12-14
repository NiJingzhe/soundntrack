"""Render the bilingual README figures from the scored runs. Standard library only."""

import argparse
import json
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
COVERAGE = json.loads((DATA / "coverage.json").read_bytes())
YEARS = sorted(ASTRA["per_year"])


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
        self.h = {"overall": 768, "reference": 811, "seasons": 626}[kind]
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
            "reference": self.tr("2024 COMPARISON", "2024 同题对比"),
            "seasons": self.tr("BY SEASON", "分赛季表现"),
        }[self.kind]
        info = {
            "overall": self.tr(
                f"{ASTRA['n']} CLIPS   /   2023–2026", f"{ASTRA['n']} 题   /   2023–2026"
            ),
            "reference": self.tr(
                f"{ASTRA['per_year']['2024']['n']} CLIPS   /   2024",
                f"{ASTRA['per_year']['2024']['n']} 题   /   2024",
            ),
            "seasons": self.tr("ASTRA VALUES SHOWN", "标注数值为 Astra 准确率"),
        }[self.kind]
        self.add(f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1240" height="{self.h}" viewBox="0 0 1240 {self.h}" role="img" aria-labelledby="title desc">
  <title id="title">Sound &amp; Track · {title}</title>
  <desc id="desc">{self.tr("Turn Top-1, Turn Top-3 and sector accuracy. Lime indicates Astra Medium.", "图中依次为弯道 Top-1、弯道 Top-3 和计时段准确率。荧光绿代表 Astra Medium。")}</desc>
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
        positions = (63, 492, 723, 931) if len(self.models) == 4 else (46, 415, 599, 748, 952)
        for x, key in zip(positions, self.models):
            self.add(f'<path d="M{x} 148l7-24h30l-7 24Z" fill="{COLORS[key]}"/>')
            self.text(x + 49, 145, NAMES[key], 25, COLORS[key] if key == "astra" else PAPER)

    def metric_axis(self):
        names = self.tr(
            ("TURN TOP-1", "TURN TOP-3", "SECTOR"), ("弯道 Top-1", "弯道 Top-3", "计时段")
        )
        for center, name in zip(CENTERS, names):
            self.text(center, 203, name, 28, PAPER, "middle", not self.zh)
        for pct in range(0, 81, 20):
            y = 462 - 2.8 * pct
            self.text(71, y + 7, f"{pct}%", 19, MUTED, "end")
            for center in CENTERS:
                stroke = "#7183a0" if pct == 0 else GRID
                self.add(
                    f'<path d="M{center - 175} {y:g}h350" stroke="{stroke}" stroke-width="2"/>'
                )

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

    def render(self):
        self.header()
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
    for kind in ("overall", "reference", "seasons"):
        for zh in (False, True):
            path = HERE / (kind + (".zh-CN" if zh else "") + ".svg")
            content = Figure(zh, kind).render()
            if args.check:
                if path.read_bytes() != content:
                    raise SystemExit(f"Regenerate {path} with python docs/results/render.py")
            else:
                path.write_bytes(content)
