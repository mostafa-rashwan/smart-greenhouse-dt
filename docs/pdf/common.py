# common.py: shared HTML helpers and the Chrome "print to PDF" step for the three study PDFs.
# Why: Chrome shapes Arabic correctly (right-to-left, joined letters), so we write HTML and print it.
from __future__ import annotations

import html
import re
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm;
  @bottom-center { content: counter(page); font: 9pt 'Segoe UI', sans-serif; color: #777; } }
@page :first { margin: 0; @bottom-center { content: none; } }
* { box-sizing: border-box; }
body { font-family: 'Segoe UI', Tahoma, Arial, sans-serif; font-size: 10.3pt; line-height: 1.5; color: #1b2733; margin: 0; }
.cover { height: 297mm; padding: 90mm 25mm 0 25mm; background: linear-gradient(160deg, #0f3d2e 0%, #1f7a4d 100%);
  color: white; page-break-after: always; }
.cover h1 { font-size: 34pt; margin: 0 0 8mm 0; line-height: 1.2; border: 0; color: white; }
.cover h2 { font-size: 15pt; font-weight: 400; margin: 0; color: #d6f2e2; border: 0; }
.cover .tag { margin-top: 18mm; font-size: 11pt; color: #b7e4cb; }
h1 { font-size: 19pt; color: #0f3d2e; border-bottom: 2px solid #1f7a4d; padding-bottom: 2mm; margin: 9mm 0 4mm 0;
  page-break-after: avoid; }
h1.new { page-break-before: always; margin-top: 0; }
h2 { font-size: 13.5pt; color: #1f7a4d; margin: 6mm 0 2mm 0; page-break-after: avoid; }
h3 { font-size: 11pt; color: #0f3d2e; margin: 4mm 0 1.5mm 0; page-break-after: avoid; }
p { margin: 1.5mm 0; }
.en { direction: ltr; text-align: left; }
.ar { direction: rtl; text-align: right; font-size: 11pt; line-height: 1.75; background: #f1f8f4;
  border-right: 3px solid #1f7a4d; padding: 2mm 4mm; margin: 1.5mm 0 4mm 0; border-radius: 2px; }
.ar code, .ar .t { direction: ltr; unicode-bidi: embed; }
.full-ar { direction: rtl; text-align: right; font-size: 11pt; line-height: 1.8; }
.full-ar h1, .full-ar h2, .full-ar h3 { direction: rtl; text-align: right; }
.full-ar h1 { border-bottom: 2px solid #1f7a4d; }
code { font-family: Consolas, 'Courier New', monospace; font-size: 9.2pt; background: #eef1f4; padding: 0 1.2mm; border-radius: 2px;
  direction: ltr; unicode-bidi: embed; }
pre { direction: ltr; text-align: left; font-family: Consolas, 'Courier New', monospace; font-size: 8.4pt; line-height: 1.38;
  background: #14202b; color: #e6edf3; padding: 3mm 4mm; border-radius: 3px; margin: 2mm 0 3mm 0; white-space: pre-wrap;
  word-break: break-word; page-break-inside: auto; }
pre .c { color: #8fb4a0; }
table { border-collapse: collapse; width: 100%; margin: 2mm 0 4mm 0; font-size: 9.2pt; page-break-inside: auto; }
th { background: #1f7a4d; color: white; padding: 1.4mm 2mm; text-align: inherit; }
td { border: 1px solid #cfd8dc; padding: 1.3mm 2mm; vertical-align: top; }
tr:nth-child(even) td { background: #f6f9f7; }
tr { page-break-inside: avoid; }
.rtl table, .full-ar table { direction: rtl; }
.full-ar td code, .full-ar th code { direction: ltr; }
.note { background: #fff7e0; border-left: 3px solid #e0a800; padding: 2mm 4mm; margin: 2mm 0 4mm 0; }
.full-ar .note { border-left: 0; border-right: 3px solid #e0a800; }
figure { margin: 3mm 0 4mm 0; text-align: center; page-break-inside: avoid; }
figure img { max-width: 100%; border: 1px solid #cfd8dc; }
figcaption { font-size: 8.8pt; color: #5b6b78; margin-top: 1mm; }
.tall img { max-height: 215mm; }
.pill { display: inline-block; background: #1f7a4d; color: white; border-radius: 3px; padding: 0 2mm; font-size: 8.6pt; }
ul, ol { margin: 1mm 0 2mm 0; padding-inline-start: 6mm; }
.full-ar ul, .full-ar ol { padding-inline-start: 7mm; }
"""


def esc(text: str) -> str:
    """HTML-escape a code snippet."""
    return html.escape(text.strip("\n"), quote=False)


def code(text: str) -> str:
    """Code block (always left-to-right, dark)."""
    return f"<pre>{esc(text)}</pre>"


def pair(en: str, ar: str) -> str:
    """English paragraph with its Arabic explanation directly underneath."""
    return f'<div class="en">{en}</div><div class="ar">{ar}</div>'


def fig(src: str, caption: str, cls: str = "") -> str:
    """Figure from docs/pdf/img."""
    return f'<figure class="{cls}"><img src="img/{src}"><figcaption>{caption}</figcaption></figure>'


def table(head: list[str], rows: list[list[str]]) -> str:
    """Simple table; cells may contain HTML."""
    h = "".join(f"<th>{c}</th>" for c in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><tr>{h}</tr>{body}</table>"


def cover(title: str, subtitle: str, tag: str, rtl: bool = False) -> str:
    """Cover page (no dates, no versions)."""
    d = ' style="direction:rtl;text-align:right"' if rtl else ""
    return f'<div class="cover"{d}><h1>{title}</h1><h2>{subtitle}</h2><div class="tag">{tag}</div></div>'


UNIT = re.compile(r"(?<![A-Za-z0-9_.])[+\-]?\d[\d.,]*(?:\s?(?:°C|ms|kΩ|Ω|mA|EGP|%|W|V|A|s|Hz|kHz|lux))?(?:\s?[/→←]\s?[+\-]?\d[\d.,]*(?:\s?(?:°C|ms|kΩ|Ω|mA|EGP|%|W|V|A|s|Hz|kHz|lux))?)*")


def fix_bidi(body: str) -> str:
    """Wrap numbers with units in LTR isolates so "0.785 °C" is not shown as "C° 0.785" inside Arabic text."""
    out, in_pre = [], False
    for seg in re.split(r"(<[^>]+>)", body):
        if seg.startswith("<"):
            if seg.startswith("<pre"):
                in_pre = True
            elif seg.startswith("</pre"):
                in_pre = False
            elif seg.startswith("<code"):
                in_pre = True
            elif seg.startswith("</code"):
                in_pre = False
            out.append(seg)
        elif in_pre:
            out.append(seg)
        else:
            out.append(UNIT.sub(lambda m: f'<bdi dir="ltr">{m.group(0)}</bdi>', seg))
    return "".join(out)


def build(name: str, body: str, rtl_body: bool = False) -> Path:
    """Write the HTML next to this file and print it to `<name>.pdf` with headless Chrome."""
    cls = ' class="full-ar"' if rtl_body else ""
    body = fix_bidi(body)
    doc = f'<!DOCTYPE html><html lang="ar"><head><meta charset="utf-8"><title>{name}</title><style>{CSS}</style></head><body{cls}>{body}</body></html>'
    page = HERE / f"{name}.html"
    page.write_text(doc, encoding="utf-8")
    pdf = HERE / f"{name}.pdf"
    prof = tempfile.mkdtemp(prefix="chrome-pdf-")
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", f"--user-data-dir={prof}",
           "--no-pdf-header-footer", f"--print-to-pdf={pdf}", page.as_uri()]
    subprocess.run(cmd, check=True, timeout=180, capture_output=True)
    return pdf
