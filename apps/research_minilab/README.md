# MyGRACE Stage 11C.5 — Integrated Mini Lab / freeze candidate

Master repository v0.7.1 maintenance: the active benchmark runner now uses
nonblocking Windows/Unix file locks. Two new lock tests bring the suite to 78.
Original files remain in `archive/stage11c5/`. Counts and evidence below
describe the historical snapshot; current results are recorded in
`../../verification/phase1-regression.txt`.

Python 3.13, NetworkX 3.6.1. Synthetic data only. Run from this directory:

```
python -m pip install -r requirements.txt
python -m unittest discover -v
python benchmark.py
python dashboard.py
```
Open `minilab.html` in a browser. It is a standalone inspection dashboard generated from actual Python graph snapshots; it previews original factorial prompts and revision results. No live server or internet needed. Browser interaction was not tested here. It does not execute inference or mutate events.

`gate.approve_graph` and `gate.publish_graph` rebuild the current snapshot and bind approval to contextual fingerprints and the original draft digest. This is a conservative whole-plan check, including rejected claims; any changed selected dependency blocks old publication. Use only the new wrapper for three-graph drafts; legacy engine.publish remains callable and is not a secure API. Single-process trusted callers only; no authentication, atomic concurrency or production privacy guarantee. Exact-source realization only.

Original factorial engine intentionally remains unchanged (R0 role conditioning, not R3). The three-graph deterministic workflow is separate from the live LLM runner; do not label its results as an end-to-end R3 LLM experiment. Freeze candidate, not final confirmatory lock. Development corpus is not held out.

For live pilot: `python factorial.py --backend ollama --model gemma3:4b --split dev --limit 1 --out pilot.jsonl`. Then inspect with `python report_runs.py pilot.jsonl` and `python examiner.py pilot.jsonl --out audit_pilot`. No real model or human evaluation completed. Check context capacity first. Do not overwrite results.

The 76 tests include 47 core, 24 graph/role, 4 new gate and 1 HTTP mock test. Revision benchmark is deterministic and measures claim counts, not human workload. `freeze_dev.jsonl` is fixture data, not LLM output. All included data are synthetic. `SHA256SUMS` identifies frozen source and datasets; verification does not imply security or scientific validity.
