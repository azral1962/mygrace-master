# Development backlog after v0.8.0

v0.8.0 integrates the experimental app's own graphs with actual local inference,
claim review, source revision and encrypted provenance. Headless Chrome flows
with fixture and actual-model generation passed. See `docs/v0.8.0-integration.md`.
Remote CI execution remains pending a separately authorized upload.

Target v0.9.0: reliable local storage and operational data lifecycle.

| Priority | Work item | Completion evidence |
|---|---|---|
| P1 | Define durable vault and identity/session ownership | Reopen the correct synthetic session after restart without implicit consent |
| P1 | Design and implement key lifecycle/recovery | Explicit key ownership, protection, recovery/loss behavior and rotation policy |
| P1 | Coordinate controller and vault writes | Interrupted writes cannot expose stale approved stories or half-saved revisions |
| P1 | Add schema migrations and version checks | Supported upgrades preserve sources/permissions and invalidate affected derived state |
| P1 | Define retention, backup and deletion behavior | Synthetic recovery and withdrawal tested across active and backup copies |
| P1 | Make failures recoverable in the interface | Model unavailable, timeouts, malformed output and storage errors preserve clear session state |
| P2 | Complete intended-user accessibility assessment | Keyboard, screen reader, readability and assistance requirements verified |
| P2 | Execute OS/Python CI matrix | Passing remote runs with retained logs after separately authorized upload |
| P2 | Improve model instructions without weakening review | Retain malformed and modality-error cases as regression challenges |
| P3 | Prepare v0.10.0 independent benchmark | Rights/provenance, independent split and frozen annotation rubric |

v0.9.0 does not authorize human recruitment. Ethics readiness, protocol freeze,
feasibility pilot, and main study remain separate gates. Public sharing,
multi-user hosting and Paper 02/03 expansion remain outside this next phase.
