"""Stack every profile section into ONE svg, framed by a pastel border that runs
unbroken from the header to the footer.

GitHub can't draw borders around README content and always leaves gaps between
images, so the only way to get a continuous frame is a single image. Each section's
markup is inlined (not embedded as an <image>: browsers freeze every animation of an
SVG shown as an image once it contains SVG images), with its classes, ids, keyframes
and font names prefixed so the sections can't clash.

usage:
  python scripts/build_profile.py <out.svg> --stats battle-stats.svg --snake snake.svg
Run by .github/workflows/snake.yml after the stats card and the snake are built.
"""
import argparse
import base64
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_cards import _namespace, ASSETS, DEEP_PINK, LAVENDER, PINK, WHITE, esc, fonts_css, sparkle  # noqa: E402

W = 880
BG = "#0d1117"
INTRO = [
    "こんにちは! I'm Chu Quoc Tuan ♪",
    "Weeks of coding can save you hours of planning",
    "It works on my machine, so we ship my machine",
]
OUTRO = ["Keep coding & rock on!", "またね~ See you next commit!"]


def data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def size_of(svg: Path) -> tuple[float, float]:
    head = svg.read_text(encoding="utf-8")[:4000]
    tag = re.search(r"<svg[^>]*>", head).group(0)
    return float(re.search(r'width="([\d.]+)"', tag).group(1)), float(re.search(r'height="([\d.]+)"', tag).group(1))


def img(href: str, x: float, y: float, w: float, h: float) -> str:
    return f'<image href="{href}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"/>'


STYLES: list[str] = []  # CSS collected from the inlined sections


def scoped(svg: str, ns: str) -> tuple[str, str]:
    """Prefix a section's classes, ids, keyframes and fonts with `ns`; return (css, inner markup)."""
    svg = re.sub(r"<\?xml[^>]*>|<!--.*?-->|<desc>.*?</desc>", "", svg, flags=re.S)
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", svg, flags=re.S))
    body = re.sub(r"<style[^>]*>.*?</style>", "", svg, flags=re.S)
    body = body[body.index(">", body.index("<svg")) + 1 : body.rindex("</svg>")]

    classes = {c for attr in re.findall(r'class="([^"]+)"', body) for c in attr.split()}
    frames = set(re.findall(r"@keyframes ([\w-]+)", css))

    css = re.sub(r"\.([A-Za-z_][\w-]*)", lambda m: f".{ns}-{m[1]}" if m[1] in classes else m[0], css)
    css = re.sub(r"@keyframes ([\w-]+)", lambda m: f"@keyframes {ns}-{m[1]}", css)

    def anim(m):
        return m[1] + re.sub(r"[\w-]+", lambda t: f"{ns}-{t[0]}" if t[0] in frames else t[0], m[2])
    css = re.sub(r"(animation(?:-name)?:)([^;}]*)", anim, css)
    body = re.sub(r"(animation(?:-name)?:)([^;\"]*)", anim, body)
    css = re.sub(r"'(Pop|Round)'", lambda m: f"'{m[1]}-{ns}'", css)

    body = re.sub(r'class="([^"]+)"', lambda m: 'class="%s"' % " ".join(f"{ns}-{c}" for c in m[1].split()), body)
    body = _namespace(body, ns)
    return css, body


def svg_section(path: Path, x: float, y: float, width: float) -> tuple[str, float]:
    text = path.read_text(encoding="utf-8")
    tag = re.search(r"<svg[^>]*>", text).group(0)
    w, h = size_of(path)
    m = re.search(r'viewBox="([^"]+)"', tag)
    vb = m.group(1) if m else f"0 0 {w:g} {h:g}"
    ns = re.sub(r"\W", "", path.stem)
    css, inner = scoped(text, ns)
    STYLES.append(css)
    hh = h * width / w
    return f'<svg x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{hh:.1f}" viewBox="{vb}">{inner}</svg>', hh


def rotating_lines(lines: list[str], cls: str, y: float, period: float) -> tuple[str, str]:
    """Lines take turns: fade + rise in, hold, fade out. The first one is visible at t=0."""
    n = len(lines)
    out = []
    for i, line in enumerate(lines):
        delay = -0.15 * period / n + i * period / n  # negative start → line 0 already shown
        out.append(f'<text class="{cls} rot" style="animation-name:rot{cls};animation-duration:{period}s;animation-delay:{delay:.2f}s" '
                   f'x="{W / 2}" y="{y}" text-anchor="middle">{esc(line)}</text>')
    share = 100 / n
    keyframes = (f"@keyframes rot{cls}{{0%{{opacity:0;transform:translateY(8px)}}{share * .15:.1f}%{{opacity:1;transform:none}}"
                 f"{share * .85:.1f}%{{opacity:1;transform:none}}{share:.1f}%,100%{{opacity:0;transform:translateY(-6px)}}}}")
    return "".join(out), keyframes


