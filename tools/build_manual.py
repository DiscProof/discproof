"""Build the user manual (docs/user/*.md) into one self-contained HTML page in the house style.

    .venv/bin/python tools/build_manual.py              # → build/discproof-manual.html
    .venv/bin/python tools/build_manual.py out.html
    .venv/bin/python tools/build_manual.py --package    # → src/discproof/help/guide.html

--package builds the app's own copy. Rebuild and commit it after changing the manual: the
User guide button (F1) opens it, and the RPM is built from git.

Chapters are the Markdown files in docs/user, in file-name order. `> [!NOTE]` and `> [!WARNING]`
blockquotes become
callout boxes with an icon and a label (never colour alone). An image on a line of its own,
`![alt text](images/name.png "Caption")`, becomes a figure: the 2× PNG from tools/screenshots.py is
embedded as WebP
and shown at half its pixel size, with the caption under it. Colours, sizes and radii come from the
app's design
tokens in Theme.qml; Inter and JetBrains Mono are embedded as WOFF2, subset to the characters the
manual uses. Dev
dependencies only (markdown-it-py, fonttools[woff]); the app doesn't need them.

Ported from Trailhead's tools/build_manual.py so the two manuals look alike: keep them in step.
"""

from __future__ import annotations

import base64
import html
import io
import re
import sys
from pathlib import Path
from types import SimpleNamespace

from fontTools import subset
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from discproof import __version__  # noqa: E402

DOCS = ROOT / "docs" / "user"
UI = ROOT / "src" / "discproof" / "ui"
ICONS = UI / "assets" / "icons"
FONT_DIR = UI / "assets" / "fonts"
LOGO = UI / "icons" / "com.ericstager.DiscProof.svg"
THEME_QML = UI / "qml" / "DiscProof" / "Theme.qml"
DEFAULT_OUT = ROOT / "build" / "discproof-manual.html"
PACKAGED = ROOT / "src" / "discproof" / "help" / "guide.html"
APP = "DiscProof"
CALLOUTS = {"NOTE": ("info", "Note", "info"), "WARNING": ("triangle-alert", "Warning", "warning")}
FONTS = [
    ("Inter", 400, "Inter-Regular.ttf"),
    ("Inter", 600, "Inter-SemiBold.ttf"),
    ("JetBrains Mono", 400, "JetBrainsMono-Regular.ttf"),
]


def _theme() -> SimpleNamespace:
    """The design tokens from Theme.qml, shaped like Trailhead's tokens module (DARK, SPACE, RADIUS,
    TYPE)."""
    qml = THEME_QML.read_text()
    props = dict(re.findall(r"readonly property \w+ (\w+): ([^/\n]+)", qml))

    def color(name: str) -> str:
        return props[name].strip().strip('"')

    def num(name: str) -> float:
        return float(props[name].strip())

    dark = SimpleNamespace(
        bg=color("bg"),
        surface=color("surface"),
        surface_2=color("surface2"),
        border=color("border"),
        border_strong=color("borderStrong"),
        text=color("text"),
        text_muted=color("textMuted"),
        text_faint=color("textFaint"),
        accent=color("accent"),
        info=color("info"),
        warning=color("warning"),
    )
    space = {i: int(num(f"s{i}")) for i in range(1, 9)}
    type_ = {
        "display": (int(num("sizeDisplay")),),
        "kpi_value": (int(num("sizeKpi")),),
        "title": (int(num("sizeTitle")),),
        "body": (int(num("sizeBody")),),
        "caption": (int(num("sizeCaption")),),
    }
    return SimpleNamespace(
        DARK=dark,
        SPACE=space,
        TYPE=type_,
        HOVER_ALPHA=num("hoverAlpha"),
        CAPTION_TRACKING=round(num("captionTracking") / num("sizeCaption"), 2),
        RADIUS={"sm": int(num("radiusSm")), "md": int(num("radiusMd")), "lg": int(num("radiusLg"))},
    )


tokens = _theme()


def slug(text: str) -> str:
    s = re.sub(r"<[^>]+>", "", text).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"


def icon_svg(name: str, color: str, size: int = 16) -> str:
    """A bundled Lucide icon, inline, stroked in `color` (the app uses stroke ~1.75)."""
    svg = (ICONS / f"{name}.svg").read_text()
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S).strip()
    svg = re.sub(r'class="[^"]*"', 'aria-hidden="true"', svg, count=1)
    svg = re.sub(r'width="\d+"', f'width="{size}"', svg, count=1)
    svg = re.sub(r'height="\d+"', f'height="{size}"', svg, count=1)
    return svg.replace('stroke="currentColor"', f'stroke="{color}"').replace(
        'stroke-width="2"', 'stroke-width="1.75"'
    )


