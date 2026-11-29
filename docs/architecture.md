# Architecture and migration boundary

Life Event -> Temporal Life Event Graph -> Narrative Role Graph -> Story Claim Graph -> human review -> private approved Story. A distinct consent-aware vault governs the experimental workflow. The Mini Lab is a deterministic inspection dashboard; it is not a live model interface.

The active snapshots are the latest verified package in each product line, not a unified Python library. Preserve historical module versions in `archive/`. Future shared-core migration should establish API contracts, isolate namespaces, run equivalence tests, and version changes before any confirmatory experiment. Paper 02 and Paper 03 are planned research tracks, not completed modules. Personal Facebook is a future product, not an implemented app.

In v0.8.0 the experimental app evolves independently: `pipeline.py` adapts its
own authorized event snapshot and contextual graph to a model prompt and a
generated-claim graph. H1 uses direct generation and full review; H2 adds
contextual provisional roles, a source story plan, and prioritized full review.
The story graph records CITES edges, which do not prove semantic entailment.
It is distinct from the deterministic planning graph used by Mini Lab.

`Study` manages decisions and source versions. `VaultStudy` governs consent,
encrypted source/draft/session records, and dependency deletion. Each generation
stores a manifest in the encrypted story record. A source correction appends a
new event revision and deletes the old draft/approval inside one atomic vault
transaction; regeneration uses the latest source IDs. No imports cross between
active application directories.

In v0.9.0 the experimental app adds durable local storage (`--vault-dir`),
owner-bound envelope key management (`keystore.py`: passphrase + recovery-code
wrapping, crash-safe two-phase DEK rotation, explicit key-loss behavior),
schema v2 migrations (`vault.py`: fail-closed on newer versions, preserve
sources/permissions while invalidating derived records on v1->v2 upgrade),
coordinated snapshot-rollback transactions between `VaultStudy` and `Vault`,
and operational backup/retention/withdrawal lifecycle (`lifecycle.py`). Default
CLI invocation without `--vault-dir` remains ephemeral.
