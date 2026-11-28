# Internal re-review — Paper 01 v0.2
Decision: major revision; not ready for submission. Simulated review, not journal feedback.

## Basis
Exact v0.2 LaTeX manuscript, evidence register, response matrix, five-layer matrix, core engine, factorial runner, analyzer, examiner and model. 41 existing tests rerun successfully; package checksum verification performed. Three targeted probes reproduced on synthetic data. No new literature search, LLM inference, human annotation, or participant study. No claim that these checks constitute comprehensive security testing.

## Reviewer 1 — engineering
The manuscript now accurately limits its claims, and LSEB and integrated runtime improve feasibility. TLEG still models uncertain point bounds rather than general interval algebra; role labels use template-oriented rules; recursive grammar and explicit role/claim graphs remain conceptual. Semantic verifier abstains on nonverbatim text. Three-graph novelty is unestablished. Require independent narrative evidence and explicit temporal/semantic tests.

## Reviewer 2 — human-machine systems
Author approval is not objective truth, and synthetic mechanical approval is not author agency. Proposed author questionnaire is provisional. Require ethics review, accessible pilot, scoring validation, and comparative evaluation. Separate identical-draft review-policy experiment from bundled workflow contrast. No efficacy claim for aging or GRACE state is supported.

## Reviewer 3 — methodology
Factorial design improves isolation of prompt-conditioning factors, not entire architecture. Fixture output identical by construction. Primary H contrast and fidelity constraint need preregistration; independent template families and case clustering required. Empty output currently passes metrics without exception, so runner marks it ok. Distinguish transport, parse, schema, empty, truncation and usable narrative outcomes. Character overhead is not measured tokens or energy. Retain negative calibration results.

## New reproducible findings
N1: factorial.metrics accepts empty sentences, returning zero claims and coverage 0; runner would mark ok. Require separate usable-story flag and record denominator including empty outputs.
N2: mixed valid/invalid output has quarantine count 1 yet ready returns True after valid claim accepted. Dropping invalid claims is not itself leakage, but disposition is not explicitly acknowledged. Require review of quarantine or explicit omission acknowledgment before approval.
N3: after revocation at a later policy timestamp, ready is False with new timestamp but True when caller supplies old timestamp. This is a trust-boundary weakness if used in a real publication API; historical snapshots can remain for research but live policy time must be authoritative, not caller-controlled. No deployed vulnerability is claimed.

## Gate disposition
G1 open: full comparative literature appraisal missing.
G2 open: live LLM and independent semantic/coherence evaluation missing.
G3 partial: integrated prototype; semantic and authorization hardening missing.
G4 open: ethics and human evidence absent.
G5 partial: draft, logs, checksums and integrated core; pinned runtime, independent replication and final author metadata pending.

## Action sequence
11A engineering freeze: address N1–N3, regression tests, resume-safe runner, dependency pinning. 11B live dev benchmark: pilot all 8 arms then 60 journeys x 8, log model digest and failures. 11C independent held-out corpus and preregistered test; two independent raters, adjudication, person-level analysis; run literature appraisal in parallel. 11D ethics and author pilot then comparative study. 12 revise and re-review before submission. Do not substitute fixtures for empirical results.
