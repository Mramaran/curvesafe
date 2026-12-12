"""Build submission/curvesafe-idea.pdf from submission/idea.md.

    uv run --no-project --with markdown python submission/build_idea_pdf.py

Needs Google Chrome on PATH (headless print). The title block and fact panel come from
the header of idea.md (title, one-line summary, "- Key: value" list); the rest of the
Markdown becomes the body.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
SRC = HERE / "idea.md"
OUT = HERE / "curvesafe-idea.pdf"

EVENT = "IIT Madras Road Safety Innovation Challenge &amp; Hackathon 2027"
STATS = [  # from the demo run, same figures as section 7 of idea.md
    ("2,176", "curves found in the demo district"),
    ("72", "well-mapped curves need chevrons"),
    ("51", "well-mapped curves need delineators"),
    ("&lt; 10 s", "to rank a whole district"),
]
LINK_TEXT = {  # how links read on paper; the href stays the full URL
    "curvesafe.vercel.app": "curvesafe.vercel.app",
    "github.com": "github.com/Mramaran/curvesafe",
    "drive.google.com": "Google Drive",
}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&family=IBM+Plex+Sans:wght@400;500;600&display=block');
@page {
  size: A4; margin: 17mm 18mm 19mm 18mm;
  @bottom-left { content: "CurveSafe  ·  Idea submission  ·  Team Ember Syndicate"; font: 7.5pt 'IBM Plex Sans', sans-serif; color: #6b7076; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 7.5pt 'IBM Plex Sans', sans-serif; color: #6b7076; }
}
:root { --ink: #1b1f23; --soft: #4a5057; --faint: #8a9097; --rule: #d9dcdf; --accent: #b07d00; --tint: #f6f4ee; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; color: var(--ink); font: 9.8pt/1.47 'Source Serif 4', Georgia, serif; font-optical-sizing: auto;
       hyphens: auto; orphans: 3; widows: 3; }
a { color: inherit; text-decoration: none; border-bottom: 0.5pt solid var(--accent); }

.masthead { border-top: 3pt solid var(--ink); padding-top: 9pt; }
.event { font: 500 7.8pt/1.3 'IBM Plex Sans', sans-serif; letter-spacing: 0.08em; text-transform: uppercase; color: var(--soft);
         display: flex; justify-content: space-between; }
.event span:last-child { color: var(--accent); }
h1 { font: 600 28pt/1.05 'IBM Plex Sans', sans-serif; letter-spacing: -0.015em; margin: 13pt 0 5pt; }
.lede { font-size: 12pt; line-height: 1.4; color: var(--soft); max-width: 150mm; margin: 0 0 11pt; }

.facts { display: grid; grid-template-columns: 31mm 1fr; border-top: 0.75pt solid var(--ink); border-bottom: 0.75pt solid var(--rule);
         font: 8.8pt/1.45 'IBM Plex Sans', sans-serif; margin-bottom: 12pt; }
.facts dt, .facts dd { margin: 0; padding: 4.5pt 0; border-bottom: 0.5pt solid var(--rule); }
.facts dt { color: var(--faint); font-weight: 500; text-transform: uppercase; letter-spacing: 0.06em; font-size: 7.4pt; padding-top: 6pt; }
.facts dd { color: var(--ink); }
.facts dt:nth-last-of-type(1), .facts dd:nth-last-of-type(1) { border-bottom: 0; }

.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0; background: var(--tint); margin: 0 0 12pt; }
.stat { padding: 9pt 10pt 10pt; border-left: 0.5pt solid var(--rule); }
.stat:first-child { border-left: 0; }
.stat b { display: block; font: 600 17pt/1.1 'IBM Plex Sans', sans-serif; color: var(--ink); }
.stat span { display: block; margin-top: 3pt; font: 7.6pt/1.35 'IBM Plex Sans', sans-serif; color: var(--soft); }

h2 { font: 600 12.6pt/1.25 'IBM Plex Sans', sans-serif; margin: 13pt 0 5pt; padding-top: 5pt; border-top: 0.5pt solid var(--rule);
     break-after: avoid; display: flex; gap: 9pt; align-items: baseline; }
h2 .num { color: var(--accent); font-weight: 600; min-width: 12pt; }
h3 { font: 600 9.6pt/1.3 'IBM Plex Sans', sans-serif; letter-spacing: 0.02em; color: var(--soft); text-transform: uppercase;
     margin: 9pt 0 2pt; break-after: avoid; }
p { margin: 0 0 5.5pt; }
ol, ul { margin: 2pt 0 8pt; padding-left: 15pt; }
li { margin: 0 0 2.5pt; padding-left: 2pt; }
ol li::marker { font: 600 8.8pt 'IBM Plex Sans', sans-serif; color: var(--accent); }
ul li::marker { color: var(--accent); }

table { width: 100%; border-collapse: collapse; margin: 5pt 0 10pt; font: 8.8pt/1.4 'IBM Plex Sans', sans-serif; break-inside: avoid; }
thead th { text-align: left; font-weight: 500; color: var(--soft); font-size: 7.6pt; text-transform: uppercase; letter-spacing: 0.05em;
           border-bottom: 0.75pt solid var(--ink); padding: 0 8pt 4pt 0; vertical-align: bottom; }
tbody td { border-bottom: 0.5pt solid var(--rule); padding: 4.5pt 8pt 4.5pt 0; vertical-align: top; }
tbody td:not(:first-child) { font-variant-numeric: tabular-nums; }
.formula { font-family: 'IBM Plex Sans', sans-serif; font-size: 9.3pt; white-space: nowrap; }
"""


