# Governance and ethics readiness — draft for institutional review
## Scope
Paper 01: immediate narrative authenticity, agency and interaction burden in the H1/H2 crossover. No public publishing, medical assessment, or GRACE scoring in the human study. Pilot 8–12 separate from main recruitment. The earlier protocol remains the basis; this supplement does not authorize enrollment.
## Purpose and data boundaries
Participation and necessary local AI processing require explicit documented decisions. Research metrics are a core study purpose disclosed before enrollment. Independent access to story evidence, audio, publication excerpts and secondary reuse require distinct choices; declining optional permissions must not affect services. Confirm scope of optional independent review with ethics committee and record missing ratings, not guessed values. Owner access is distinct from research access. Identity linkage and signed consent remain in a separate institution-controlled encrypted location. No direct identifiers in analysis files. Free text and third-party details require participant-assisted review before any AI processing. Coded data remain personal data where reidentification is possible.
## Operational requirements (not implemented)
- App authentication, least-privilege service identities, no public or LAN exposure, authenticated owner binding and per-purpose access at every operation; no legacy bypass.
- Secure key generation/storage/rotation/recovery, encrypted host and backups, transactional revocation and authorization, restricted local model, no telemetry or prompt retention unless approved. Verify restoration and deletion on backups and all derived artifacts.
- Record consent version, scope, time, authorized processor, withdrawal instructions, contact, retention, incident procedure; signed evidence managed separately. Review retention proposal of 12 months after study closure with institution, including separate audit retention and legal exceptions. No invented legal deadlines in participant materials.
- Data inventory: source, prompt, response, graph, story, questionnaire, exports, evaluator copies, identity linkage, logs, backups. Record explicit dependency edges; investigate indirect disclosure; delete or quarantine derivatives and verify external copies. Previously disclosed copies and irreversible aggregates require explicit explanation of limits.
- No model training or reuse without separate authorization. No automated decision regarding clinical status or eligibility.
## Risk register
| Risk | Mitigation required | Status |
|---|---|---|
| Unauthorized access or identity spoofing | Authenticated principal, service isolation | Open |
| Excessive prompt context | Per-task evidence allowlist, redaction | Partial prototype |
| Consent revocation bypass | Latest policy, atomic check and use | Partial prototype |
| Derived data persists | Provenance, deletion and external copy inventory | Partial prototype |
| Key exposure or lost key | Institutional key management | Open |
| Narrative distress | Stop, skip, break, trained facilitator and approved referral plan | Protocol only |
| Coercion or accidental approval | Independent consent and explicit choices | Protocol only |
| Disclosure of third-party data | Review and redaction before AI | Open |
| Reidentification of metrics | Access controls and disclosure review | Open |
| Untracked incident | Incident response plan, institutional escalation and applicable notification obligations | Open |
## Before enrolling anyone
Institutional ethics determination/approval; approved information and consent materials, contact/compensation/withdrawal terms; controller/processor responsibilities and legal review; data impact/risk assessment; actual LLM pilot on synthetic inputs; authenticated app integration; deletion and restore tests; security and accessibility review; facilitator training and frozen H1/H2 protocol. No gate is certified by this package.
## Legal reference for institutional review
Indonesia Law No. 27 of 2022 on Personal Data Protection, particularly Arts. 20–21 on processing basis and consent information. Official JDIH BPK record: https://peraturan.bpk.go.id/Details/229798/uu-no-27-tahun-2022 . Review current implementing regulations, relevant decisions and institutional obligations before enrollment. This is not a legal compliance opinion.
