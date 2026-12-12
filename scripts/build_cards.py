"""Build the profile's character card and skill tree as self-contained SVGs.

usage: python scripts/build_cards.py
writes: assets/profile-card.svg, assets/skill-tree.svg

Fonts (Mochiy Pop One, M PLUS Rounded 1c) are subset by Google Fonts to just the
characters used and embedded, so the text looks the same everywhere.
Icons come from https://skillicons.dev (MIT), Simple Icons (CC0) and Devicon (MIT),
and are inlined.
Edit the data below and re-run to update.
"""
import base64
import html
import re
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

PINK, LAVENDER, WHITE = "#e8a0c2", "#a98dd6", "#ffffff"
DEEP_PINK, INK, PANEL, TEXT = "#d97aa6", "#2a2436", "#17131f", "#f4eefb"

# ─────────────────────────── data ───────────────────────────
CARD = {
    "kicker": "CHARACTER PROFILE",
    "name": "Chu Quoc Tuan",
    "alias": "Julytus",
    "badge": "online",
    "rows": [
        ("CLASS", ["Backend Developer"]),
        ("ORIGIN", ["Vietnam"]),
        ("SKILL", ["Turning coffee into APIs"]),
        ("WEAKNESS", ["“Just one more feature...”"]),
        ("BUFF", ["Music on → +99 focus ♪"]),
    ],
    "motto": "SHIPP ITTTTTT !!!!!!"
}

TREE_ROOT = "Julytus"
# icon spec: "java" = skillicons.dev id · "si:slug" = Simple Icons · "dv:path" = Devicon · "txt:WORD:#color" = text tile
BRANCHES = [
    ("Backend", PINK, [
        ("java", "Java"), ("spring", "Spring"), ("si:springboot", "Spring Boot"), ("maven", "Maven"),
        ("hibernate", "Hibernate"), ("txt:jOOQ:#5fb0ff", "jOOQ"), ("si:flyway", "Flyway"), ("si:swagger", "Swagger"),
    ]),
    ("Data & Messaging", LAVENDER, [
        ("mysql", "MySQL"), ("postgres", "PostgreSQL"), ("dv:microsoftsqlserver/microsoftsqlserver-original", "SQL Server"),
        ("redis", "Redis"), ("kafka", "Kafka"), ("si:minio", "MinIO"),
    ]),
    ("Frontend", WHITE, [
        ("react", "React"), ("ts", "TypeScript"), ("vite", "Vite"), ("tailwind", "Tailwind"),
        ("si:tanstack", "TanStack"), ("si:shadcnui", "shadcn/ui"),
    ]),
    ("DevOps & Security", PINK, [
        ("docker", "Docker"), ("nginx", "Nginx"), ("githubactions", "Actions"), ("cloudflare", "Cloudflare"),
        ("si:jsonwebtokens", "JWT"),
    ]),
    ("Observability", LAVENDER, [("prometheus", "Prometheus"), ("grafana", "Grafana")]),
    ("Tools", WHITE, [
        ("git", "Git"), ("postman", "Postman"), ("idea", "IntelliJ"), ("si:dbeaver", "DBeaver"), ("si:jira", "Jira"),
    ]),
]


# ─────────────────────────── helpers ───────────────────────────
def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def font_faces(family_query: str, alias: str, text: str) -> str:
    """Return @font-face rules with base64 woff2 subset to `text`."""
    if not text:
        return ""
    url = "https://fonts.googleapis.com/css2?family=%s&text=%s&display=block" % (
        family_query,
        urllib.parse.quote("".join(sorted(set(text)))),
    )
    css = get(url).decode()
    out = []
    for block in re.findall(r"@font-face\s*{[^}]*}", css):
        weight = re.search(r"font-weight:\s*(\d+)", block).group(1)
        src = re.search(r"url\(([^)]+)\)", block).group(1)
        data = base64.b64encode(get(src)).decode()
        out.append(
            f"@font-face{{font-family:'{alias}';font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}"
        )
    return "".join(out)


def fonts_css(display_text: str, body_text: str) -> str:
    return font_faces("Mochiy+Pop+One", "Pop", display_text) + font_faces(
        "M+PLUS+Rounded+1c:wght@500;800", "Round", body_text
    )


TILE_BG = "#242938"  # same tile as skillicons' dark theme