def split_header(md_text: str) -> tuple[str, str, list[tuple[str, str]], str]:
    head, body = md_text.split("\n## ", 1)
    body = "## " + body
    title = re.search(r"^# (.+)$", head, re.M).group(1).split(":")[0].strip()
    lines = [l.strip() for l in head.splitlines() if l.strip() and not l.startswith("#")]
    lede = next(l for l in lines if not l.startswith("- "))
    facts = [tuple(x.strip() for x in l[2:].split(": ", 1)) for l in lines if l.startswith("- ")]  # "1:40" has no space
    return title, lede, facts, body


def link(url: str) -> str:
    text = next((t for k, t in LINK_TEXT.items() if k in url), url.split("//", 1)[-1])
    return f'<a href="{escape(url)}">{escape(text)}</a>'


def fact_value(key: str, value: str) -> str:
    m = re.search(r"https?://\S+", value)
    if not m:
        return escape(value)
    return link(m.group(0))


def body_html(body_md: str) -> str:
    # bare URLs become links; keep a trailing full stop outside the link
    body_md = re.sub(r"(?<![(<])(https?://[^\s)]+?)([.,;]?)(?=\s|$)", lambda m: f"<{m.group(1)}>{m.group(2)}", body_md)
    # Markdown wants 4-space nesting
    body_md = re.sub(r"(?m)^( +)(?=\S)", lambda m: " " * (len(m.group(1)) * 2), body_md)
    html = markdown.markdown(body_md, extensions=["tables", "sane_lists"])
    html = re.sub(r"<h2>(\d+)\. (.*?)</h2>", r'<h2><span class="num">\1</span>\2</h2>', html)
    html = re.sub(r'<a href="(https?://[^"]+)">\1</a>', lambda m: link(m.group(1)), html)
    html = html.replace("V = √(127·R·(e+f))", '<span class="formula">V = √(127·R·(e+f))</span>')
    return html


def build() -> None:
    title, lede, facts, body = split_header(SRC.read_text(encoding="utf-8"))
    facts_html = "".join(f"<dt>{escape(k)}</dt><dd>{fact_value(k, v)}</dd>" for k, v in facts)
    stats_html = "".join(f'<div class="stat"><b>{n}</b><span>{t}</span></div>' for n, t in STATS)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{escape(title)}: idea submission</title><style>{CSS}</style></head><body>
<header class="masthead">
  <div class="event"><span>{EVENT}</span><span>Idea submission</span></div>
  <h1>{escape(title)}</h1>
  <p class="lede">{escape(lede)}</p>
  <dl class="facts">{facts_html}</dl>
  <div class="stats">{stats_html}</div>
</header>
<main>{body_html(body)}</main>
</body></html>"""
    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "idea.html"
        html_path.write_text(page, encoding="utf-8")
        subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--virtual-time-budget=8000", f"--print-to-pdf={OUT}", html_path.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    sys.exit(build())
