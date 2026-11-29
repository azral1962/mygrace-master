# MyGRACE — Master Research Repository v0.9.1

Private-first research consolidation; synthetic data only. Builds on v0.9.0 durable local storage and v0.8.0 integrated local-model generation with P2 accessibility & model-challenge hardening plus v0.10.0 independent benchmark (`lseb_v02`) and frozen Study A rubric preparation. Engineering release only, not scientific validation. Local Git history is initialized; no GitHub upload has occurred. See `docs/v0.9.1-p2-and-v010-prep.md`, `docs/v0.9.0-storage-lifecycle.md`, `docs/v0.8.0-integration.md`, and `docs/development-backlog.md`.

## Entry points

| Area | Path | Source |
|---|---|---|
| Research Mini Lab and narrative core | `apps/research_minilab/` | 11C.5 |
| Consent-aware Experimental App and vault | `apps/experimental_app/` | v0.9.1 hardening & v0.9.0 durable storage |
| Human protocol | `research/paper01/human_study/` | 11D.1 |
| Study A rubric & blinded scorer | `research/paper01/study_a/` | v0.9.1 (v0.10.0 prep) |
| Manuscript | `research/paper01/manuscript/` | v0.1/v0.2 (archived), v0.3 (editable LaTeX) |
| LSEB v0.1 (legacy) & v0.2 (template-disjoint) | `datasets/synthetic/lseb_v01/`, `lseb_v02/` | 10B / v0.9.1 |
| Historical experiments | `archive/` | 29 source ZIPs (see INDEX.csv for actual inventory) |

The two active applications retain independent flat-module snapshots because their `engine.py`, `analyze.py` and other modules are not guaranteed interchangeable. Do not merge imports or run root-level unittest discovery. No shared core package refactor has been performed. See `docs/architecture.md` and `docs/evidence.md`.

## Quickstart (Python 3.13)

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-baseline.txt
python scripts/verify.py
python scripts/smoke.py
python scripts/check_checksums.py
```

On Windows PowerShell, use `py -3.13 -m venv .venv`, then
`.\.venv\Scripts\Activate.ps1`. Alternatively, with uv installed, use
`uv venv --python 3.13 .venv`. For direct application commands on
Python 3.13/Windows, set `$env:PYTHONUTF8 = '1'`; on Unix use
`export PYTHONUTF8=1`. Verification and smoke runners set this automatically
for child processes. They use temporary copies to preserve bundled results.
Smoke checks briefly require loopback port 8765 to be free.

Open `apps/research_minilab/minilab.html` locally. To run the consent-aware prototype:

```sh
cd apps/experimental_app
python secure_app.py --participant SYN-001 --period 1 --condition H2 --topic X
```

Visit http://127.0.0.1:8765 on the same machine, using fictional data only. Legacy `app.py` is not the governed entry point. See local README for optional Ollama. A fictional actual-model engineering pilot has been run; a comparative LLM benchmark and human study remain open. Use `--model` with the exact installed Ollama model name for actual inference; without it the app explicitly uses fixture mode, never as automatic fallback.

## GitHub

See `docs/github.md`. Review archive contents and rights before uploading. No real participant records, credentials, raw autobiographies, keys, or databases may be committed. No license is assigned pending rights-holder decision.
