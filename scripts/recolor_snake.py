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

    for cls, c, r in cells:
        color = shade(max(counts.get((c + off, r), 0), 1))
        svg = re.sub(rf"(\.c\.{cls}\{{fill:)var\(--c\d\)", rf"\g<1>{color}", svg, count=1)
        svg = re.sub(rf"(@keyframes {cls}\{{[\d.]+%\{{fill:)var\(--c\d\)", rf"\g<1>{color}", svg, count=1)

    svg = re.sub(r"--cs:#[0-9a-fA-F]+", f"--cs:{SNAKE}", svg)
    svg = re.sub(r"--ce:#[0-9a-fA-F]+", f"--ce:{EMPTY}", svg)
    return svg


if __name__ == "__main__":
    snake, data = Path(sys.argv[1]), Path(sys.argv[2])
    payload = json.loads(data.read_text(encoding="utf-8"))
    # snk runs as root in CI, so write a new file rather than overwriting its output
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else snake
    out.write_text(recolor(snake.read_text(encoding="utf-8"), payload), encoding="utf-8")
    print("recolored", snake, "->", out)
