"""Recolor the snk contribution grid by commit count instead of GitHub's 4 quartile levels.

GitHub (and snk) only know 5 levels (0 + 4 quartiles). Here every STEP (10) contributions
in a day climbs one shade, so busier days visibly glow brighter.

usage: python scripts/recolor_snake.py <snake.svg> <contributions.json> [out.svg]
  contributions.json = the GraphQL response saved by build_stats.py --dump
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

STEP = 10
EMPTY = "#1d1927"
SNAKE = "#e58fbb"
# 10 shades: 1-9, 10-19, ..., 90-99, 100+  (dark violet -> orchid -> pink -> near white)
RAMP = ["#3f3560", "#54447e", "#6a539c", "#8162b5", "#9c6fc6", "#b77ccc",
        "#d083c0", "#e394bd", "#f0b6d2", "#ffe6f1"]


def shade(count: int) -> str:
    return RAMP[min(count // STEP, len(RAMP) - 1)]


def recolor(svg: str, payload: dict) -> str:
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    counts = {}  # (week, weekday) -> count
    for w, week in enumerate(weeks):
        for d in week["contributionDays"]:
            wd = (dt.date.fromisoformat(d["date"]).weekday() + 1) % 7  # Sunday = 0
            counts[(w, wd)] = d["contributionCount"]

    cells = [(cls, int(x) // 16, int(y) // 16)
             for cls, x, y in re.findall(r'<rect class="c (\w+)" x="(\d+)" y="(\d+)"', svg)]
    if not cells:
        return svg
    cols = max(int(x) for x in re.findall(r'<rect class="c[ \w]*" x="(\d+)"', svg)) // 16 + 1

    # snk draws the last `cols` weeks; allow a one-week drift and keep the best fit
    def fit(off):
        return sum(counts.get((c + off, r), 0) > 0 for _, c, r in cells)
    base = len(weeks) - cols
    off = max((base - 1, base, base + 1), key=fit)

    eaten = []  # (bucket, time % the cell gets eaten)
    for cls, c, r in cells:
        n = max(counts.get((c + off, r), 0), 1)
        color = shade(n)
        svg = re.sub(rf"(\.c\.{cls}\{{fill:)var\(--c\d\)", rf"\g<1>{color}", svg, count=1)
        svg = re.sub(rf"(@keyframes {cls}\{{[\d.]+%\{{fill:)var\(--c\d\)", rf"\g<1>{color}", svg, count=1)
        m = re.search(rf"@keyframes {cls}\{{[\d.]+%\{{fill:[^}}]*\}}([\d.]+)%", svg)
        if m:
            eaten.append((min(n // STEP, len(RAMP) - 1), float(m.group(1))))

    svg = rebuild_bar(svg, eaten)

    svg = re.sub(r"--cs:#[0-9a-fA-F]+", f"--cs:{SNAKE}", svg)
    svg = re.sub(r"--ce:#[0-9a-fA-F]+", f"--ce:{EMPTY}", svg)
    return svg


def rebuild_bar(svg: str, eaten: list[tuple[int, float]]) -> str:
    """snk's progress bar under the grid has one segment per GitHub level (4 colours).
    Redraw it with one segment per shade, each growing as the snake eats cells of that shade."""
    bars = re.findall(r'<rect class="u u\w+" height="([\d.]+)" width="([\d.]+)" x="([\d.]+)" y="([\d.]+)"/>', svg)
    if not bars or not eaten:
        return svg
    h, y = bars[0][0], bars[0][3]
    total_w = max(float(x) + float(w) for _, w, x, _ in bars)
    svg = re.sub(r'<rect class="u u\w+"[^>]*/>', "", svg)
    svg = re.sub(r"@keyframes u\w+\{(?:[^{}]*\{[^}]*\})*\}", "", svg)
    svg = re.sub(r"\.u\.u\w+\{[^}]*\}", "", svg)

    rects, css, x = [], [], 0.0
    for b in sorted({b for b, _ in eaten}):
        times = sorted(t for bb, t in eaten if bb == b)
        n = len(times)
        w = total_w * n / len(eaten)
        frames = [f"0%,{max(times[0] - .02, 0):.2f}%{{transform:scale(0,1)}}"]
        for k, t in enumerate(times, 1):
            end = f"{times[k] - .02:.2f}%" if k < n else "100%"
            frames.append(f"{t:.2f}%,{end}{{transform:scale({k / n:.3f},1)}}")
        name = f"u{b}"
        css.append(f"@keyframes {name}{{{''.join(frames)}}}"
                   f".u.{name}{{fill:{RAMP[b]};animation-name:{name};transform-origin:{x:.1f}px 0}}")
        rects.append(f'<rect class="u {name}" height="{h}" width="{w + .6:.1f}" x="{x:.1f}" y="{y}"/>')
        x += w
    svg = svg.replace("</style>", "".join(css) + "</style>", 1)
    return svg.replace("</svg>", "".join(rects) + "</svg>")


if __name__ == "__main__":
    snake, data = Path(sys.argv[1]), Path(sys.argv[2])
    payload = json.loads(data.read_text(encoding="utf-8"))
    # snk runs as root in CI, so write a new file rather than overwriting its output
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else snake
    out.write_text(recolor(snake.read_text(encoding="utf-8"), payload), encoding="utf-8")
    print("recolored", snake, "->", out)
