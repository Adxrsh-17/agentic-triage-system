# Limitations & Research Prototype Notice

`agentic-triage-system` is a **research and engineering prototype** for clinical decision support. It is **not** a certified medical device, **not** HIPAA-certified, and **not** cleared for clinical deployment.

## Known Limitations
1. **Synthetic evaluation data:** `eval/cases.jsonl` contains synthetic, author-labeled vignettes rather than real hospital EHR encounters.
2. **Negation edge cases:** Clause-scoped NegEx handles common clinical patterns (e.g., "has not eaten … seizure", "no SOB earlier, now severe SOB"), but double negatives and idioms can still challenge rule parsing.
3. **FHIR validation:** `generate_fhir_r4_bundle` now base64-encodes `DocumentReference` attachments and emits red-flag `Condition` entries, but has not been run against the official Java HL7 FHIR Validator in CI.
4. **MCP subprocess overhead:** The single-shot `stdio` client spawns a subprocess per call. Persistent long-lived MCP sessions or Streamable HTTP are recommended for lower latency.
5. **No production auth/IdP:** The repository provides scoped token verification helpers (`mcp_servers._shared.security`) and internal Docker networks, not a full OAuth 2.1/OIDC identity provider.
6. **Fail-closed over-triage:** When `triage-rules` is unreachable, the host deliberately escalates to `EMERGENCY` (ESI 2) for mandatory clinician review. This prioritizes safety over ED throughput.
