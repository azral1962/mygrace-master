# Stage 11B — LLM execution handoff
Actual LLM inference was blocked: localhost:11434 refused connection, no Ollama or llama-server executable or Hugging Face hub cache found in this environment. No human data. The unchanged v0.3 runner was tested via a mock HTTP server (8 requests, 7 status types, no duplicated request after resume); mock token counts are fabricated by the test and are not model measurements. fixture_audit.json audits prior fixture records, not new inference.

Linux/macOS: install requirements in a Python virtual environment. Run `python -m unittest -v test_transport` to reproduce mock integration. On the actual Ollama host, check `ollama list` and use exact installed model name. Example:
```
python factorial.py --backend ollama --model gemma3:4b --split dev --limit 1 --out llm_pilot.jsonl
python report_runs.py llm_pilot.jsonl > pilot_report.json
```
Check raw outputs, context capacity, truncation, and model identity. Runner does not explicitly set num_ctx; verify server/model context settings and capture them separately before freezing. Pilot does not establish scientific effectiveness. If adequate, run:
```
python factorial.py --backend ollama --model gemma3:4b --split dev --out llm_dev.jsonl
python report_runs.py llm_dev.jsonl > dev_report.json
python examiner.py llm_dev.jsonl --out audit_dev
python analyze.py llm_dev.jsonl --metric reference_coverage --out coverage.json
```
Use same flags plus --resume to resume. Preserve failures; no silent retries. Return raw runs, manifest, report, model/server configuration, and audit folder. Do not run test split until design frozen. Examiner excludes non-ok runs; report failures separately; reference coverage is not semantic recall. No semantic or human conclusions from structural success. Keep synthetic data only. The mock integration test does not validate actual Ollama behavior.
