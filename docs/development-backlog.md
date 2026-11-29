# Development backlog after v0.9.0

v0.9.0 completes all P1 durable storage and operational lifecycle items in
`apps/experimental_app/`: owner-bound durable sessions without implicit consent,
envelope key lifecycle/recovery/rotation, coordinated atomic controller-vault
writes, schema v2 migrations, retention/backup/cross-copy withdrawal, and
recoverable interface errors. See `docs/v0.9.0-storage-lifecycle.md`.
Remote CI execution remains pending a separately authorized upload.

## Completed in v0.9.0 (P1)

| Status | Work item | Recorded evidence |
|---|---|---|
| Done | Define durable vault and identity/session ownership | `test_lifecycle.py` (reopen across restart without implicit consent, owner/allocation checks, isolated periods) |
| Done | Design and implement key lifecycle/recovery | `keystore.py`, `lifecycle.py`, `test_lifecycle.py` (passphrase/recovery wrapping, code rotation, crash-safe DEK rotation, unrecoverable loss) |
| Done | Coordinate controller and vault writes | `vault.py` `SAVEPOINT` transactions + `secure_study.py` snapshot/rollback (`test_lifecycle.py` interrupted writes) |
| Done | Add schema migrations and version checks | `vault.py` v1->v2 migration preserving sources/consents & invalidating derived records; fail-closed on future schemas |
| Done | Define retention, backup and deletion behavior | `lifecycle.py` online backups, checksum verification, restore, expiry purge, withdrawal across active and backup copies |
| Done | Make failures recoverable in the interface | Classified timeout/unavailable/malformed/permission/storage errors returning recoverable UI with intact session state |

## Next priorities (v0.9.x hardening & v0.10.0 independent benchmark)

| Priority | Work item | Completion evidence |
|---|---|---|
| P2 | Complete intended-user accessibility assessment | Keyboard, screen reader, readability and assistance requirements verified for adults aged 60+ |
| P2 | Execute OS/Python CI matrix | Passing remote runs on Windows/Linux (Python 3.13/3.14) with retained logs after separately authorized upload |
| P2 | Improve model instructions without weakening review | Retain malformed and modality-error cases as regression challenges |
| P3 | Prepare v0.10.0 independent benchmark (Study A) | Non-overlapping templates/split, rights/provenance, frozen annotation rubric, blinded two-rater semantic evaluation, controlled actual-LLM factorial run |

Neither v0.9.0 nor v0.10.0 authorizes human recruitment. Ethics readiness,
protocol freeze, feasibility pilot, and main study remain separate gates. Public
sharing, multi-user hosting, and Paper 02/03 expansion remain outside the next phase.
