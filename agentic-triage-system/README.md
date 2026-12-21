# Agentic Triage Copilot

> **Full-Stack & MCP Clinical Decision-Support Research Prototype**  
> Hybrid emergency triage pipeline combining **3 least-privilege MCP servers** (`mcp 2.4`), a deterministic safety floor, human-in-the-loop review, and HL7 FHIR R4 handoff generation.

[![CI Pipeline](https://github.com/Adxrsh-17/agentic-triage-system/actions/workflows/ci.yml/badge.svg)](https://github.com/Adxrsh-17/agentic-triage-system/actions)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![MCP 2.4](https://img.shields.io/badge/MCP-2.4%20(MCPServer)-7c3aed.svg)](https://modelcontextprotocol.io/)
[![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-orange.svg?logo=langchain&logoColor=white)](https://github.com/langchain-ai/langgraph)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Streamlit UI](https://img.shields.io/badge/UI-Streamlit-ff4b4b.svg?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## Overview

Emergency department (ED) intake requires rapid prioritization across the 5-level **Emergency Severity Index (ESI)**. Autonomous LLMs can misclassify acute presentations or be influenced by prompt injection.

**Agentic Triage Copilot** separates untrusted context enrichment from safety-critical logic using the **Model Context Protocol (MCP)**:
- The **host** (`api.py` / `app.py` + `TriageMCPClient`) always calls the deterministic `triage-rules` server directly with **raw patient text only** and enforces **`Final ESI = min(Rules, LLM)`** (higher severity always wins).
- **LLM-visible tools** are strictly limited to `triage-context`, whose outputs are wrapped in `<untrusted_clinical_data>` delimiters.
- If `triage-rules` is unreachable, the host **fails closed** to `EMERGENCY` (ESI 2) for mandatory clinician review.

---

## System Architecture

![System Architecture](assets/system_architecture.png)

### MCP Server Layout (`mcp 2.4.0` · `MCPServer`)

| Server | Module | Secrets | Tools / Resources | Failure Policy |
|:---|:---|:---|:---|:---|
| **`triage-rules`** | `mcp_servers/triage_rules/server.py` | **None** | `assess_acuity`, `detect_red_flags_tool`, `check_vitals_tool`, `rules://ruleset/{version}` | **Fail-closed** → ESI 2 + HITL |
| **`triage-handoff`** | `mcp_servers/triage_handoff/server.py` | Audit log path only | `generate_sbar`, `generate_fhir_bundle`, `append_audit_entry`, `verify_audit_chain`, `fhir://templates/sbar-v1` | **Block release** if audit write fails |
| **`triage-context`** | `mcp_servers/triage_context/server.py` | Infermedica / Pinecone only | `parse_symptoms_context`, `suggest_followup_questions`, `lookup_similar_cases` | **Degrade gracefully** + record `degraded_services` |

*Design rationale: [`docs/adr/001-three-mcp-servers-and-host-safety.md`](docs/adr/001-three-mcp-servers-and-host-safety.md) · Security controls: [`docs/threat_model.md`](docs/threat_model.md) · Honest limits: [`docs/limitations.md`](docs/limitations.md).*

---

## 5-Minute Quickstart

```bash
git clone https://github.com/Adxrsh-17/agentic-triage-system.git
cd agentic-triage-system

python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows (or: source venv/bin/activate)
pip install -r requirements.txt -r requirements-dev.txt
```

### Run Tests & Linter (Offline)
```bash
# 127 total tests: Phase 0 regressions, Hypothesis property test, MCP contracts & stdio parity
pytest tests/ -v
pytest tests/test_phase0_safety.py tests/mcp/ -v   # or: make mcp-test
ruff check agent mcp_servers tests/test_phase0_safety.py tests/mcp scripts/benchmark_mcp.py
```

### Inspect MCP Server & Run Benchmark
```bash
make mcp-inspect   # Launches MCP Inspector on triage-rules (requires npx)
make mcp-bench     # Reproduces docs/results/mcp_benchmark.md
```

Copy [`configs/claude_desktop_config.example.json`](configs/claude_desktop_config.example.json) into Claude Desktop or Cursor to connect all three stdio MCP servers immediately.

### Launch Applications
```bash
streamlit run app.py                                   # Clinician workstation (http://localhost:8501)
uvicorn api:app --reload --host 0.0.0.0 --port 8000    # REST API + OpenAPI docs (/docs)
```

---

## Phase 0 Safety Hardening (Verified by Regression Tests)

Before exposing the engine over MCP, core safety defects were fixed and locked down in [`tests/test_phase0_safety.py`](tests/test_phase0_safety.py):
- **Word-boundary matching + chronic exclusions:** `glaucoma`/`sarcoma` no longer match `coma`; `sleep apnea` no longer triggers acute `apnea` ESI 1.
- **Strict BP & unit parsing:** `pain 10/10` is never parsed as blood pressure; temperatures normalize `°F`/`°C` consistently via `normalize_temperature_c`.
- **Clause-scoped NegEx:** Fixes `"has not eaten … seizure"` and `"no SOB earlier, now severe SOB"`.
- **Raw-text-only safety floor:** `rule_risk` ignores LLM-produced `pertinent_negatives` so models cannot suppress red flags.
- **Shared thresholds & pediatric brackets:** Single `ESI_1_THRESHOLDS` table shared by `rules.py` and the fast path, plus school-age (8–12) and adolescent (13–17) vital bounds.
- **Hash-chained, idempotent audit log:** `TriageAuditLogger` assigns IDs under a lock, chains SHA-256 hashes (`verify_chain()`), and deduplicates by `idempotency_key`.
- **FHIR R4 attachment fix:** `DocumentReference.content[0].attachment.data` is properly base64-encoded and includes red-flag `Condition` entries.

---

## Measured Benchmarks

Reproduce with `python scripts/benchmark_mcp.py` (full output in [`docs/results/mcp_benchmark.md`](docs/results/mcp_benchmark.md)):

| Backend | Runs | p50 (ms) | p95 (ms) | Mean (ms) |
|:---|:---:|:---:|:---:|:---:|
| `local` (in-process) | 50 | **1.73** | **2.19** | 3.58 |
| `stdio` (warm persistent session) | 50 | **4.01** | **5.58** | 4.25 |
| `stdio` (cold subprocess/call) | 5 | **5,154.05** | **5,523.90** | 5,176.80 |

| MCP Server | Tools | Schema Bytes | Approx. Tokens (~chars/4) |
|:---|:---:|:---:|:---:|
| `triage-rules` | 3 | 2,076 | 519 |
| `triage-handoff` | 4 | 4,717 | 1,179 |
| `triage-context` | 3 | 1,872 | 468 |

*Note: Single-shot `stdio` spawns a fresh Python process per call; persistent sessions or Streamable HTTP amortize startup.*

---

## Clinician Workstation & Interoperability UI

| Emergency Triage Workstation & Telemetry Intake | Physician SBAR Note & HL7 FHIR R4 Bundle |
|:---:|:---:|
| ![Nurse Triage Workstation](assets/ui_intake_workstation.png) | ![SBAR & HL7 FHIR R4 Bundle](assets/ui_sbar_fhir_bundle.png) |

---

## Repository Structure

```text
agentic-triage-system/
├── agent/
│   ├── mcp/registry.py          # Host TriageMCPClient (local|stdio, circuit breaker, fail-closed)
│   ├── nodes/                   # LangGraph intake, risk, safety nodes
│   ├── audit_logger.py          # SHA-256 hash-chained, idempotent encounter logger
│   ├── multi_agent.py           # LangGraph StateGraph & ESI-1 fast path
│   ├── rules.py                 # Pure deterministic safety floor (no MCP dependency)
│   ├── sbar_generator.py        # SBAR note & base64 HL7 FHIR R4 bundle generator
│   └── schemas.py               # Pydantic data models
├── mcp_servers/
│   ├── _shared/                 # MCPErrorPayload, W3C traceparent, security/delimiters
│   ├── triage_rules/            # Zero-secret deterministic safety-floor server
│   ├── triage_handoff/          # SBAR, FHIR R4 & hash-chained audit server
│   └── triage_context/          # LLM-visible context server (Infermedica, memory)
├── configs/                     # Claude Desktop & dev server configs, per-server env examples
├── deploy/                      # Dockerfile.mcp-base & docker-compose.mcp.yml (internal network)
├── docs/                        # threat_model.md, limitations.md, adr/, results/mcp_benchmark.md
├── scripts/benchmark_mcp.py     # Reproducible local vs stdio latency & schema benchmark
├── tests/
│   ├── test_phase0_safety.py    # Phase 0 regressions & Hypothesis invariant property test
│   └── mcp/test_mcp_suite.py    # Contract, parity, fail-closed, security & prompt-injection tests
├── api.py                       # FastAPI REST microservice
├── app.py                       # Streamlit clinician workstation UI
└── Makefile                     # Developer shortcuts (mcp-test, mcp-bench, mcp-inspect)
```

---

## Disclaimer & Limitations

> [!WARNING]
> **Research Prototype Only:** This project is for engineering and educational evaluation only. It is **not** a certified medical device, **not** HIPAA-certified, and **not** cleared for clinical use. Synthetic data only; all clinical decisions must be made by licensed professionals. See [`docs/limitations.md`](docs/limitations.md).

## License

MIT License — see [LICENSE](LICENSE).
