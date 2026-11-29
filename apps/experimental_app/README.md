# MyGRACE experimental app v0.9.0

Integrated local-model and durable encrypted-vault engineering prototype, evolved from v0.8.0 and Stage 11D.3C.2.
**Fictional data only. Do not recruit participants or enter actual personal data.**

## Run

Install the root `requirements-baseline.txt` into a Python 3.13 environment.
Run root `scripts/verify.py`, `scripts/smoke.py`, and `scripts/check_checksums.py` for isolated checks. Enable UTF-8 for direct commands on Windows: `$env:PYTHONUTF8 = '1'`.

### Ephemeral mode (default, backwards compatible)
From this directory:

```sh
python secure_app.py --participant SYN-001 --period 1 --condition H2 --topic X --model llama3.2:latest
```

Use the exact installed Ollama model name. Open the printed loopback URL and
enter the temporary operator code. `--port` defaults to 8765. Without `--model`,
the app explicitly uses synthetic fixture generation; model errors never trigger
fixture fallback. `app.py` remains inherited internals, not the governed entry point.

### Durable mode (`--vault-dir`, v0.9.0)
To persist encrypted synthetic sessions across restarts with an owner-bound envelope keystore:

```sh
$env:MYGRACE_VAULT_PASSPHRASE = 'fictional-synthetic-passphrase'
python secure_app.py --participant SYN-001 --period 1 --condition H2 --topic X --vault-dir ../../local_runs/syn-vault --backup-dir ../../local_runs/syn-backups --recovery-code-out ../../local_runs/syn-recovery.txt
```

Additional durable CLI options:
- `--passphrase-file <path>` or `--passphrase-env <VAR>` (default `MYGRACE_VAULT_PASSPHRASE`)
- `--recovery-code-env <VAR>` + `--new-passphrase-env <VAR>` (recover forgotten passphrase and rotate recovery code)
- `--rotate-key` (crash-safe two-phase DEK rotation across `keystore.json` and `vault.db`)
- `--retention-days <N>` (optional per-record expiration metadata)

## Workflow, lifecycle, and provenance

Grant participation and local AI permissions, add fictional events, generate,
review every claim, approve a private version, finish, and optionally export
metrics. Finishing a session no longer requires optional `research_metrics`
consent; `/export` remains blocked without `research_metrics` permission.
Reopening a durable session preserves sources and granted permissions without
ever granting implicit consent, and validates allocation and draft integrity.

H1 uses direct generation and full review. H2 adds contextual provisional roles
and a source plan, with prioritized full review. Both require explicit decisions
on all claims. A deferred claim prevents approval; invalid references and wrong
modality can only be rejected. A valid citation is not proof of semantic support.

Source correction appends a new revision and atomically clears the old draft,
provenance, and approval in one SQLite transaction. Interrupted storage writes
roll back both vault and in-memory state (`StorageError`) and render a
recoverable error banner rather than corrupting the session. Model timeouts,
unavailability, malformed outputs, and missing consents also preserve session
state and render actionable recovery guidance.

Generation manifests (`mygrace-generation-v1`) are encrypted with each story;
authenticated `/provenance` requires AI consent and a current draft. Exports
contain bounded metrics, not narratives. Verified backups (`lifecycle.py`) can
be created, verified, restored, and expired; withdrawal purges records across
the active vault, registered backup copies, and single-owner keystores while
invalidating the browser session capability.

## Evidence and reproduction

See `../../docs/v0.9.0-storage-lifecycle.md`, `../../docs/v0.8.0-integration.md`,
`../../verification/v0.9.0-*`, and `../../verification/v0.8.0-*`. The optional
root `requirements-browser.txt` supports `scripts/browser_smoke.py`.
`integration_pilot.py --model <exact-name> --out <new-directory>` runs a
fictional H1/H2 engineering pilot with mechanical exact-source decisions. No
controlled comparative benchmark, independent semantic evaluation, or human
study has been completed. Historical Stage 11D.3C.2 results remain in
`archive/stage11d3c2/`.

## Limits

One local session in one trusted process, local file-based envelope keystore
(`scrypt` + AES-256-GCM), and loopback HTTP (not TLS). The operator code and
`HttpOnly`, `SameSite=Strict` session cookie are not institutional identity
management or HSM security. Host, Origin, and form-token checks remain enforced.
Metadata is not fully encrypted; Python, model, and browser may retain
plaintext/caches. Application-level deletion cannot guarantee secure erasure of
unregistered external copies, OS snapshots, or SSD wear-leveling blocks.
Accessibility screenshots and automated browser flows do not establish
accessibility for intended older-adult participants. Protocol v0.3 is a draft,
not ethics approval. No production-security or regulatory-compliance claim.
