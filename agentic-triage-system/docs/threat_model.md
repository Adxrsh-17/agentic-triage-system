# MCP Threat Model

## Scope
Covers the host orchestrator (`api.py` / `app.py` / `agent/mcp/registry.py`) and three MCP servers (`triage-rules`, `triage-handoff`, `triage-context`).

## Assets & Trust Boundaries
1. **Safety floor (`triage-rules`)**: Must never be skipped or downgraded by an LLM.
2. **External/patient text (`triage-context`)**: Free-text complaints, Infermedica payloads, and memory snippets are **untrusted**.
3. **Audit ledger (`triage-handoff`)**: Append-only SHA-256 hash-chained encounter log.
4. **Credentials**: Isolated per server via separate Docker Compose `env_file` entries.

## Mitigations
| Threat | Mitigation |
|---|---|
| Prompt injection via patient text or memory snippets | `triage-context` wraps untrusted outputs in `<untrusted_clinical_data>` tags and neutralizes embedded closing tags. |
| LLM suppresses red flags via `pertinent_negatives` | `triage-rules` accepts raw complaint text, age, and vitals only; `rule_risk` ignores external `pertinent_negatives`. |
| LLM bypasses deterministic safety floor | Host calls `triage-rules` deterministically and enforces `final = max(rules, llm)`; `TRIAGE_MODE=llm` is disabled unless `ALLOW_UNSAFE_LLM_ONLY_EVAL=1`. |
| `triage-rules` outage causes silent under-triage | Host **fails closed** to `EMERGENCY` (ESI 2, `hitl_required=True`) and records `triage-rules` in `degraded_services`. |
| Secret leakage across servers | `triage-rules` receives zero secrets; `redact_secrets()` masks `gsk_`/`pcsk_`/`sk-` patterns in errors. |
| Cross-patient memory leakage | `lookup_similar_cases` rejects shared `default` / `default_patient` identifiers. |
| Audit log tampering / duplicate writes | `TriageAuditLogger.log_encounter` assigns IDs under a lock, chains SHA-256 hashes, supports idempotency keys, and exposes `verify_chain()`. |
| Unauthorized HTTP calls | Scoped bearer token verification (`verify_scoped_token`) with constant-time comparison and least-privilege scopes. |
