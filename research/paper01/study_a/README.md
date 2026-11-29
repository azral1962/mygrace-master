# Study A — Independent Synthetic Benchmark Evaluation Package (v0.10.0 Prep)

Frozen annotation rubric and blinded scoring software for the planned 2³
factorial comparative LLM experiment on `datasets/synthetic/lseb_v02/`.

## Status
- **Ready for preregistration / dry-run:** `annotation_rubric_v1.md`, `score_annotations.py`, and `test_study_a.py`.
- **Not yet executed:** Actual LLM factorial runs on held-out `lseb_v02/data/authorized.jsonl` and blinded two-rater human semantic annotations remain open. No empirical LLM quality claims are made here.

## Verify
```sh
python -m unittest discover -v
```
