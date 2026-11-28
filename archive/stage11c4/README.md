# MyGRACE Stage 11C.4 — Three-Graph Narrative Engine

Research prototype extending Stage 11C.3. GE, GN and GS are explicit NetworkX multigraphs. The planner selects up to 16 unique source texts, prioritizing role diversity. The existing exact-source renderer and approval gate are reused. Contextual fingerprints include role evidence and its recorded versions. Review states are preserved only for unchanged fingerprints; final approval is reset.

## Reproduce
Python 3 with `pip install -r requirements.txt` (NetworkX 3.6.1 tested).

```
python -m unittest -v
python benchmark.py
```

24 development journeys, each subjected to one synthetic source clarification and one permission revocation in separate fresh stores. The first authorized intention is preferred for mutation, otherwise the first selected event. V0 counts all surviving claims for full revalidation, V1 counts added or directly changed claims, V2 additionally counts changed contextual fingerprints. Removed claims are reported separately. All prior acceptances are synthetic. See summary.json, revision_runs.csv, example_graphs.json and test_results.txt. 24 tests passed (16 inherited role tests and 8 new tests).

## Limitations
Not a confirmatory benchmark, independent semantic oracle or human workload study. No LLM was run. All methods share the same rebuilt snapshot; no incremental computation or latency benefit has been measured. Contextual dependencies are conservative and limited to explicit role evidence, not arbitrary causal or discourse relations. Ordering changes, cross-journey dependencies and multi-source generated claims are not evaluated. Existing prepare() treats generic plan links as historical intentions; that inherited heuristic needs separate correction. Source IDs, graph nodes and approval state are not an authenticated production security mechanism. The inherited publication gate checks source dependencies, not contextual fingerprints, so callers must use the revision workflow before approving the new draft; old contextual-only approvals are not comprehensively blocked. No independent full Research Core regression suite was rerun. No private real-person data is included.
