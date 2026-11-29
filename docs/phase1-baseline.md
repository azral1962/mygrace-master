# Phase 1 baseline — v0.7.1

Completed locally on 29 November 2026. Engineering baseline for synthetic
development; not a study-ready or production release.

## Environment and reproduction

Verified on Windows with CPython 3.13.14 in `.venv/`, isolated from system
Python 3.14.3. `requirements-baseline.txt` pins NetworkX 3.6.1, SciPy 1.17.0,
cryptography 46.0.4, NumPy 2.5.5, cffi 2.1.1, and pycparser 3.12.

From a Python 3.13 virtual environment at the repository root:

```sh
python -m pip install -r requirements-baseline.txt
python scripts/verify.py
python scripts/smoke.py
python scripts/check_checksums.py
```

See the root README for Windows activation and UTF-8 settings. Test and smoke
runners use disposable copies. Port 8765 must be free for the smoke test.

## Results

| Check | Result |
|---|---|
| Mini Lab suite | 78 passed, including 2 new lock tests |
| Experimental app suite | 44 passed |
| Revision benchmark | Command succeeded in disposable copy |
| Dashboard | Generated successfully; title checked |
| Factorial fixture | 8 successful configurations for one case |
| Governed synthetic rehearsal | Command succeeded |
| Secure app entry point | Startup, HTTP access page and no-store header passed |

Evidence: `verification/phase1-regression.txt` and
`verification/phase1-smoke.txt`. The original Unix-only `fcntl` import blocked
three Windows test modules. Platform-specific OS locking now protects output;
competing-process exclusion and exception-release are tested. Both suites now
execute even if one fails, and the runner returns a failing exit code if needed.

## Authoritative components

| Component | Authoritative path | Capability / boundary |
|---|---|---|
| Graph research | `apps/research_minilab/` | Event/role/claim graphs, review gates, factorial prompts; not an integrated live R3 interface |
| Governed prototype | `apps/experimental_app/secure_app.py` | Synthetic consent, review, ephemeral encrypted storage, withdrawal, metrics export |
| Legacy app | `apps/experimental_app/app.py` | Inherited internals; do not launch as governed entry point |
| Human protocol | `research/paper01/human_study/protocol.md` | Draft, not approved or preregistered |
| Benchmark | `datasets/synthetic/lseb_v01/` | Development fixtures; template overlap limits generalization |
| Manuscript | `research/paper01/manuscript/v0.2/` | Preserved draft, not submission-ready |
| History | `archive/` | Preserved snapshots; no imports into active applications |

Keep active flat modules isolated until API contracts and equivalence checks
support migration. Do not use root unittest discovery.

## Git and integrity

The first local commit preserves the original import. A subsequent commit and
local `v0.7.1` tag identify this baseline. No remote is configured or pushed.
`.gitattributes` disables line-ending conversion to preserve exact bytes.
The active Mini Lab and master checksums are refreshed; archive manifests and
original logs remain unchanged. New evidence uses the `phase1-` prefix.

## Limits

No browser interaction/accessibility assessment, actual model inference,
independent semantic annotation, or participant study was performed. Local
Windows/Python 3.13 checks passed; configured Windows/Linux and Python 3.13/3.14
remote CI runs remain unexecuted. The app still uses ephemeral storage, and
prioritized full review differs from the protocol's targeted-review wording.
No scientific claim is upgraded. The next phase is listed in
`docs/development-backlog.md`.
