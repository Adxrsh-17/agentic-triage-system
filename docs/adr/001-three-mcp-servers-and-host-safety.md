# ADR 001: Three MCP Servers with Host-Enforced Safety

## Status
Accepted (2026-12-20)

## Context
The earlier draft proposed five MCP servers (including an evaluation server) and relied on optional MCP features (Roots, Sampling). Meanwhile, the core rule engine had confirmed safety bugs (substring matches, bare `BP` regex, unitless temperatures, LLM-supplied negation suppression).

## Decision
1. **Fix Phase 0 core bugs first** before exposing functions over MCP.
2. **Split into three servers plus the host:**
   - `triage-rules` (stdio, zero secrets, fail-closed)
   - `triage-handoff` (SBAR/FHIR + hash-chained idempotent audit log)
   - `triage-context` (LLM-visible tools only: Infermedica, follow-ups, patient memory)
3. **Keep evaluation as a CLI (`make eval`)** rather than an MCP server, and enforce holdout policy in CI.
4. **Enforce safety in the host:** The host calls `triage-rules` deterministically with raw text only and computes `max(rules, llm)`.

## Consequences
- Smaller attack surface and simpler per-server secret scoping.
- Identical behavior across `TOOL_BACKEND=local` and `TOOL_BACKEND=stdio`, verified by parity tests.
- Deliberate over-triage (`fail_closed_fallback`) when `triage-rules` is unavailable.
