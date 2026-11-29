# MyGRACE Paper 01 — Editable LaTeX Draft v0.3

Modular IEEEtran LaTeX working draft updated through repository releases `v0.8.0`–`v0.9.1` and Study A dev-split local-model pilots (`llama3.2:latest` and `dolphin-mistral:latest`). Archived `v0.2` remains untouched in `../v0.2/`.

## File Layout (Easy Editing)
- `main.tex` — master IEEEtran wrapper (title, author/affiliation placeholder, abstract, keywords, section includes, BibTeX bibliography).
- `references.bib` — BibTeX bibliography entries.
- `sections/01_introduction.tex` — Introduction & 4 candidate contributions.
- `sections/02_related_work.tex` — Related work & Five-Layer traceability table (`L1`–`L5`).
- `sections/03_architecture.tex` — Problem formulation, TLEG ($G_E$), HJNG ($G_N$), HVEST ($G_S$), pipeline diagram, and v0.8.0–v0.9.1 durable vault/key/lifecycle safeguards.
- `sections/04_methodology.tex` — Stages 06/07B/07C simulations, v0.9.1 engineering/a11y/challenge suites, LSEB v0.2 template-disjoint benchmark, Study A frozen rubric, and Study B protocol v0.3.
- `sections/05_results.tex` — Stages 07B/07C tables, v0.7.1–v0.9.1 engineering summary table, and comparative actual-model Study A dev-split pilot table (`llama3.2:latest` vs `dolphin-mistral:latest`).
- `sections/06_discussion_conclusion.tex` — Discussion, limitations/open gates, conclusion, and data/code availability.

## Compile Locally (TeX Live 2025 / Overleaf)
From this directory:
```sh
latexmk -pdf -interaction=nonstopmode main.tex
```
Or manually:
```sh
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```
To edit in Overleaf, upload `main.tex`, `references.bib`, and the `sections/` folder as a ZIP archive.
