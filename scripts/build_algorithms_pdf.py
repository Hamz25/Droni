#!/usr/bin/env python3
# scripts/build_algorithms_pdf.py
"""Render docs/guide/ALGORITHMS.md to Droni_Algorithms.pdf (A4).

    python -m pip install markdown playwright
    python scripts/build_algorithms_pdf.py [--chrome /usr/bin/google-chrome]

Uses an installed Chrome/Chromium through Playwright (or `playwright install chromium`).
"""
import argparse
import html
from pathlib import Path
import re
import markdown

ROOT = Path(__file__).resolve().parents[1]

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font: 10.5pt/1.5 "Segoe UI", "Helvetica Neue", Arial, sans-serif; color: #172e42; }
h1 { font-size: 22pt; margin: 0 0 4pt; letter-spacing: .3px; }
h2 { font-size: 14pt; margin: 18pt 0 6pt; padding-bottom: 3pt; border-bottom: 2px solid #dbe4ec; break-after: avoid; }
h3 { font-size: 11.5pt; margin: 12pt 0 4pt; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9.3pt; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th { background: #10283c; color: #fff; text-align: left; padding: 4pt 6pt; font-weight: 600; }
td { border-bottom: 1px solid #dbe4ec; padding: 3.5pt 6pt; vertical-align: top; }
tr:nth-child(even) td { background: #f5f8fb; }
code { font-family: Menlo, Consolas, monospace; font-size: 9pt; background: #eef2f6; padding: 0 3px; border-radius: 3px; }
em { color: #526a7c; }
a { color: #276bba; text-decoration: none; word-break: break-all; }
.cover { background: #10283c; color: #eaf1f8; padding: 22pt 24pt; border-radius: 8pt; margin-bottom: 14pt; }
.cover .eyebrow { color: #edb44f; font-size: 9pt; letter-spacing: 2px; font-weight: 700; }
.cover h1 { color: #fff; }
.cover p { margin: 4pt 0 0; color: #c3d6e4; }
ol li { margin-bottom: 2pt; font-size: 9.5pt; }
"""


def build(source, target, chrome=None):
    text = Path(source).read_text()
    text = re.sub(r"^# (.+)\n", "", text, count=1)
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    cover = ('<div class="cover"><div class="eyebrow">DRONI · AGRICULTURAL AUTONOMOUS DRONE · M5</div>'
             '<h1>Algorithms used in Droni — and why</h1>'
             '<p>Choices, alternatives, published and measured comparisons · 15 December 2026</p></div>')
    page = f"<!doctype html><html><head><meta charset='utf-8'><title>Droni algorithms</title><style>{CSS}</style></head><body>{cover}{body}</body></html>"
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        tab = browser.new_page()
        tab.set_content(page, wait_until="load")
        tab.pdf(path=str(target), format="A4", print_background=True, display_header_footer=True,
                header_template="<span></span>",
                footer_template='<div style="font-size:8pt;color:#7a8d9c;width:100%;text-align:center">'
                                'Droni · Algorithms and why · page <span class="pageNumber"></span> of '
                                '<span class="totalPages"></span></div>',
                margin=dict(top="16mm", bottom="18mm", left="16mm", right="16mm"))
        browser.close()
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=str(ROOT / "docs/guide/ALGORITHMS.md"))
    ap.add_argument("--out", default=str(ROOT / "Droni_Algorithms.pdf"))
    ap.add_argument("--chrome", help="path to Chrome/Chromium if Playwright's browser is not installed")
    args = ap.parse_args()
    print(build(args.source, args.out, args.chrome))


if __name__ == "__main__":
    main()
