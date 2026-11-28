# MyGRACE Paper 01 v0.2 — research draft

Not submitted; author list and affiliation unresolved. No actual LLM inference or human participant results.

- manuscript/main.pdf, main.tex, references.bib: revised IEEE journal-format draft. Bibliography is embedded in main.tex; bib file retained for future editing.
- research-core/: latest Stage 10E runtime, fixture outputs, examiner, annotations and tests.
- lseb/: generator and synthetic corpus including evaluator-only reference files. Do not give reference labels to the generator.
- artifacts/: original stage archives, retained for provenance, not independent replicates.
- review/: reviewer response matrix, prior review, five-layer mapping, evidence register, regression output.

## Reproduce engineering checks
```
cd research-core
python -m pip install -r requirements.txt
python -m unittest -v
python challenge.py
python examiner.py fixture_dev.jsonl --out audit_reproduced
```
For the live factorial experiment follow research-core/factorial.py --help and the Stage 10D archive instructions. Use dev for configuration and reserve test for confirmation. Existing fixtures must never be treated as LLM results. Separate method key from annotators. No private participant data should be used until ethics and governance are approved.

Build manuscript from manuscript/ with pdflatex main.tex twice. No BibTeX required. References retained from v0.1; full bibliographic re-verification is pending.
