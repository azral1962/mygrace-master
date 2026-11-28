# MyGRACE Paper 01 — Stage 06 Mini Lab

Reference prototype, extending Stage 05. Python 3.10+.

```bash
pip install -r requirements.txt
python -m unittest -v
python benchmark.py --n 20 --budget 2 --seed 1729 --out pilot.csv
streamlit run app.py
```

## Design
Eight synthetic scenarios, paired methods on the same case, seven role-tagged candidate events (some missing), five-claim limit, family audience. The synthetic oracle is passed only to the evaluation loop and feedback callback, not to selection methods. This is logical separation, not process-level isolation. All methods receive identical privacy filtering. Six methods: flat, chronological, HJNG, random review, fixed-priority review, full review. Partial-review methods retain unresolved claims in research drafts; publication is independently checked through the Stage 05 gate. Full review uses a perfect synthetic reject/accept oracle, not real humans. Precision and recall use event IDs as atomic evaluation units; the corruption appends an unsupported sentence, so this is not sentence-level fidelity. Empty denominators are missing. No replacements for rejected claims. No human or LLM performance conclusions.

## Limitations
The scenarios are simplified: conflict means injected unsupported assertions, not explicit contradictory reports; delayed records share a later recording date; revision tests latest selection rather than end-to-end repair. Role annotations are supplied, not inferred. The baseline and HJNG can select identical event sets. Privacy tests check event-level filtering, not semantic leakage. The optional Ollama adapter is untested against a running server and its output is an unverified draft, not connected to the publication gate. Streamlit was syntax-checked only. Pilot results are exploratory; no hypothesis tests, confidence intervals, coherence ratings, energy measurements or human study. Do not use the prototype for sensitive personal data.

## Next experiment
Use a richer held-out dataset with independently annotated atomic claims, explicit conflicting sources, shuffled order, varying narrative length and role relevance. Compare LLM baselines using the same model, token limits and source access. Calibrate risk scoring on a separate development set; evaluate nonideal feedback and equal-cost policies; report paired uncertainty intervals and human-study outcomes separately.