def callouts(md_text: str, md: MarkdownIt) -> str:
    """Turn `> [!NOTE]` / `> [!WARNING]` blockquotes into callout HTML blocks."""
    p = tokens.DARK
    lines, out, i = md_text.split("\n"), [], 0
    while i < len(lines):
        m = re.match(r"^>\s*\[!(NOTE|WARNING)\]\s*$", lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        kind = m.group(1)
        body = []
        i += 1
        while i < len(lines) and lines[i].startswith(">"):
            body.append(re.sub(r"^>\s?", "", lines[i]))
            i += 1
        icon, title, role = CALLOUTS[kind]
        color = getattr(p, role)
        inner = md.render("\n".join(body))
        out += [
            "",
            f'<aside class="callout {role}"><div class="callout-head">{icon_svg(icon, color)}'
            f"<span>{title}</span></div>{inner}</aside>",
            "",
        ]
    return "\n".join(out)


FIGURE = re.compile(r'^!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)\s*$')
WEBP_QUALITY = 90  # lossy, but text in 2× screenshots stays sharp; about half the size of the PNG


def embed_image(path: Path) -> tuple[str, int, int]:
    """`path` as a WebP data URI, with its size in CSS pixels (the screenshots are taken at 2×)."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QImage

    img = QImage(str(path))
    if img.isNull():
        raise SystemExit(f"Can't read image {path}")
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not img.save(buf, "WEBP", WEBP_QUALITY):
        raise SystemExit(f"Can't encode {path} as WebP")
    return (
        f"data:image/webp;base64,{base64.b64encode(bytes(data)).decode()}",
        img.width() // 2,
        img.height() // 2,
    )


def figures(md_text: str, md: MarkdownIt) -> str:
    """Turn images on a line of their own into embedded <figure>s with the title as caption."""
    out = []
    for line in md_text.split("\n"):
        m = FIGURE.match(line)
        if not m:
            out.append(line)
            continue
        alt, src, caption = m.groups()
        if not alt:
            raise SystemExit(f"Image {src} has no alt text")
        uri, w, h = embed_image(DOCS / src)
        cap = f"<figcaption>{md.renderInline(caption)}</figcaption>" if caption else ""
        out += [
            "",
            f'<figure><img src="{uri}" alt="{html.escape(alt)}" width="{w}" height="{h}" '
            f'loading="lazy">{cap}</figure>',
            "",
        ]
    return "\n".join(out)


def render_chapter(n: int, path: Path, md: MarkdownIt) -> tuple[str, list[tuple[int, str, str]]]:
    """HTML for one chapter, its headings given ids (prefixed by the chapter) for the table of
    contents."""
    text = callouts(figures(path.read_text(), md), md)
    tokens_ = md.parse(text)
    toc: list[tuple[int, str, str]] = []
    seen: set[str] = set()
    for t_i, tok in enumerate(tokens_):
        if tok.type == "heading_open" and tok.tag in ("h1", "h2"):
            title = tokens_[t_i + 1].content
            base = f"c{n}" if tok.tag == "h1" else f"c{n}-{slug(title)}"
            hid, k = base, 2
            while hid in seen:
                hid, k = f"{base}-{k}", k + 1
            seen.add(hid)
            tok.attrSet("id", hid)
            toc.append((int(tok.tag[1]), title, hid))
    body = md.renderer.render(tokens_, md.options, {})
    # A table too wide for a phone scrolls inside its own frame instead of widening the page.
    body = body.replace("<table>", '<div class="table"><table>')
    body = body.replace("</table>", "</table></div>")
    return f'<section class="chapter">{body}</section>', toc


def font_faces(text: str) -> str:
    """@font-face rules with WOFF2 fonts subset to Latin plus every character in `text`."""
    chars = set(text) | {chr(c) for c in range(0x20, 0x7F)} | set("’‘“”–—…•·×÷−±≈→←▲▼▸⑂⇄✓◆○¼½√")
    unicodes = sorted(ord(c) for c in chars if not c.isspace() or c == " ")
    rules = []
    for family, weight, file in FONTS:
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "liga", "calt", "tnum"]
        font = subset.load_font(str(FONT_DIR / file), opts)
        sub = subset.Subsetter(opts)
        sub.populate(unicodes=unicodes)
        sub.subset(font)
        buf = io.BytesIO()
        subset.save_font(font, buf, opts)
        data = base64.b64encode(buf.getvalue()).decode()
        rules.append(
            f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:normal;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2');}}"
        )
    return "\n".join(rules)


ZOOM_JS = """<script>
// Click a screenshot to see it at full size; click again or press Escape to close.
document.addEventListener("click", e => {
  const open = document.querySelector(".zoom");
  if (open) { open.remove(); return; }
  if (e.target.matches("figure img")) {
    const z = document.createElement("div");
    z.className = "zoom";
    z.innerHTML = `<img src="${e.target.src}" alt="${e.target.alt}">`;
    document.body.append(z);
  }
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") document.querySelector(".zoom")?.remove();
});
</script>"""


def css() -> str:
    p = tokens.DARK
    s = tokens.SPACE
    r = tokens.RADIUS
    t = {k: v[0] for k, v in tokens.TYPE.items()}

    def tint(color: str, alpha: float) -> str:
        c = color.lstrip("#")
        return f"rgba({int(c[0:2], 16)},{int(c[2:4], 16)},{int(c[4:6], 16)},{alpha})"

    return f"""
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
html {{ scroll-padding-top: {s[6]}px; }}
body {{ margin: 0; background: {p.bg}; color: {p.text};
  font: 400 {t["title"]}px/1.65 'Inter', sans-serif;
  font-feature-settings: 'calt', 'kern'; }}
a {{ color: {p.accent}; text-decoration: none; }}
a:hover {{ text-decoration: underline; }}
a:focus-visible {{ outline: 2px solid {p.accent}; outline-offset: 2px; border-radius: {r["sm"]}px;
  }}
.layout {{ display: grid; grid-template-columns: 280px minmax(0, 1fr); min-height: 100vh; }}
nav.toc {{ position: sticky; top: 0; height: 100vh; overflow-y: auto; background: {p.surface};
  border-right: 1px solid {p.border}; padding: {s[6]}px {s[5]}px; }}
.brand {{ display: flex; align-items: center; gap: {s[3]}px; margin-bottom: {s[6]}px; }}
.brand svg, .brand img {{ width: 36px; height: 36px; }}
.brand b {{ display: block; font-size: {t["kpi_value"]}px; font-weight: 600; line-height: 1.2; }}
.brand small {{ color: {p.text_muted}; font-size: {t["caption"]}px; text-transform: uppercase;
  letter-spacing: {tokens.CAPTION_TRACKING}em; }}
nav.toc ol {{ list-style: none; margin: 0; padding: 0; }}
nav.toc li.h1 {{ margin-top: {s[3]}px; }}
nav.toc li.h1 > a {{ color: {p.text}; font-weight: 600; font-size: {t["body"]}px; }}
nav.toc li.h2 > a {{ color: {p.text_muted}; font-size: {t["body"]}px; display: block;
  padding: 2px 0 2px {s[3]}px;
  border-left: 1px solid {p.border}; }}
nav.toc li.h2 > a:hover {{ color: {p.text}; border-left-color: {p.accent}; text-decoration: none; }}
main {{ padding: {s[8]}px {s[8]}px {s[8] * 3}px; }}
.chapter {{ max-width: 820px; margin: 0 auto {s[8] * 2}px; }}
.chapter + .chapter {{ border-top: 1px solid {p.border}; padding-top: {s[8]}px; }}
h1, h2, h3 {{ line-height: 1.3; font-weight: 600; }}
h1 {{ font-size: {t["display"]}px; margin: 0 0 {s[5]}px; }}
h2 {{ font-size: {t["kpi_value"]}px; margin: {s[8]}px 0 {s[3]}px; }}
h3 {{ font-size: {t["title"]}px; margin: {s[6]}px 0 {s[2]}px; }}
p, ul, ol {{ margin: 0 0 {s[4]}px; }}
li {{ margin: {s[1]}px 0; }}
strong {{ font-weight: 600; }}
code {{ font-family: 'JetBrains Mono', monospace; font-size: 0.88em; background: {p.surface_2};
  border: 1px solid {p.border}; border-radius: {r["sm"]}px; padding: 1px 5px;
  font-feature-settings: 'calt' 0; overflow-wrap: anywhere; }}
pre {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: {r["md"]}px;
  padding: {s[3]}px {s[4]}px;
  overflow-x: auto; margin: 0 0 {s[4]}px; }}
