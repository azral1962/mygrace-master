# LSEB v0.2 — Template-Disjoint Synthetic Benchmark (v0.10.0 Prep)

Synthetic Indonesian autobiographical benchmark with strictly disjoint persons,
life domains, and phrasing template families across `train`, `dev`, and held-out
`test` splits. Python standard library only.

## Reproduce & Verify
```sh
python generate.py --seed 2026 --n 120 --out data
python -m unittest discover -v
```

## Files
- `generate.py`: deterministic generator (`--seed 2026`, `--n 120` → 360 journeys: 180 train / 90 dev / 90 test).
- `PROVENANCE_AND_RIGHTS.md`: rights, synthetic origin, split disjointness, and explicit limits.
- `test_lseb_v02.py`: automated verification of person/domain/template disjointness, privacy/future/revision leakage prevention, and deterministic checksums.
- `data/`: generated `persons.jsonl`, `observations.jsonl`, `reference.jsonl`, `authorized.jsonl`, and `summary.json` (with SHA-256 digests). Never feed `observations.jsonl` or `reference.jsonl` to any generator.
