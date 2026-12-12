"""Draw the contribution snake ourselves, in the look of Platane/snk, but shaded and
eaten by our own levels: one shade per STEP contributions in a day, and the snake
finishes every cell of a darker shade before it moves on to a brighter one.

usage: python scripts/build_snake.py <out.svg> <contributions.json>
  contributions.json = the GraphQL response saved by build_stats.py --dump
"""
import datetime as dt
import json
import sys
from collections import deque
from pathlib import Path

STEP = 10
EMPTY = "#1d1927"
SNAKE = "#e58fbb"
# 10 shades: 1-9, 10-19, ..., 90-99, 100+  (dark violet -> orchid -> pink -> near white)
RAMP = ["#3f3560", "#54447e", "#6a539c", "#8162b5", "#9c6fc6", "#b77ccc",
        "#d083c0", "#e394bd", "#f0b6d2", "#ffe6f1"]

TICK = 100  # ms per snake step (same pace as snk)
SEGMENTS = [(0.8, 14.4, 4.5), (1.8, 12.3, 4.1), (2.6, 10.8, 3.6), (3.0, 9.9, 3.3)]  # offset, size, radius


def level(count: int) -> int:
    """0 = no contributions, 1..len(RAMP) = shade index + 1."""
    return 0 if count <= 0 else min(count // STEP, len(RAMP) - 1) + 1


def grid_from(payload: dict) -> tuple[int, dict]:
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    today = dt.date.today().isoformat()
    cells = {}
    for x, week in enumerate(weeks):
        for d in week["contributionDays"]:
            if d["date"] > today:
                continue
            y = (dt.date.fromisoformat(d["date"]).weekday() + 1) % 7  # Sunday on top
            cells[(x, y)] = d["contributionCount"]
    return len(weeks), cells


def crawl(width: int, levels: dict) -> tuple[list, dict]:
    """Greedy route: for each shade from dark to bright, walk (BFS) to the nearest uneaten
    cell of that shade. The snake may cross empty, eaten or same-shade cells, never brighter
    ones, and may leave the grid by one row/column to get around them."""
    left = {p: lv for p, lv in levels.items() if lv > 0}
    head = (0, -1)
    path, eaten = [head], {}

    def free(p, lv):
        x, y = p
        return -1 <= x <= width and -1 <= y <= 7 and left.get(p, 0) <= lv

    for lv in sorted(set(left.values())):
        while any(v == lv for v in left.values()):
            # if brighter cells wall a target in, allow crossing them (rare)
            for limit in (lv, len(RAMP) + 1):
                prev, q, goal = {head: None}, deque([head]), None
                while q:
                    p = q.popleft()
                    if left.get(p) == lv:
                        goal = p
                        break
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        n = (p[0] + dx, p[1] + dy)
                        if n not in prev and free(n, limit):
                            prev[n] = p
                            q.append(n)
                if goal is not None:
                    break
            route = []
            while goal != head:
                route.append(goal)
                goal = prev[goal]
            for p in reversed(route):
                path.append(p)
                if p in left:
                    eaten[p] = len(path) - 1
                    del left[p]
            head = path[-1]
    # leave the grid through the top so the loop restarts cleanly
    while head[1] > -1:
        head = (head[0], head[1] - 1)
        path.append(head)
    return path, eaten


def build(payload: dict) -> str:
    width, counts = grid_from(payload)
    levels = {p: level(c) for p, c in counts.items()}
    path, eaten = crawl(width, levels)
    steps = len(path) + 6  # short pause before the loop
    dur = steps * TICK

    def pct(i):
        return f"{100 * i / steps:.2f}%"

    css, cells = [], []
    for i, ((x, y), lv) in enumerate(sorted(levels.items())):
        attrs = f'x="{x * 16 + 2}" y="{y * 16 + 2}" rx="2" ry="2"'
        if lv == 0:
            cells.append(f'<rect class="c" {attrs}/>')
            continue
        color, t = RAMP[lv - 1], eaten[(x, y)]
        css.append(f"@keyframes c{i}{{{pct(t - .2)}{{fill:{color}}}{pct(t)},100%{{fill:{EMPTY}}}}}"
                   f".c.c{i}{{fill:{color};animation-name:c{i}}}")
        cells.append(f'<rect class="c c{i}" {attrs}/>')

    # snake: segment j follows the head j steps behind; keyframes only at corners
    snake = []
    for j, (off, size, r) in enumerate(SEGMENTS):
        pos = [path[max(i - j, 0)] for i in range(len(path))] + [path[-1]] * 6
        keep = [0] + [i for i in range(1, len(pos) - 1)
                      if (pos[i][0] - pos[i - 1][0], pos[i][1] - pos[i - 1][1])
                      != (pos[i + 1][0] - pos[i][0], pos[i + 1][1] - pos[i][1])] + [len(pos) - 1]
        frames = "".join(f"{pct(i)}{{transform:translate({pos[i][0] * 16}px,{pos[i][1] * 16}px)}}" for i in keep)
        frames += f"100%{{transform:translate({pos[-1][0] * 16}px,{pos[-1][1] * 16}px)}}"
        css.append(f"@keyframes s{j}{{{frames}}}.s.s{j}{{animation-name:s{j}}}")
        snake.append(f'<rect class="s s{j}" x="{off}" y="{off}" width="{size}" height="{size}" rx="{r}" ry="{r}"/>')

    # progress bar: one slice per eaten cell, in eating order
    order = sorted(eaten.items(), key=lambda e: e[1])
    bar_w = width * 16 - 0.5
    w = bar_w / max(len(order), 1)
    bar = []
    for k, (p, t) in enumerate(order):
        x = w * k
        css.append(f"@keyframes u{k}{{0%,{pct(t - .2)}{{transform:scale(0,1)}}{pct(t)},100%{{transform:scale(1,1)}}}}"
                   f".u.u{k}{{fill:{RAMP[levels[p] - 1]};animation-name:u{k};transform-origin:{x:.1f}px 0}}")
        bar.append(f'<rect class="u u{k}" height="12" width="{w + .5:.2f}" x="{x:.2f}" y="144"/>')

    return (
        f'<svg viewBox="-16 -32 {width * 16 + 32} 192" width="{width * 16 + 32}" height="192" xmlns="http://www.w3.org/2000/svg">'
        f"<style>"
        f".c{{shape-rendering:geometricPrecision;fill:{EMPTY};animation:none {dur}ms linear infinite;width:12px;height:12px}}"
        f".s{{shape-rendering:geometricPrecision;fill:{SNAKE};animation:none linear {dur}ms infinite}}"
        f".u{{transform-origin:0 0;transform:scale(0,1);animation:none linear {dur}ms infinite}}"
        f"{''.join(css)}</style>"
        f"{''.join(cells)}{''.join(bar)}{''.join(snake)}</svg>"
    )


if __name__ == "__main__":
    out, data = Path(sys.argv[1]), Path(sys.argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(json.loads(data.read_text(encoding="utf-8"))), encoding="utf-8")
    print("wrote", out, f"{out.stat().st_size // 1024} KB")