pre code {{ background: none; border: 0; padding: 0; font-size: {t["body"]}px; line-height: 1.6; }}
.table {{ overflow-x: auto; margin: 0 0 {s[5]}px; background: {p.surface};
  border: 1px solid {p.border}; border-radius: {r["lg"]}px; }}
table {{ width: 100%; border-collapse: separate; border-spacing: 0; font-size: {t["body"]}px; }}
th, td {{ text-align: left; vertical-align: top; padding: {s[2]}px {s[3]}px;
  border-bottom: 1px solid {p.border}; }}
th {{ background: {p.surface_2}; color: {p.text_muted}; font-size: {t["caption"]}px;
  font-weight: 500;
  text-transform: uppercase; letter-spacing: {tokens.CAPTION_TRACKING}em; }}
tr:last-child td {{ border-bottom: 0; }}
tbody tr:hover td {{ background: {tint(p.accent, tokens.HOVER_ALPHA)}; }}
td code {{ white-space: nowrap; }}
blockquote {{ margin: 0 0 {s[4]}px; padding: {s[2]}px {s[4]}px;
  border-left: 2px solid {p.border_strong};
  color: {p.text_muted}; background: {p.surface}; border-radius: 0 {r["md"]}px {r["md"]}px 0; }}
blockquote p:last-child {{ margin: 0; }}
.callout {{ margin: 0 0 {s[5]}px; padding: {s[3]}px {s[4]}px; border-radius: {r["lg"]}px;
  border: 1px solid {p.border};
  background: {p.surface_2}; }}
