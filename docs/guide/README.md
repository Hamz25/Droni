# Maintaining the guide

Droni_Guide.html is a standalone teaching document. It has no external assets, analytics or CDN runtime. Open it locally. Reading and rendered UML work without JavaScript; interactive labs, search and browser-local progress use inline JavaScript.

Edit the Markdown chapters under docs/guide and docs/engineering, then rebuild from the repository root:

```bash
python -m pip install -r docs/guide/requirements.txt
python scripts/build_guide.py
```

Diagrams are pre-rendered SVGs under diagrams/, with editable Mermaid .mmd sources. If ARCHITECTURE.md's Mermaid blocks change, render each changed block to its corresponding SVG using Mermaid, replace both .svg and .mmd, then rebuild. The builder checks source equality to prevent accidentally presenting stale diagrams. Diagrams were rendered with Mermaid 10.9.3 for this delivery. No rendering dependency is needed to read the finished HTML.

M5 adds three chapters (FIELD_MISSIONS.md, SAVES_UI.md, ALGORITHMS.md) and M5_STATUS.md, which is appended to the status chapter. The PDF version of the algorithms chapter is rebuilt with `python scripts/build_algorithms_pdf.py` (needs Chrome/Chromium and Python Playwright, or prints instructions). The builder intentionally includes the current test report. Update that report with measured evidence, not anticipated results. Screenshots are internal QA and are not project test evidence. The interactive calculator and checkpoint table use illustrative inputs and explicitly do not represent a trained policy.
