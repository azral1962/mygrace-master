# Evidence register — v0.1

| Claim | Evidence source | Status / limitation |
|---|---|---|
| Temporal representation and revision | Stage 03–05 archives | Unit tests; not comparative temporal benchmark |
| Narrative role planning | Stage 04–06 archives | Supplied role annotations; no measured coherence |
| Event-level pilot | Stage 06 pilot.csv | 960 method-case runs, perfect oracle |
| Risk-aware review | Stage 07 summary.csv, paired_stats.csv, runs.csv | 48,000 numerical runs; matched generator, failure under signal shift |
| Bayesian review | Stage 07C summary.csv, paired.csv, runs.csv | 36,000 numerical runs; exploration cost, strong weight-only baseline |
| Narrative runner | Stage 07D smoke.jsonl, corpus.json, test_results.txt | 60 cases; source-copy fixture; 0 real LLM runs |
| Human-centered outcomes | Stage 07E protocol.md | Proposed, no approval or data |
| Literature novelty | Five-layer review and preliminary references | Full screening and quality appraisal incomplete |

## Gates before submission
1. Complete focused SLR and compare CARE-ET, memoir chatbots, narrative planning and human validation in full text; verify bibliography metadata.
2. Freeze independent held-out corpus and complete factorial design; run actual LLMs and record model digest, failure logs and costs.
3. Run blinded semantic evaluation, including unsupported claims with valid source IDs and false resolution; report effect sizes and confidence intervals.
4. Connect semantic review to HVEST and test dependency-aware revision and access revocation end-to-end.
5. Obtain ethics approval, pilot instruments and run author evaluation; distinguish human consent from factual truth.
6. Revise abstract and conclusions, confirm author list, affiliation, funding, conflicts, code/data availability and journal formatting.

Decision: retain Paper 01 as narrative generation research; move deeper joint reliability estimation to Paper 02. Do not claim 84,960 independent participants or aggregate runs as a single trial. Stage 07B and 07C use separate seeds and simulations.