.callout.info {{ border-left: 2px solid {p.info}; }}
.callout.warning {{ border-left: 2px solid {p.warning}; }}
.callout-head {{ display: flex; align-items: center; gap: {s[2]}px; margin-bottom: {s[1]}px;
  font-size: {t["caption"]}px; font-weight: 600; text-transform: uppercase;
  letter-spacing: {tokens.CAPTION_TRACKING}em; }}
.callout.info .callout-head {{ color: {p.info}; }}
.callout.warning .callout-head {{ color: {p.warning}; }}
.callout p:last-child {{ margin-bottom: 0; }}
figure {{ margin: 0 0 {s[5]}px; }}
figure img {{ display: block; max-width: 100%; height: auto; border: 1px solid {p.border};
  border-radius: {r["lg"]}px; }}
figure img {{ cursor: zoom-in; }}
.zoom {{ position: fixed; inset: 0; z-index: 10; display: flex; align-items: center;
justify-content: center;
  padding: {s[6]}px; background: {tint(p.bg, 0.92)}; cursor: zoom-out; }}
.zoom img {{ max-width: 100%; max-height: 100%; border: 1px solid {p.border};
  border-radius: {r["lg"]}px; }}
figcaption {{ margin-top: {s[2]}px; color: {p.text_muted}; font-size: {t["body"]}px; }}
footer {{ max-width: 820px; margin: 0 auto; color: {p.text_faint}; font-size: {t["caption"]}px; }}
@media (max-width: 900px) {{
  .layout {{ grid-template-columns: minmax(0, 1fr); }}
  nav.toc {{ position: static; height: auto; border-right: 0; border-bottom: 1px solid {p.border};
    }}
  main {{ padding: {s[6]}px {s[4]}px; }}
}}
@media print {{
  nav.toc {{ display: none; }}
  .layout {{ display: block; }}
  .chapter {{ break-before: page; }}
}}
"""


def build(out: Path) -> Path:
    md = MarkdownIt("commonmark", {"html": True, "typographer": False}).enable("table")
    chapters = sorted(DOCS.glob("[0-9][0-9]-*.md"))
    if not chapters:
        raise SystemExit(f"No chapters in {DOCS}")
    parts, toc = [], []
    for n, path in enumerate(chapters):
        body, entries = render_chapter(n, path, md)
        parts.append(body)
        toc.append(entries)
    nav = []
    for entries in toc:
        for level, title, hid in entries:
            nav.append(f'<li class="h{level}"><a href="#{hid}">{html.escape(title)}</a></li>')
    logo = LOGO.read_text()
    logo = re.sub(r"<\?xml.*?\?>", "", logo).strip()
    page_text = "".join(p.read_text() for p in chapters)
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{APP} user manual</title>
<meta name="theme-color" content="{tokens.DARK.bg}">
<style>
{font_faces(page_text)}
{css()}
</style>
</head>
<body>
<div class="layout">
<nav class="toc" aria-label="Contents">
  <div class="brand">{logo}<div><b>{APP}</b><small>User manual · {__version__}</small></div></div>
  <ol>
{chr(10).join(nav)}
  </ol>
</nav>
<main>
{chr(10).join(parts)}
<footer>{APP} {__version__} · Set in Inter and JetBrains Mono (SIL Open Font License) · Icons from
Lucide (ISC).
</footer>
</main>
</div>
{ZOOM_JS}
</body>
</html>
"""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc)
    return out


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    target = PACKAGED if arg == "--package" else Path(arg) if arg else DEFAULT_OUT
    path = build(target)
    print(f"wrote {path} ({path.stat().st_size // 1024} KB)")
