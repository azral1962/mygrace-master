# MyGRACE Paper 01 — Internal peer review, v0.1
28 November 2026. Simulated internal review, not IEEE editorial feedback.
Basis: manuscript/main.tex, evidence_register.md, Stage 07D narrative_benchmark.py and protocol.md, Stage 07E protocol.md, Stage 07C sc_hvest.py. Review is targeted, not a full replication or systematic literature search.

## Editorial recommendation: major revision; do not submit yet
The central narrative-generation claim lacks comparative natural-language evidence. Numerical validation studies are useful conditional evidence, not evidence of improved autobiographical writing. Retain the title as a research objective; do not claim superiority.

## Reviewer 1 — AI and engineering
- R1.1 (major, II): establish incremental novelty against CARE-ET, GraphPlan, memoir chatbots and provenance-aware generation; complete full-text Five-Layer appraisal with evidence locations and verified bibliography.
- R1.2 (major, IV): define temporal interval versus uncertain point, event/report time, plan realization, contradiction and correction; specify graph invariants and test overlapping, unknown and inconsistent times.
- R1.3 (major, V): distinguish seven semantic roles from eleven progression stages, give executable grammar constraints and nonempty episode rule. Compare supplied role labels with automatic inference; avoid circular role evaluation.
- R1.4 (major, VI): connect LLM output to HVEST; independently segment every atomic claim, including uncited claims. Source IDs do not establish entailment. Demonstrate semantic errors with valid IDs, modality errors, and safe handling of unresolved content.
- R1.5 (major, IV/VI): current Stage 07D prepare() drops canceled/postponed records across all arms. This tests omission rather than reasoning about cancellation; include explicit cancellation evidence in a revised corpus. Test privacy paraphrases and revocation of approval after revision.
- R1.6 (minor, III/VI): distinguish design objective from implemented optimizer; define risk units and all symbols; distinguish static ranking from Bayesian model selection and future joint calibration.

## Reviewer 2 — Human-machine systems
- R2.1 (major, VII): independent raters assess evidence fidelity, not author authenticity. Execute Study A and author feasibility pilot before asserting human benefit.
- R2.2 (major, VII): the three authenticity and agency items are provisional; cognitive interviews, content review and scoring/missingness rules needed before confirmatory use. Avoid psychometric validity claims.
- R2.3 (major, VII): crossover bundles generation and validation; counterbalance topic and period and separately compare identical drafts under full versus targeted review. Specify assistance and time rules.
- R2.4 (major, VI/VII): measure noncompletion, refusals, deferrals, unapproved stories and human correction burden; do not equate faster approval with better autonomy. Preserve final approval and private default.
- R2.5 (major, VII): institutional ethics determination, separate AI/research/disclosure permissions, third-party redaction, retention and withdrawal procedures, accessibility and distress protocol before recruitment. No actual participant data available.
- R2.6 (minor, IX): keep long-term meaning and GRACE estimation outside demonstrated scope; use PUDAL/Five-Layer as design traceability, not outcome evidence.

## Reviewer 3 — methodology and reproducibility
- R3.1 (major, VII/VIII): actual LLM benchmark absent. Freeze held-out independently authored cases and rubric; same model and comparable budgets; log failures, seeds, prompts, model digest and costs. Separate fixtures from generated results.
- R3.2 (major, VII): B3 versus B2 changes Hero prompting and role plan together; B4 versus B3 changes instruction, not verifier. Add factorized arms and separate semantic verification ablation.
- R3.3 (major, VIII): Stage 07B uses synthetic matched risk model; Stage 07C candidate family includes generator and assumed human sensitivity/specificity fixed. Report conditional findings, compare weight-only and no-explore, test misspecification outside candidate family if retaining calibration claims. Do not conflate between-case shift with within-case drift.
- R3.4 (major, VII/VIII): case-level paired unit, stratified bootstrap by scenario, prespecified contrasts, Holm for secondary comparisons, report denominators and failed outputs. Coherence improvement must be accompanied by fidelity; justify any noninferiority margin before data collection.
- R3.5 (major, VIII): distinguish recall of retained initially correct claims (07B/C) from reference fact recall (Study A); report deletion vs correction; 48,000 and 36,000 runs are repeated configurations not independent subjects.
- R3.6 (minor, availability): supply reproducible commands, checksums, pinned dependency versions and run logs; package archives do not constitute an integrated runtime.

## Acceptance gates
G1 literature: completed search log, screened records, full-text cards and appraisal, comparative novelty table.
G2 narrative: held-out corpus with explicit cancellations, frozen factorial contrasts, real LLM results and blinded semantic/coherence ratings; report negative outcomes.
G3 architecture: end-to-end claim verification, correction, approval and revocation tests; document unresolved cases and limitations.
G4 human: institutional approval, feasibility pilot, refined instrument and comparative study appropriate to final claims. No recruitment until approval.
G5 manuscript: align abstract/title/conclusion with actual evidence, verify references, authorship and reproducibility; independent internal re-review.

Editorial recommendation: prioritize G1–G3 before expanding Bayesian calibration. Retain detailed reliability research for Paper 02. Study B may follow as a separate empirical extension if Paper 01 is narrowed explicitly; suitability for target journal must then be reassessed. No gate is marked closed by this review.