def build(stats: Path, snake: Path) -> str:
    parts, y = [], 0

    # header
    banner, bh = svg_section(ASSETS / "banner.svg", 0, 0, W)
    y = bh + 6

    # intro lines
    intro, kf = rotating_lines(INTRO, "intro", y + 26, 12)
    parts.append(intro)
    y += 58

    # idol + character card
    H = 300
    card_w, card_h = size_of(ASSETS / "profile-card.svg")
    gif_w = 420 * H / 399
    cw = card_w * H / card_h
    x0 = (W - gif_w - 20 - cw) / 2
    parts.append(img(data_uri(ASSETS / "idol.gif", "image/gif"), x0, y, gif_w, H))
    parts.append(svg_section(ASSETS / "profile-card.svg", x0 + gif_w + 20, y, cw)[0])
    y += H + 30

    # skill tree, stats, snake
    for path, gap in ((ASSETS / "skill-tree.svg", 24), (stats, 24), (snake, 10)):
        s, h = svg_section(path, 22, y, W - 44)
        parts.append(s)
        y += h + gap

    # rock hand + outro
    rw = 200
    rh = 160 * rw / 300
    parts.append(img(data_uri(ASSETS / "rock.gif", "image/gif"), (W - rw) / 2, y, rw, rh))
    y += rh + 8
    outro, kf2 = rotating_lines(OUTRO, "outro", y + 20, 8)
    parts.append(outro)
    y += 40

    fw, fh = size_of(ASSETS / "footer.svg")
    footer, _ = svg_section(ASSETS / "footer.svg", 0, y, W)
    total = y + fh

    # the frame: two soft gradient rails, banner and footer drawn on top so the rails grow out of them
    rail_top, rail_bot = bh - 70, y + 60
    rails = "".join(
        f'<line x1="{x}" y1="{rail_top}" x2="{x}" y2="{rail_bot}" stroke="url(#rail)" stroke-width="6" opacity=".4" filter="url(#glow)"/>'
        f'<line x1="{x}" y1="{rail_top}" x2="{x}" y2="{rail_bot}" stroke="url(#rail)" stroke-width="2" stroke-linecap="round"/>'
        for x in (1, W - 1)
    )
    stars = "".join(sparkle(x, yy, r, d, c) for x, yy, r, d, c in (
        (1, bh + 120, 4, 0, WHITE), (W - 1, bh + 420, 4, 1.2, WHITE),
        (1, bh + 900, 4, .6, WHITE), (W - 1, bh + 1250, 4, 1.8, WHITE),
        (1, bh + 1600, 4, 2.2, WHITE), (W - 1, bh + 1900, 4, .3, WHITE),
    ) if yy < rail_bot - 40)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{total:.0f}" viewBox="0 0 {W} {total:.0f}">
<defs>
  <linearGradient id="rail" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="420" spreadMethod="reflect">
    <stop offset="0" stop-color="{DEEP_PINK}"/><stop offset=".45" stop-color="{WHITE}"/><stop offset="1" stop-color="#9a7dd4"/>
    <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="0 840" dur="12s" repeatCount="indefinite"/>
  </linearGradient>
  <filter id="glow" x="-5" y="-.1" width="11" height="1.2"><feGaussianBlur stdDeviation="2.5"/></filter>
</defs>
<style>
{''.join(STYLES)}
{fonts_css("".join(INTRO + OUTRO), "")}
.intro{{font:22px 'Pop';fill:#d97aa6}}
.outro{{font:18px 'Pop';fill:{DEEP_PINK}}}
.rot{{opacity:0;animation-timing-function:linear;animation-iteration-count:infinite;transform-box:fill-box}}
{kf}
{kf2}
.tw{{transform-box:fill-box;transform-origin:center;animation:tw 2.4s ease-in-out infinite}}
@keyframes tw{{0%,100%{{opacity:.15;transform:scale(.5)}}50%{{opacity:1;transform:scale(1)}}}}
</style>
<rect x="0" y="0" width="{W}" height="{total:.0f}" fill="{BG}"/>
{rails}
{''.join(parts)}
{stars}
{banner}
{footer}
</svg>
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--stats", required=True)
    ap.add_argument("--snake", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(Path(a.stats), Path(a.snake)), encoding="utf-8")
    print("wrote", out, f"{out.stat().st_size // 1024} KB")
