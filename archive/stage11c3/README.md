# MyGRACE Stage 11C.3 — Contextual Narrative Role Graph

Research prototype; all roles provisional. Reuses Stage 11C.2 engine and development corpus. No actual LLM or independent human ratings.

## Run
Python 3; install requirements.txt. Run `python -m unittest -v` then `python evaluate.py development.jsonl`.

R3 creates a journey-scoped NetworkX MultiDiGraph from already authorized records and edges. It retains R2 candidates, adds explicit quest/reflection candidates based on source kind, and attaches plan context to existing decision candidates. It does not infer cancellation or realization from generic plan links. It does not automatically publish or modify source records. The `plan` function exports provisional role lists; the existing factorial engine is unchanged.

Results: 24 graphs, 69 evidence nodes, 40 role nodes, 106 edges. R0 20, R2 38, R3 40 classified; zero multi-role assertions on development data. Multi-role and journey-scoped node identities verified with crafted unit tests. 16 tests passed (8 previous role tests and 8 new graph tests). No full Research Core regression performed.

## Files
- contextual.py: graph and candidate plan
- evaluate.py: development evaluation
- graphs.jsonl: graph exports (authorized text, synthetic only)
- predictions.csv: R0/R2/R3 predictions
- annotation.csv: blank independent annotation form; provide authorized journey context separately using development.jsonl after filtering with engine.prepare
- summary.json, test_results.txt: observed results
- protocol.md: proposed independent evaluation

## Limits
Development corpus used for design; no held-out result. Coverage not accuracy. Context links explain a pre-existing decision candidate, not a new contextual semantic inference. Explicit quest/reflection rules add labels based on assertion type. Graph input must already be authorized; it is not a security boundary. The copied engine retains generic historical-intention handling of plan links. No cross-journey retrieval, real multi-journey corpus, human confirmation, semantic model, or factorial integration. Do not use with private production data.
