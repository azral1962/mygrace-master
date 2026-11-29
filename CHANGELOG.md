# Changelog

## v0.9.1 — P2 hardening & v0.10.0 independent benchmark prep (2026-11-29)
- Unify all `secure_app.py` and `app.py` views under an accessible HTML5 shell (`lang="id"`, skip link, `20px/1.6` typography, `>=48px` controls, explicit labels on consent dropdowns, high-contrast focus/alert styling) and add automated Playwright WCAG/ergonomics pre-assessment (`scripts/accessibility_audit.py`) plus `test_accessibility.py`.
- Clarify modality-matching prompt instructions in `apps/experimental_app/engine.py` without weakening review, and retain v0.8.0 malformed/modality/semantic failures as a permanent regression challenge suite (`model_challenges.py`, `test_challenges.py`).
- Add template-disjoint synthetic benchmark `datasets/synthetic/lseb_v02/` (120 persons / 360 journeys across strictly disjoint `train`/`dev`/`test` persons, domains, and phrasing families) with explicit `PROVENANCE_AND_RIGHTS.md` and `test_lseb_v02.py`.
- Freeze Study A annotation rubric (`research/paper01/study_a/annotation_rubric_v1.md`) and add blinded Cohen's kappa / quadratic weighted kappa / person-clustered factorial scorer (`score_annotations.py`, `test_study_a.py`).
- Expand `scripts/verify.py` to test all 4 isolated suites (160 tests passed) and record v0.9.1 regression, smoke, accessibility, and headless Chrome evidence.

## v0.9.0 — durable local storage and operational lifecycle (2026-11-29)
- Add durable owner-bound vault sessions (`sessions` table + encrypted `session` checkpoints) that reopen across restarts without implicit consent and validate allocation/integrity.
- Add local envelope keystore (`keystore.py`) with owner binding, `scrypt`-wrapped passphrase and recovery-code slots, recovery-code rotation, crash-safe two-phase DEK rotation, and explicit key-loss/destruction behavior.
- Coordinate controller and vault writes via reentrant SQLite transactions (`BEGIN IMMEDIATE` / `SAVEPOINT`) with in-memory snapshot rollback on `StorageError`, preventing stale approved stories or half-saved revisions.
- Add vault schema versioning (`SCHEMA_VERSION = 2`), fail-closed checks for newer schemas, and atomic v1-to-v2 migration that preserves sources/consents while invalidating derived records.
- Add retention expiry (`purge_expired`), verified online backups (`lifecycle.py`), restore, backup expiry purge, and coordinated withdrawal across active and backup copies plus single-owner keystores.
- Decouple session finishing from optional `research_metrics` consent while keeping `/export` blocked without metrics permission.
- Make model timeout, unavailable, malformed-output, permission, and storage failures recoverable in the HTTP UI while preserving clear session state.
- Add 20 v0.9.0 lifecycle tests (`test_lifecycle.py`), expand `scripts/smoke.py` with durable init/restart/key-rotation checks, and record v0.9.0 regression (150 tests), smoke, and headless Chrome evidence.

## v0.8.0 — integrated local-model workflow (2026-11-29)
- Add the experimental app's versioned graph/generation adapter; generated claims now drive its story graph.
- Use contextual provisional roles and a source story plan for H2; retain H1 direct generation.
- Add append-only source correction, approval invalidation, and encrypted generation provenance.
- Add local model identity, seed, output-contract and source/prompt/code fingerprints; no automatic fixture fallback.
- Constrain response structure and authorized citation IDs with Ollama JSON schema; continue checking modality and requiring author review.
- Fix Chrome login by using same-origin referrer policy while rejecting null/cross-site Origin.
- Add browser tests and actual-model fictional pilot artifacts, including unsuccessful development attempts.
- Align draft protocol v0.3 with prioritized full review. No participant or comparative efficacy evidence.

## v0.7.1 — verified development baseline (2026-11-29)
- Initialize local Git history, preserving the original v0.7.0 import.
- Support Windows benchmark locking and retain nonblocking Unix locking.
- Add competing-process and exception-release lock checks.
- Run both isolated suites even when one fails; enable UTF-8 child processes.
- Pin baseline dependencies and declare Python 3.13.
- Add disposable smoke checks, checksum verification, and Windows/Linux CI matrix.
- Verify 78 Mini Lab and 44 experimental-app tests on Windows/Python 3.13.14.
- Document feature inventory and prioritized integration backlog.
- No real inference, participant collection, production deployment, or remote push.

## v0.7.0 — consolidation candidate
- Import historical snapshots and two active application entry points.
- Add isolated regression runner and CI configuration.
- Preserve manuscript v0.2 and separate synthetic datasets.
- No new scientific validation or GitHub release.