def _namespace(inner: str, ns: str) -> str:
    """Prefix ids so gradients from different icons don't collide."""
    for i in set(re.findall(r'id="([^"]+)"', inner)):
        inner = inner.replace(f'id="{i}"', f'id="{ns}-{i}"')
        inner = inner.replace(f"url(#{i})", f"url(#{ns}-{i})")
        inner = inner.replace(f'href="#{i}"', f'href="#{ns}-{i}"')
    return inner


def _inner(svg: str) -> tuple[str, str]:
    svg = re.sub(r"<\?xml[^>]*>|<!--.*?-->|<title>.*?</title>", "", svg, flags=re.S)
    head = svg[svg.index("<svg") : svg.index(">", svg.index("<svg")) + 1]
    vb = re.search(r'viewBox="([^"]+)"', head).group(1)
    return vb, svg[len(head) + svg.index("<svg") : svg.rindex("</svg>")]


def _readable(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return hex_color if 0.2126 * r + 0.7152 * g + 0.0722 * b > 70 else "#ffffff"


def icon(spec: str, x: float, y: float, size: float) -> str:
    tile = f'<rect width="256" height="256" rx="60" fill="{TILE_BG}"/>'
    ns = re.sub(r"[^a-z0-9]", "", spec.lower())
    if spec.startswith("txt:"):
        _, word, color = spec.split(":")
        body = (f'{tile}<text x="128" y="150" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" '
                f'font-weight="700" font-size="74" fill="{color}">{esc(word)}</text>')
    elif spec.startswith("si:"):
        slug = spec[3:]
        raw = get(f"https://cdn.simpleicons.org/{slug}").decode()
        color = _readable(re.search(r'fill="(#[0-9a-fA-F]{6})"', raw).group(1))
        vb, inner = _inner(raw)
        body = f'{tile}<svg x="56" y="56" width="144" height="144" viewBox="{vb}" fill="{color}">{inner}</svg>'
    elif spec.startswith("dv:"):
        raw = get(f"https://raw.githubusercontent.com/devicons/devicon/master/icons/{spec[3:]}.svg").decode()
        vb, inner = _inner(raw)
        body = f'{tile}<svg x="44" y="44" width="168" height="168" viewBox="{vb}">{_namespace(inner, ns)}</svg>'
    else:
        raw = get(f"https://skillicons.dev/icons?i={spec}").decode()
        body = _namespace(raw[raw.index(">") + 1 : raw.rindex("</svg>")], ns)
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 256 256">{body}</svg>'


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def sparkle(x, y, r, delay, color=WHITE):
    p = f"M{x},{y - r} Q{x},{y} {x + r},{y} Q{x},{y} {x},{y + r} Q{x},{y} {x - r},{y} Q{x},{y} {x},{y - r}Z"
    return f'<path class="tw" style="animation-delay:{delay}s" d="{p}" fill="{color}"/>'


# ─────────────────────────── character card ───────────────────────────
def build_card() -> str:
    W = 460
    c = CARD
    display = c["kicker"] + c["name"] + c["alias"] + c["motto"] + "✦♪♫"
    body = c["badge"] + "".join(l + "".join(v) for l, v in c["rows"])
    rows_svg, y = [], 182
    for label, lines in c["rows"]:
        rows_svg.append(f'<text class="lbl" x="28" y="{y}">{esc(label)}</text>')
        for i, line in enumerate(lines):
            rows_svg.append(f'<text class="val" x="138" y="{y + i * 21}">{esc(line)}</text>')
        y += 32 + 21 * (len(lines) - 1)
    H = y + 30  # card height follows the number of rows
    alias_w = len(c["alias"]) * 10 + 30
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{PINK}"/><stop offset=".5" stop-color="{WHITE}"/><stop offset="1" stop-color="{LAVENDER}"/></linearGradient>
  <linearGradient id="dv" x1="0" x2="1"><stop offset="0" stop-color="{PINK}"/><stop offset="1" stop-color="{LAVENDER}" stop-opacity="0"/></linearGradient>
  <radialGradient id="glow" cx=".85" cy="0" r=".9"><stop offset="0" stop-color="{LAVENDER}" stop-opacity=".22"/><stop offset="1" stop-color="{LAVENDER}" stop-opacity="0"/></radialGradient>
</defs>
<style>
{fonts_css(display, body)}
.k{{font:12px 'Pop';letter-spacing:3px;fill:{LAVENDER}}}
.n{{font:30px 'Pop';fill:{WHITE}}}
.pill{{font:13px 'Pop';fill:{INK}}}
.st{{font:800 12px 'Round';fill:{TEXT}}}
.lbl{{font:800 11px 'Round';letter-spacing:2px;fill:{LAVENDER}}}
.val{{font:500 15px 'Round';fill:{TEXT}}}
.m{{font:14px 'Pop';fill:{PINK}}}
.note{{font:18px 'Pop';fill:{PINK};animation:float 4s ease-in infinite backwards}}
.tw{{transform-box:fill-box;transform-origin:center;animation:tw 2.4s ease-in-out infinite}}
.dot{{animation:pulse 1.6s ease-in-out infinite}}
@keyframes tw{{0%,100%{{opacity:.15;transform:scale(.5)}}50%{{opacity:1;transform:scale(1)}}}}
@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.25}}}}
@keyframes float{{0%{{opacity:0;transform:translateY(0)}}20%{{opacity:1}}100%{{opacity:0;transform:translateY(-46px)}}}}
</style>
<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" rx="20" fill="{PANEL}" stroke="url(#bd)" stroke-width="2.5"/>
<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" rx="20" fill="url(#glow)"/>
<text class="k" x="28" y="42">✦ {esc(c['kicker'])}</text>
<text class="n" x="28" y="88">{esc(c['name'])}</text>
<rect x="28" y="104" width="{alias_w}" height="26" rx="13" fill="{PINK}"/>
<text class="pill" x="{28 + alias_w / 2}" y="122" text-anchor="middle">{esc(c['alias'])}</text>
<rect x="{38 + alias_w}" y="104" width="86" height="26" rx="13" fill="{INK}" stroke="{LAVENDER}" stroke-opacity=".6"/>
<circle class="dot" cx="{54 + alias_w}" cy="117" r="4.5" fill="#9be8b8"/>
<text class="st" x="{66 + alias_w}" y="121.5">{esc(c['badge'])}</text>
<rect x="28" y="150" width="{W - 56}" height="1.5" fill="url(#dv)"/>
{''.join(rows_svg)}
<text class="m" x="{W / 2}" y="{H - 26}" text-anchor="middle">{esc(c['motto'])}</text>
<text class="note" x="392" y="70">♪</text>
<text class="note" x="416" y="96" style="animation-delay:1.3s">♫</text>
<text class="note" x="370" y="104" style="animation-delay:2.6s">♪</text>
{sparkle(430, 30, 7, 0)}{sparkle(340, 44, 4, .8, PINK)}{sparkle(424, 160, 5, 1.6, LAVENDER)}{sparkle(30, H - 22, 5, 1.1, PINK)}
</svg>
"""


# ─────────────────────────── skill tree ───────────────────────────
def build_tree() -> str:
    W, CW, GAP, M = 880, 270, 20, 15
    PER_ROW, S, COL, ROW_H, TOP = 4, 42, 63, 74, 50
    rows_needed = [max(-(-len(b[2]) // PER_ROW) for b in BRANCHES[i : i + 3]) for i in (0, 3)]
    card_h = [TOP + r * ROW_H + 8 for r in rows_needed]
    ROW_Y = [150, 150 + card_h[0] + 44]
    H = ROW_Y[1] + card_h[1] + 16
    cx = [M + CW / 2 + i * (CW + GAP) for i in range(3)]
    title = "SKILL TREE"
    display = title + TREE_ROOT + "".join(b[0] for b in BRANCHES) + "✦"
    body = "".join(lbl for b in BRANCHES for _, lbl in b[2])

    # connectors: root → bar1 → row1 cards; bar1 → (gaps) → bar2 → row2 cards
    bar1, bar2 = ROW_Y[0] - 22, ROW_Y[1] - 22
    gx = [M + CW + GAP / 2, M + 2 * CW + GAP * 1.5]
    segs = [f"M{W / 2},102 V{bar1}", f"M{cx[0]},{bar1} H{cx[2]}"]
    segs += [f"M{x},{bar1} V{ROW_Y[0]}" for x in cx]
    segs += [f"M{x},{bar1} V{bar2}" for x in gx]
    segs += [f"M{cx[0]},{bar2} H{cx[2]}"] + [f"M{x},{bar2} V{ROW_Y[1]}" for x in cx]
    d = " ".join(segs)
    nodes = "".join(f'<circle cx="{x}" cy="{b}" r="3.5" fill="{PINK}"/>' for b in (bar1, bar2) for x in cx)

    cards = []
    for i, (name, color, items) in enumerate(BRANCHES):
        x, y = M + (i % 3) * (CW + GAP), ROW_Y[i // 3]
        tiles = []
        for k, (spec, label) in enumerate(items):
            r, c = divmod(k, PER_ROW)
            n_in_row = min(PER_ROW, len(items) - r * PER_ROW)
            left = x + (CW - n_in_row * COL) / 2
            colx = left + c * COL + COL / 2
            ty = y + TOP + r * ROW_H
            tiles.append(icon(spec, colx - S / 2, ty, S))
            tiles.append(f'<text class="lb" x="{colx}" y="{ty + S + 15}" text-anchor="middle">{esc(label)}</text>')
        cards.append(
            '<g class="card">'
            f'<rect x="{x}" y="{y}" width="{CW}" height="{card_h[i // 3]}" rx="16" fill="{PANEL}" stroke="{color}" stroke-opacity=".55" stroke-width="1.5"/>'
            f'<circle cx="{x + 22}" cy="{y + 26}" r="5" fill="{color}"/>'
            f'<text class="bt" x="{x + 36}" y="{y + 31}" fill="{color}">{esc(name)}</text>'
            f"{''.join(tiles)}</g>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="rb" x1="0" x2="1"><stop offset="0" stop-color="{PINK}"/><stop offset="1" stop-color="{LAVENDER}"/></linearGradient>
</defs>
<style>
{fonts_css(display, body)}
.t{{font:26px 'Pop';fill:{DEEP_PINK}}}
.r{{font:16px 'Pop';fill:{WHITE}}}
.bt{{font:15px 'Pop'}}
.lb{{font:500 10.5px 'Round';fill:{TEXT};opacity:.85}}
.flow{{stroke-dasharray:6 12;animation:flow 1.1s linear infinite}}
.root{{animation:glow 2.4s ease-in-out infinite}}
.tw{{transform-box:fill-box;transform-origin:center;animation:tw 2.4s ease-in-out infinite}}
@keyframes flow{{to{{stroke-dashoffset:-36}}}}
@keyframes glow{{0%,100%{{stroke-opacity:.5}}50%{{stroke-opacity:1}}}}
@keyframes tw{{0%,100%{{opacity:.15;transform:scale(.5)}}50%{{opacity:1;transform:scale(1)}}}}
</style>
<text class="t" x="{W / 2}" y="38" text-anchor="middle">✦ {title} ✦</text>
{sparkle(W / 2 - 150, 24, 6, 0, PINK)}{sparkle(W / 2 + 152, 30, 5, 1.2, LAVENDER)}
<path d="{d}" fill="none" stroke="#3a3150" stroke-width="2.5"/>
<path class="flow" d="{d}" fill="none" stroke="{PINK}" stroke-width="2.5" stroke-linecap="round"/>
{nodes}
<rect class="root" x="{W / 2 - 90}" y="64" width="180" height="38" rx="19" fill="{INK}" stroke="url(#rb)" stroke-width="2"/>
<text class="r" x="{W / 2}" y="89" text-anchor="middle">{esc(TREE_ROOT)}</text>
{''.join(cards)}
</svg>
"""


# ─────────────────────────── header banner / footer wave ───────────────────────────
BANNER = {
    "kicker": "✦ welcome to my profile ✦",
    "title": "Julytus",
    "subtitle": "BACKEND DEVELOPER  ·  VIETNAM",
    "footer": "♪ thanks for stopping by ♪",
}

WAVE_CSS = """
.wv{animation:wv 9s linear infinite}
.wv2{animation:wv 14s linear infinite reverse}
.tw{transform-box:fill-box;transform-origin:center;animation:tw 2.4s ease-in-out infinite}
.note{animation:float 4.5s ease-in infinite backwards}
@keyframes wv{to{transform:translateX(-880px)}}
@keyframes tw{0%,100%{opacity:.15;transform:scale(.5)}50%{opacity:1;transform:scale(1)}}
@keyframes float{0%{opacity:0;transform:translateY(0)}20%{opacity:1}100%{opacity:0;transform:translateY(-50px)}}
"""


def wave(base, amp, down=False, top=0, bottom=None):
    """A periodic wave (period 880) drawn over 0..1760 so it can scroll seamlessly.
    Fills toward `top` (header) or toward `bottom` (footer)."""
    pts, x = [], 0
    for k in range(4):
        y_end = base
        mid = base + (amp if k % 2 == 0 else -amp)
        pts.append(f"C{x + 147},{mid} {x + 293},{mid} {x + 440},{y_end}")
        x += 440
    edge = f"V{bottom} H0 Z" if down else f"V{top} H0 Z"
    return f"M0,{base} " + " ".join(pts) + " " + edge


def build_banner() -> str:
    W, H = 880, 250
    b = BANNER
    display = b["kicker"] + b["title"] + "♪♫"
    body = b["subtitle"]
    main = "M0,0 H880 V178 C740,232 600,150 440,188 C280,226 150,150 0,196 Z"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="bg" x1="0" x2="1" y1="0" y2=".4"><stop offset="0" stop-color="{DEEP_PINK}"/><stop offset=".5" stop-color="#c4ade3"/><stop offset="1" stop-color="{LAVENDER}"/></linearGradient>
  <radialGradient id="shine" cx=".5" cy=".1" r=".7"><stop offset="0" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
</defs>
<style>
{fonts_css(display, body)}
{WAVE_CSS}
.k{{font:15px 'Pop';fill:#fff;opacity:.95;letter-spacing:2px}}
.t{{font:78px 'Pop';fill:#fff;animation:bob 3.2s ease-in-out infinite}}
.ts{{font:78px 'Pop';fill:#b45d8c;opacity:.45;animation:bob 3.2s ease-in-out infinite;animation-delay:-.25s}}
@keyframes bob{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-6px)}}}}
.s{{font:800 15px 'Round';fill:{INK};opacity:.7;letter-spacing:4px}}
.note{{font:22px 'Pop';fill:#fff}}
</style>
<path class="wv2" d="{wave(214, 14, top=0)}" fill="#cbbbe6"/>
<path class="wv" d="{wave(200, 16, top=0)}" fill="#e3b1ca"/>
<path d="{main}" fill="url(#bg)"/>
<path d="{main}" fill="url(#shine)"/>
<text class="k" x="{W / 2}" y="46" text-anchor="middle">{esc(b['kicker'])}</text>
<text class="ts" x="{W / 2 + 4}" y="129" text-anchor="middle">{esc(b['title'])}</text>
<text class="t" x="{W / 2}" y="124" text-anchor="middle">{esc(b['title'])}</text>
<text class="s" x="{W / 2}" y="160" text-anchor="middle">{esc(b['subtitle'])}</text>
<text class="note" x="180" y="120">♪</text>
<text class="note" x="690" y="96" style="animation-delay:1.5s">♫</text>
<text class="note" x="742" y="140" style="animation-delay:3s">♪</text>
{sparkle(120, 60, 9, 0)}{sparkle(760, 50, 7, .9)}{sparkle(250, 150, 5, 1.7)}{sparkle(640, 165, 6, .4)}{sparkle(60, 130, 4, 1.2)}{sparkle(830, 110, 5, 2)}
</svg>
"""


def build_footer() -> str:
    W, H = 880, 120
    text = BANNER["footer"]
    main = "M0,120 V52 C150,10 300,86 440,50 C590,12 730,84 880,40 V120 Z"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="bg" x1="0" x2="1"><stop offset="0" stop-color="{LAVENDER}"/><stop offset=".5" stop-color="#c4ade3"/><stop offset="1" stop-color="{DEEP_PINK}"/></linearGradient>
</defs>
<style>
{fonts_css(text, "")}
{WAVE_CSS}
.f{{font:16px 'Pop';fill:#fff;letter-spacing:1px}}
</style>
<path class="wv2" d="{wave(30, 12, down=True, bottom=H)}" fill="#e3b1ca"/>
<path class="wv" d="{wave(40, 14, down=True, bottom=H)}" fill="#cbbbe6"/>
<path d="{main}" fill="url(#bg)"/>
<text class="f" x="{W / 2}" y="96" text-anchor="middle">{esc(text)}</text>
{sparkle(200, 92, 6, 0)}{sparkle(690, 86, 5, 1.1)}
</svg>
"""


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    for name, build in (
        ("profile-card.svg", build_card),
        ("skill-tree.svg", build_tree),
        ("banner.svg", build_banner),
        ("footer.svg", build_footer),
    ):
        (ASSETS / name).write_text(build(), encoding="utf-8")
        print("wrote", ASSETS / name, f"{(ASSETS / name).stat().st_size // 1024} KB")
