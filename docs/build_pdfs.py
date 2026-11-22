"""Build the submission PDFs from the Markdown sources.
   <venv with `markdown`>/bin/python build_pdfs.py   (needs the `weasyprint` CLI on PATH)"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
OUT = HERE / "pdf"
OUT.mkdir(exist_ok=True)

SVG = """<svg viewBox="0 0 720 330" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="sans-serif" font-size="11">
<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#0f1b3d"/></marker></defs>
<g stroke="#0f1b3d" fill="#f6f7fb" stroke-width="1.2">
<rect x="10" y="20" width="120" height="50" rx="8" fill="#edf1ff"/><rect x="170" y="20" width="130" height="50" rx="8"/>
<rect x="340" y="20" width="150" height="50" rx="8"/><rect x="530" y="20" width="170" height="50" rx="8"/>
<rect x="340" y="110" width="150" height="46" rx="8"/><polygon points="415,185 475,215 415,245 355,215" fill="#fff7e6"/>
<rect x="530" y="190" width="170" height="50" rx="8" fill="#ebfbee"/><rect x="170" y="190" width="150" height="50" rx="8"/>
<rect x="170" y="275" width="150" height="46" rx="8"/><rect x="530" y="275" width="170" height="46" rx="8" fill="#f1ecff"/>
<rect x="10" y="190" width="120" height="50" rx="8"/><rect x="10" y="110" width="120" height="46" rx="8"/>
</g>
<g fill="#0f1b3d" text-anchor="middle">
<text x="70" y="42">Next.js UI</text><text x="70" y="58" font-size="9">chat · KB · admin</text>
<text x="235" y="42">FastAPI API</text><text x="235" y="58" font-size="9">REST + validation</text>
<text x="415" y="40">Classifier</text><text x="415" y="56" font-size="9">topic · injection · scope</text>
<text x="615" y="40">Retriever</text><text x="615" y="56" font-size="9">rewrite · embed · threshold</text>
<text x="415" y="130">ChromaDB</text><text x="415" y="146" font-size="9">chunk vectors + metadata</text>
<text x="415" y="212">Relevant</text><text x="415" y="226">chunks?</text>
<text x="615" y="212">LLM (prompt v0/v1/v2)</text><text x="615" y="228" font-size="9">answer from context only</text>
<text x="245" y="212">Fixed refusal</text><text x="245" y="228" font-size="9">+ department pointer</text>
<text x="245" y="295">Validator (code)</text><text x="245" y="311" font-size="9">citations · numbers</text>
<text x="615" y="295">SQLite</text><text x="615" y="311" font-size="9">chats · docs · feedback</text>
<text x="70" y="212">Ingestion</text><text x="70" y="228" font-size="9">web·PDF·DOCX·TXT</text>
<text x="70" y="130">Embeddings</text><text x="70" y="146" font-size="9">OpenAI</text>
</g>
<g stroke="#0f1b3d" stroke-width="1.2" fill="none" marker-end="url(#a)">
<path d="M130,45 L170,45"/><path d="M300,45 L340,45"/><path d="M490,45 L530,45"/><path d="M615,70 L490,125"/>
<path d="M415,156 L415,185"/><path d="M355,215 L320,215"/><path d="M475,215 L530,215"/><path d="M615,240 L320,295"/>
<path d="M170,298 L150,298 L150,60 L170,60" stroke-dasharray="4 3"/><path d="M70,190 L70,156"/><path d="M130,133 L340,133"/>
</g>
<g font-size="9" fill="#0f1b3d"><text x="333" y="209" text-anchor="end">no</text><text x="500" y="209">yes</text></g>
</svg>"""

CSS = """@page { size: A4; margin: 18mm 16mm; @bottom-center { content: counter(page); font-size: 9pt; color:#5b6585 } }
body { font-family: 'DejaVu Sans', sans-serif; font-size: 9.6pt; line-height: 1.45; color: #0f1b3d; }
h1 { font-size: 19pt; margin: 0 0 4pt; } h2 { font-size: 13pt; margin-top: 16pt; border-bottom: 1px solid #e6e9f2; padding-bottom: 2pt; }
h3 { font-size: 11pt; } code { background:#f6f7fb; padding: 0 2pt; font-size: 8.8pt; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 8pt; table-layout: auto; }
th, td { border: 1px solid #d5daea; padding: 3pt 4pt; text-align: left; vertical-align: top; overflow-wrap: anywhere; }
th { background: #f6f7fb; } blockquote { margin: 6pt 0; padding: 5pt 9pt; background: #fff7e6; border-left: 3px solid #b45309; }
tr { page-break-inside: avoid; }
.ct td:nth-child(1), .ct th:nth-child(1) { white-space: nowrap; overflow-wrap: normal; }
.ct td:nth-child(2) { min-width: 90px; }
.tt td:nth-child(1), .tt td:nth-child(2), .tt td:nth-child(3), .tt td:nth-child(7), .tt th { white-space: nowrap; overflow-wrap: normal; }
.tt td:nth-child(4), .tt td:nth-child(5), .tt td:nth-child(6) { width: 26%; }"""


def render(name: str, out: str, src: Path = HERE, dest: Path = OUT) -> None:
    text = (src / f"{name}.md").read_text(encoding="utf-8")
    if "<!--TEST_TABLE-->" in text:
        t = (HERE / "TEST_TABLE.md").read_text(encoding="utf-8").split("\n", 1)[1]
        text = text.replace("<!--TEST_TABLE-->", '<div class="tt" markdown="1">\n\n' + t + "\n\n</div>")
    html = markdown.markdown(text, extensions=["tables", "sane_lists", "md_in_html"]).replace("<!--ARCH_DIAGRAM-->", SVG)
    page = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{html}</body></html>"
    h = dest / f"{out}.html"
    h.write_text(page, encoding="utf-8")
    subprocess.run([shutil.which("weasyprint") or str(Path.home() / ".local/bin/weasyprint"), str(h), str(dest / f"{out}.pdf")], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    h.unlink()
    print("wrote", dest / f"{out}.pdf")


if "--private" in sys.argv:  # Milestone 2 with the real contribution table (enrollment numbers): never committed
    priv = HERE / "private"
    (priv / "pdf").mkdir(exist_ok=True)
    render("MILESTONE2", "CampusCrackers_Milestone2", priv, priv / "pdf")
else:
    render("TECHNICAL_REPORT", "CampusCrackers_TechnicalReport")
    render("MILESTONE2", "CampusCrackers_Milestone2")
