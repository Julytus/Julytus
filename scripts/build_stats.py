"""Build the "Battle Stats" card from live GitHub data, in the profile's pastel RPG style.

usage:
  GITHUB_TOKEN=... python scripts/build_stats.py <out.svg> [--user Julytus]
  python scripts/build_stats.py <out.svg> --data stats.json   # reuse a saved GraphQL response

Run daily by .github/workflows/snake.yml and published to the `output` branch.
Only public repositories are counted, so the numbers match what visitors can see.
"""
import argparse
import datetime as dt
import json
import math
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_cards import DEEP_PINK, INK, LAVENDER, PANEL, PINK, TEXT, WHITE, esc, fonts_css, sparkle  # noqa: E402

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""

BAR_COLORS = [PINK, LAVENDER, WHITE, DEEP_PINK, "#8f78bd"]
IGNORED_LANGS = {"HTML", "CSS", "SCSS", "Dockerfile", "Shell", "PowerShell", "Batchfile", "Makefile"}


def fetch(login: str, token: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(f"GitHub API error: {payload['errors']}")
    return payload


def summarize(payload: dict) -> dict:
    user = payload["data"]["user"]
    cc = user["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    days.sort(key=lambda d: d["date"])
    today = dt.date.today().isoformat()
    days = [d for d in days if d["date"] <= today]

    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        best = max(best, run)
    current = 0
    tail = days[:-1] if days and days[-1]["contributionCount"] == 0 else days  # today may still be empty
    for d in reversed(tail):
        if d["contributionCount"] == 0:
            break
        current += 1

    langs: dict[str, int] = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            if e["node"]["name"] not in IGNORED_LANGS:
                langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    total = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:5]

    return {
        "exp": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "stars": sum(r["stargazerCount"] for r in user["repositories"]["nodes"]),
        "repos": user["repositories"]["totalCount"],
        "streak": current,
        "best": best,
        "langs": [(name, size * 100 / total) for name, size in top],
    }


def build(s: dict) -> str:
    W, H = 880, 300
    level = int(math.sqrt(s["exp"]))
    lo, hi = level**2, (level + 1) ** 2
    progress = (s["exp"] - lo) / (hi - lo) if hi > lo else 0

    stats = [("COMMITS", s["commits"]), ("PULL REQ", s["prs"]), ("ISSUES", s["issues"]),
             ("STARS", s["stars"]), ("REPOS", s["repos"])]
    title = "BATTLE STATS"
    display = title + f"LV.{level}" + "COMBO" + "✦♪0123456789"
    body = ("EXP / to next level contributions this year days in a row best combo MP · top languages %."
            + "".join(k for k, _ in stats) + "".join(n for n, _ in s["langs"]) + "0123456789")

    # left panel: level + exp + stats
    L = []
    L.append(f'<circle cx="92" cy="128" r="46" fill="{INK}" stroke="url(#lv)" stroke-width="4"/>')
    L.append(f'<text class="lvs" x="92" y="114" text-anchor="middle">LV.</text>')
    L.append(f'<text class="lv" x="92" y="146" text-anchor="middle">{level}</text>')
    L.append(f'<text class="lbl" x="160" y="104">EXP</text>')
    L.append(f'<text class="num" x="420" y="104" text-anchor="end">{s["exp"]} / {hi}</text>')
    L.append(f'<rect x="160" y="114" width="260" height="12" rx="6" fill="{INK}"/>')
    L.append(f'<rect x="160" y="114" width="{max(12, 260 * progress):.1f}" height="12" rx="6" fill="url(#xp)"/>')
    L.append(f'<text class="sub" x="160" y="146">contributions this year · {hi - s["exp"]} to next level</text>')
    for i, (k, v) in enumerate(stats):
        x = 40 + i * 78
        L.append(f'<rect x="{x}" y="196" width="68" height="62" rx="12" fill="{INK}"/>')
        L.append(f'<text class="sv" x="{x + 34}" y="228" text-anchor="middle">{v}</text>')
        L.append(f'<text class="sk" x="{x + 34}" y="246" text-anchor="middle">{esc(k)}</text>')

    # right panel: combo + language MP bars
    R = []
    R.append(f'<text class="lbl" x="490" y="104">COMBO</text>')
    R.append(f'<text class="combo" x="490" y="146">{s["streak"]}</text>')
    R.append(f'<text class="sub" x="490" y="166">days in a row</text>')
    R.append(f'<text class="combo2" x="680" y="146">{s["best"]}</text>')
    R.append(f'<text class="sub" x="680" y="166">best combo</text>')
    R.append(f'<text class="lbl" x="490" y="198">MP · top languages</text>')
    for i, (name, pct) in enumerate(s["langs"]):
        y = 212 + i * 15
        R.append(f'<text class="ln" x="490" y="{y + 9}">{esc(name)}</text>')
        R.append(f'<rect x="590" y="{y}" width="200" height="9" rx="4.5" fill="{INK}"/>')
        R.append(f'<rect x="590" y="{y}" width="{max(9, 2 * pct):.1f}" height="9" rx="4.5" fill="{BAR_COLORS[i]}"/>')
        R.append(f'<text class="ln" x="840" y="{y + 9}" text-anchor="end">{pct:.1f}%</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{PINK}"/><stop offset=".5" stop-color="{WHITE}"/><stop offset="1" stop-color="{LAVENDER}"/></linearGradient>
  <linearGradient id="xp" x1="0" x2="1"><stop offset="0" stop-color="{PINK}"/><stop offset="1" stop-color="{LAVENDER}"/></linearGradient>
  <linearGradient id="lv" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{PINK}"/><stop offset="1" stop-color="{LAVENDER}"/></linearGradient>
</defs>
<style>
{fonts_css(display, body)}
.t{{font:22px 'Pop';fill:{DEEP_PINK}}}
.lv{{font:34px 'Pop';fill:{WHITE}}}
.lvs{{font:13px 'Pop';fill:{LAVENDER}}}
.lbl{{font:800 11px 'Round';letter-spacing:2px;fill:{LAVENDER}}}
.num{{font:800 13px 'Round';fill:{TEXT}}}
.sub{{font:500 12px 'Round';fill:{TEXT};opacity:.7}}
.sv{{font:20px 'Pop';fill:{WHITE}}}
.sk{{font:800 9px 'Round';letter-spacing:1px;fill:{PINK}}}
.combo{{font:36px 'Pop';fill:{PINK}}}
.combo2{{font:26px 'Pop';fill:{LAVENDER}}}
.ln{{font:500 11px 'Round';fill:{TEXT}}}
.tw{{transform-box:fill-box;transform-origin:center;animation:tw 2.4s ease-in-out infinite}}
@keyframes tw{{0%,100%{{opacity:.15;transform:scale(.5)}}50%{{opacity:1;transform:scale(1)}}}}
</style>
<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" rx="20" fill="{PANEL}" stroke="url(#bd)" stroke-width="2.5"/>
<text class="t" x="{W / 2}" y="44" text-anchor="middle">✦ {title} ✦</text>
{sparkle(W / 2 - 120, 30, 5, 0, PINK)}{sparkle(W / 2 + 124, 36, 4, 1.1, LAVENDER)}{sparkle(850, 30, 6, .6)}{sparkle(30, 274, 5, 1.6, PINK)}
<line x1="455" y1="84" x2="455" y2="262" stroke="{LAVENDER}" stroke-opacity=".25" stroke-width="1.5"/>
{''.join(L)}
{''.join(R)}
</svg>
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "Julytus"))
    ap.add_argument("--data", help="saved GraphQL response (JSON) instead of calling the API")
    ap.add_argument("--dump", help="also save the GraphQL response here (used by recolor_snake.py)")
    a = ap.parse_args()
    if a.data:
        payload = json.loads(Path(a.data).read_text(encoding="utf-8"))
    else:
        token = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")
        payload = fetch(a.user, token)
    if a.dump:
        Path(a.dump).parent.mkdir(parents=True, exist_ok=True)
        Path(a.dump).write_text(json.dumps(payload), encoding="utf-8")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(summarize(payload)), encoding="utf-8")
    print("wrote", out)
