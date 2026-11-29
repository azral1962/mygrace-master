# Development backlog after v0.9.1

v0.9.0 completed all P1 durable storage and operational lifecycle items.
v0.9.1 completed automated accessibility hardening/pre-assessment, model-challenge
regression coverage, the template-disjoint synthetic benchmark (`lseb_v02`), and
the frozen Study A annotation rubric & blinded scorer. See
`docs/v0.9.0-storage-lifecycle.md` and `docs/v0.9.1-p2-and-v010-prep.md`.

## Completed in v0.9.0 & v0.9.1

| Milestone | Work item | Recorded evidence |
|---|---|---|
| v0.9.0 (P1) | Durable vault, key lifecycle/recovery/rotation, atomic controller-vault writes, schema v2 migrations, backup/retention/withdrawal, recoverable UI errors | `test_lifecycle.py` (20 tests), `verification/v0.9.0-*` |
| v0.9.1 (P2) | Automated WCAG/ergonomics hardening & pre-assessment | `app.shell`, `test_accessibility.py`, `scripts/accessibility_audit.py`, `verification/v0.9.1-a11y-audit/` |
| v0.9.1 (P2) | Model instruction hardening & regression challenge suite | `engine.py`, `model_challenges.py`, `test_challenges.py` (25 challenge checks) |
| v0.9.1 (P3) | Prepare v0.10.0 independent benchmark & frozen annotation rubric | `datasets/synthetic/lseb_v02/` (disjoint persons/domains/templates, `PROVENANCE_AND_RIGHTS.md`), `research/paper01/study_a/` (`annotation_rubric_v1.md`, `score_annotations.py`) |

## Remaining open gates (v0.10.0 execution & pre-study readiness)

| Priority | Work item | Completion evidence |
|---|---|---|
| P2 | Execute OS/Python CI matrix remotely | Passing remote GitHub Actions runs (Windows/Linux, Python 3.13/3.14) after separately authorized private repo upload |
| P2 | Conduct live intended-user accessibility & screen-reader evaluation | Facilitated keyboard/screen-reader/readability sessions with adults aged 60+ (beyond automated checks) |
| P3 | Execute v0.10.0 Study A comparative LLM benchmark | Freeze model digests & prompts, run 2³ factorial on held-out `lseb_v02`, collect blinded two-rater + adjudicated semantic & coherence annotations, run `score_annotations.py` |
| Gate | Ethics approval, protocol freeze, feasibility pilot (8–12) & main Study B (40 pairs) | Institutional approval, preregistration, and separate human study execution |

Public sharing, multi-user hosting, and Paper 02/03 expansion remain outside this phase.
