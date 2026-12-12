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
import io
import urllib.parse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_cards import _namespace, get, ASSETS, DEEP_PINK, LAVENDER, PINK, WHITE, esc, fonts_css, sparkle  # noqa: E402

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


def measure(text: str, size: float):
    """Return a function giving the rendered width of a prefix of `text` in Mochiy Pop One."""
    from PIL import ImageFont  # pip install pillow
    css = get("https://fonts.googleapis.com/css2?family=Mochiy+Pop+One&text="
              + urllib.parse.quote("".join(sorted(set(text))))).decode()  # plain UA -> truetype
    font = ImageFont.truetype(io.BytesIO(get(re.search(r"url\(([^)]+)\)", css).group(1))), size)
    return font.getlength


def typing_lines(lines: list[str], cls: str, y: float, size: float, color: str, period_per_line: float = 5):
    """Type each line char by char with a blinking cursor, hold it, erase it, then the next line.
    Line 0 starts fully typed, so a still frame is never empty. Returns (markup, css)."""
    n = len(lines)
    P = period_per_line * n
    S = 100 / n  # each line owns S% of the cycle
    width = measure("".join(lines), size)
    out, css = [], []
    for i, line in enumerate(lines):
        chars = list(line)
        full = width(line)
        x0 = W / 2 - full / 2
        pre = [width(line[:k]) for k in range(len(chars) + 1)]
        # keyframes: type 0..45%S, hold to 85%S, erase to 95%S, hidden after
        kc, cur = [], []  # clip scale keyframes; cursor (time %, x offset)
        type_end, hold_end, erase_end = .45 * S, .85 * S, .95 * S
        m = len(chars)
        for k in range(m + 1):
            t = type_end * k / m
            kc.append(f"{t:.2f}%{{transform:scaleX({pre[k] / full + .002:.4f})}}")
            cur.append((t, pre[k]))
        steps = max(1, m // 3)  # erase three characters at a time
        for j in range(1, steps + 1):
            k = m - round(m * j / steps)
            t = hold_end + (erase_end - hold_end) * j / steps
            kc.append(f"{t:.2f}%{{transform:scaleX({pre[k] / full + .002:.4f})}}")
            cur.append((t, pre[k]))
        kc.append("100%{transform:scaleX(0)}")
        name = f"{cls}{i}"
        css.append(f"@keyframes {name}{{{''.join(kc)}}}")
        delay = -(type_end + 1) / 100 * P + i * P / n  # line 0 is already typed at t=0
        if delay > 0:  # keep every delay negative so no line sits un-animated (fully visible) at the start
            delay -= P
        # the cursor uses discrete SMIL (x + visibility): reliable everywhere, no compositor tricks
        times = ";".join(f"{t / 100:.4f}" for t, _ in cur)
        xs = ";".join(f"{x0 + 1 + dx:.1f}" for _, dx in cur)
        smil = f'dur="{P}s" begin="{delay:.2f}s" repeatCount="indefinite" calcMode="discrete"'
        out.append(
            f'<clipPath id="{name}"><rect class="tclip" style="animation:{name} {P}s step-end infinite;animation-delay:{delay:.2f}s" '
            f'x="{x0 - 2:.1f}" y="{y - size}" width="{full + 4:.1f}" height="{size * 1.5}"/></clipPath>'
            f'<text class="{cls}" clip-path="url(#{name})" x="{x0:.1f}" y="{y}">{esc(line)}</text>'
            f'<g class="blink"><rect x="{x0 + 1:.1f}" y="{y - size * .8:.1f}" width="2.5" height="{size * .95:.1f}" rx="1" fill="{color}" visibility="hidden">'
            f'<animate attributeName="x" values="{xs}" keyTimes="{times}" {smil}/>'
            f'<animate attributeName="visibility" values="visible;hidden" keyTimes="0;{erase_end / 100 + .0001:.4f}" {smil}/>'
            f'</rect></g>'
        )
    return "".join(out), "".join(css)


def build(stats: Path, snake: Path) -> str:
    parts, y = [], 0

    # header
    banner, bh = svg_section(ASSETS / "banner.svg", 0, 0, W)
    y = bh + 6

    # intro lines
    intro, kf = typing_lines(INTRO, "intro", y + 26, 22, "#d97aa6", 6)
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
    outro, kf2 = typing_lines(OUTRO, "outro", y + 20, 18, DEEP_PINK, 5)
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
.tclip{{transform-box:fill-box;transform-origin:left center}}
.blink{{animation:blink 1s step-end infinite}}
@keyframes blink{{50%{{opacity:0}}}}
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
