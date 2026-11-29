# MyGRACE experimental app v0.8.0

Integrated local-model engineering prototype, evolved from Stage 11D.3C.2.
**Fictional data only. Do not recruit participants or enter actual personal data.**

## Run

Install the root `requirements-baseline.txt` into a Python 3.13 environment.
Run root `scripts/verify.py` and `scripts/smoke.py` for isolated checks. Enable
UTF-8 for direct commands on Windows: `$env:PYTHONUTF8 = '1'`.
From this directory:

```sh
python secure_app.py --participant SYN-001 --period 1 --condition H2 --topic X --model llama3.2:latest
```

Use the exact installed Ollama model name. Open the printed loopback URL and
enter the temporary operator code. `--port` defaults to 8765. Without `--model`,
the app explicitly uses synthetic fixture generation; model errors never trigger
fixture fallback. `app.py` remains inherited internals, not the governed entry point.

## Workflow and provenance

Grant participation and local AI permissions, add fictional events, generate,
review every claim, approve a private version, finish and export metrics.
Research-metrics permission is required to finish/export in this prototype.
H1 uses direct generation and full review. H2 adds contextual provisional roles
and a source plan, with prioritized full review. Both require explicit decisions
on all claims. A deferred claim prevents approval; invalid references and wrong
modality can only be rejected. A valid citation is not proof of semantic support.

Source correction appends a new revision and clears the old draft, provenance
and approval. Regeneration uses the latest source references. The generated
story graph reflects actual model claims and current author decisions.
Generation manifests are encrypted with each story; authenticated `/provenance`
requires AI consent and a current draft. Exports contain bounded metrics, not
narratives. Revocation clears affected derived state; withdrawal deletes vault
records and invalidates the browser capability. Audit metadata remains.

## Evidence and reproduction

See `../../docs/v0.8.0-integration.md` and `../../verification/v0.8.0-*` for actual
local-model and headless Chrome evidence, including unsuccessful development
attempts. The optional root `requirements-browser.txt` supports
`scripts/browser_smoke.py`. `integration_pilot.py --model <exact-name> --out
<new-directory>` runs a fictional H1/H2 engineering pilot with mechanical
exact-source decisions, not participant judgments. No controlled comparative
benchmark, independent semantic evaluation, or human study has been completed.
Historical Stage 11D.3C.2 results remain in `archive/stage11d3c2/`; original local
`regression.txt` and rehearsal outputs describe that older snapshot.

## Limits

One local session in one trusted process, temporary database, fresh in-memory
AES-256-GCM key, no recovery across runs. The operator code and HttpOnly,
SameSite=Strict session cookie are not institutional identity management.
Loopback HTTP is not TLS. Host, Origin and form-token checks remain enforced.
No atomic transaction spans Python state and vault writes. Metadata is not
fully encrypted; Python, model and browser may retain plaintext/caches.
Deletion does not guarantee secure erasure of external copies. Durable storage,
key management, backups, multi-user operation and independent security review
remain later work. No production-security or regulatory-compliance claim.

Protocol v0.3 is a draft, not ethics approval. Instruments are provisional.
Research-metrics consent currently gates finishing; a real study must permit
stopping independently of optional data permissions. Accessibility screenshots
and automated flows do not establish accessibility for intended participants.
