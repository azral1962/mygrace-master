# Study A — Independent Synthetic Benchmark Evaluation Package (v0.10.0 Prep)

Frozen annotation rubric, 2³ factorial runner, and blinded scoring software for
the comparative LLM experiment on `datasets/synthetic/lseb_v02/`.

## Status
- **Frozen rubric & software:** `annotation_rubric_v1.md`, `run_factorial_pilot.py`, `score_annotations.py`, and `test_study_a.py`.
- **Dev-split engineering pilots completed (`http://100.110.236.59:11434`, 3 distinct `dev` persons × 8 cells = 24 runs each):**
  - `verification/v0.10.0-dev-pilot-llama32/` (`llama3.2:latest`, digest `a80c4f17acd5...`, `num_predict=1800`): 22/24 completed (`91.67%`); 2 runs truncated (`done_reason=length`, retained explicitly); 338 sentences (0 `invalid_reference`, 0 privacy canaries, 231 `exact_source`, 103 `semantic_review_required`, 4 `modality_mismatch`).
  - `verification/v0.10.0-dev-pilot-llama32-np3000/` (`llama3.2:latest`, digest `a80c4f17acd5...`, `num_predict=3000`): **24/24 completed (`100.0%`, 0 failures)**; 411 sentences (0 `invalid_reference`, 0 privacy canaries, 269 `exact_source`, 130 `semantic_review_required`, 12 `modality_mismatch` quarantined; mean latency `10.85s`, mean input `4,969` tokens, mean output `1,071` tokens).
  - `verification/v0.10.0-dev-pilot-dolphin-mistral-np3000/` (`dolphin-mistral:latest` 7B, digest `5dc8c5a2be65...`, `num_predict=3000`): **24/24 completed (`100.0%`, 0 failures)**; 339 sentences (0 `invalid_reference`, 0 privacy canaries, 294 `exact_source`, 25 `semantic_review_required`, 20 `modality_mismatch` quarantined; mean latency `21.09s`, mean input `5,642` tokens, mean output `1,315` tokens; notable diagnostic failure on `P2-0002-J0` under `T=1`: 10/11 modality mismatches in `F100`/`F101` and 1-sentence collapse in `F110`/`F111`).
  - Blinded rater packages (`blinded_tasks.jsonl`, `rater_story_template.csv`, `rater_claim_template.csv`) generated with sequestered `method_key.csv` for each pilot.
- **Not yet executed:** Blinded two-rater human semantic/coherence annotation and confirmatory held-out `test`-split execution remain open. No comparative LLM quality claim is made from structural pilot counts.

## Verify & Run
```sh
python -m unittest discover -v
python run_factorial_pilot.py --base http://100.110.236.59:11434 --model llama3.2:latest --split dev --limit 3 --out ../../../local_runs/study-a-dev-pilot
```
