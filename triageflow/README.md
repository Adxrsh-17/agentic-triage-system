# TriageFlow: High-Reliability Multi-Agent Clinical Triage Decision-Support Platform

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-14%20(App%20Router)-black.svg)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.5-blue.svg)](https://www.typescriptlang.org/)
[![HL7 FHIR](https://img.shields.io/badge/HL7%20FHIR-R4%20Compliant-firebrick.svg)](https://hl7.org/fhir/R4/)
[![Tests](https://img.shields.io/badge/PyTest-35%20Passed%20(100%25)-brightgreen.svg)]()

> **CRITICAL MEDICAL & LEGAL DISCLAIMER**:  
> TriageFlow is an educational prototype and clinical decision-support platform designed to assist emergency department intake workflows. It is **NOT** a certified diagnostic medical device, does **NOT** provide definitive medical diagnoses, and must **NEVER** replace qualified clinical judgment by licensed emergency physicians or triage nurses. All patient presentations and clinical recommendations must be independently reviewed and finalized under licensed clinician oversight. All demo data is strictly synthetic.

---

## Architecture Overview

```
                                      ┌────────────────────────────────────────────────┐
                                      │   Next.js 14 Frontend (App Router, Tailwind)    │
                                      │   - Bilingual Intake Wizard (English / தமிழ்)   │
                                      │   - Live Priority Queue & Clinician HITL Modal │
                                      │   - Real-Time Node Traversal Stepper (SSE)     │
                                      └───────────────────────▲────────────────────────┘
                                                              │
                                            REST API (v1)     │  Server-Sent Events (SSE)
                                            JWT Bearer + PII  │  Node Traversal Events
                                                              │
                                      ┌───────────────────────▼────────────────────────┐
                                      │              FastAPI Async Backend             │
                                      │   - Argon2id & JWT Auth / RBAC                 │
                                      │   - Multi-Tenant Isolation (Repo Layer)        │
                                      │   - AES-128-CBC + HMAC-SHA256 (Fernet) PII     │
                                      │   - Cryptographic SHA-256 Hash Audit Ledger    │
                                      └───────────────────────▲────────────────────────┘
                                                              │
                                                Internal Importable Package
                                                              │
                                      ┌───────────────────────▼────────────────────────┐
                                      │             packages/triage_core               │
                                      │   - Sub-ms ESI 1 Fast-Path Short Circuit       │
                                      │   - Windowed NegEx Resolution Engine           │
                                      │   - Pediatric Vital Signs Danger Zones         │
                                      │   - "Escalate-Never-Downgrade" Consensus       │
                                      │   - SBAR & HL7 FHIR R4 Transaction Bundles     │
                                      └────────────────────────────────────────────────┘
                                            │                 │                │
                                      ┌─────▼──────┐    ┌─────▼──────┐   ┌─────▼──────┐
                                      │   Tier 1   │    │   Tier 2   │   │   Tier 3   │
                                      │ Infermedica│───▶│  Groq LLM  │──▶│Rules Safety│
                                      │ REST API   │    │(Llama-3.3) │   │Floor (100% │
                                      │(Ext. Diag) │    │(Reasoning) │   │  Offline)  │
                                      └────────────┘    └────────────┘   └────────────┘
```

---

## Monorepo Layout

```
triageflow/
├── apps/
│   ├── web/                     # Next.js 14 App Router, TypeScript, Tailwind CSS, Zustand
│   │   ├── src/
│   │   │   ├── app/             # Route handlers (/login, /dashboard, /dashboard/intake, /dashboard/queue)
│   │   │   ├── components/      # UI components (IntakeForm, TriageProgressStream, Navbar, DisclaimerBanner)
│   │   │   ├── lib/             # API client, bilingual dictionary (i18n.ts)
│   │   │   └── store/           # Zustand stores (Auth, Role Persona, Language)
│   │   ├── package.json
│   │   └── tsconfig.json
│   └── api/                     # FastAPI async backend service
│       ├── src/
│       │   ├── api/v1/          # REST endpoints (auth, patients, encounters, triage, audit)
│       │   ├── core/            # Config, security (Argon2, Fernet, JWT), database, logging, errors
│       │   ├── models/          # SQLAlchemy 2.0 Models (Tenant, User, Patient, Encounter, AuditLogEntry)
│       │   ├── repositories/    # Data access layer strictly enforcing tenant_id on all queries
│       │   ├── schemas/         # Pydantic v2 validation models
│       │   ├── services/        # Business logic (AuthService, PatientService, EncounterService, TriageService, AuditService)
│       │   ├── worker.py        # ARQ Redis background worker
│       │   └── main.py          # FastAPI application entrypoint with auto-seeding & health checks
│       ├── tests/               # PyTest backend tests (Auth, Tenant Isolation, Hash-Chain Tamper Detection, Lockout)
│       └── requirements.txt
├── packages/
│   └── triage_core/             # Framework-agnostic clinical decision library
│       ├── triage_core/
│       │   ├── nodes/           # Intake extraction, Risk assessment, Safety guardrails
│       │   ├── rules.py         # NegEx resolution, pediatric vitals danger zones, ESI v4 rules
│       │   ├── pipeline.py      # TriagePipeline runner with async event generator & ESI 1 fast-path
│       │   ├── schemas.py       # Pydantic clinical models (Vitals, IntakeResult, RiskResult, TriageRequest/Response)
│       │   ├── sbar.py          # SBAR handoff note & HL7 FHIR R4 Bundle generator
│       │   └── telemetry.py     # Latency tracking and Langfuse observability hooks
│       ├── tests/               # PyTest pipeline tests (Fast-path, Hypoxia, NegEx, Pediatric, Red flags)
│       └── pyproject.toml
├── infra/
│   ├── docker-compose.yml       # Production Compose (PostgreSQL with pgvector, Redis 7, API, ARQ Worker)
│   ├── Dockerfile.api           # Container image for FastAPI backend and worker
│   └── k6/                      # Load testing benchmarks
├── docs/
│   ├── adr/                     # Architectural Decision Records (ADR 001 - 003)
│   └── ARCHITECTURE.md          # Comprehensive architectural specification
└── .env.example
```

---

## Key Differentiators & Engineering Highlights

### 1. "Escalate-Never-Downgrade" Invariant
To prevent algorithmic under-triage of lethal emergencies:
$$\text{FinalRisk} = \max(\text{ExternalAPIRisk}, \text{LLMRisk}, \text{DeterministicRuleFloor})$$
Where ordinal acuity order is: $\text{EMERGENCY (3)} > \text{URGENT (2)} > \text{ROUTINE (1)}$. An LLM or statistical model is never permitted to downgrade a patient whose vital signs or red flags indicate an emergency.

### 2. 3-Tier Multi-Agent Fault Tolerance
- **Tier 1 (High Acuity External)**: Infermedica REST API / Pinecone semantic cache.
- **Tier 2 (Internal Reasoning)**: Groq (Llama-3.3-70b-versatile) producing clinical justifications.
- **Tier 3 (Deterministic Rule Floor)**: ESI v4 pediatric/adult physiological danger zones, windowed NegEx negation resolution. Operates 100% offline with zero external network dependencies.

### 3. Sub-Millisecond ESI 1 Fast-Path Short Circuit
Presentations exhibiting catastrophic resuscitation indicators (cardiac/respiratory arrest, apnea, pulseless, comatose, or decompensated vital collapse with $SpO_2 < 90\%$) bypass external network hops and execute in $< 5 \text{ ms}$, immediately alerting the charge nurse and routing the patient to the resuscitation bay.

### 4. Cryptographic SHA-256 Tamper-Evident Audit Ledger
Every clinical interaction is stored in an append-only hash chain:
$$\text{Hash}_n = \text{SHA-256}(\text{Hash}_{n-1} \,\|\, \text{action} \,\|\, \text{payload} \,\|\, \text{timestamp})$$
A dedicated `/api/v1/audit/verify` endpoint verifies cryptographic chain integrity across historical records and surfaces instant alerts if any row was tampered with.

### 5. Multi-Tenant Logical Data Isolation & Fernet PII Encryption
- Logical data boundaries are enforced at the repository layer by injecting `tenant_id` on every query filter.
- Patient identifying fields (Name, Hospital MRN, Contact Phone) are symmetrically encrypted at rest using AES-128-CBC with HMAC-SHA256 authenticated encryption (`Fernet`).

### 6. Real-Time Node-by-Node Execution Streaming (SSE)
Intake submissions return immediate `HTTP 202 Accepted` status codes with a `job_id`. The client connects to `/api/v1/triage/stream/{job_id}` over Server-Sent Events (SSE) to visualize real-time pipeline execution across all 7 nodes:
$$\text{Intake} \longrightarrow \text{Red Flags} \longrightarrow \text{Risk} \longrightarrow \text{Consensus} \longrightarrow \text{Safety} \longrightarrow \text{SBAR/FHIR} \longrightarrow \text{HITL Gate}$$

---

## Automated PyTest Verification (39/39 Tests Passing)

```bash
$ pytest -v

packages/triage_core/tests/test_properties.py::test_property_adding_red_flag_never_downgrades_acuity PASSED
packages/triage_core/tests/test_properties.py::test_property_worsening_hypoxia_never_downgrades_acuity PASSED
packages/triage_core/tests/test_properties.py::test_property_hypotensive_shock_never_downgrades_acuity PASSED
packages/triage_core/tests/test_properties.py::test_property_consensus_max_severity PASSED
packages/triage_core/tests/test_properties.py::test_property_resuscitation_always_esi_1 PASSED
packages/triage_core/tests/test_triage_core.py::test_esi_1_fast_path_unresponsive PASSED
packages/triage_core/tests/test_triage_core.py::test_vital_collapse_hypoxia PASSED
packages/triage_core/tests/test_triage_core.py::test_negex_negation_scope PASSED
packages/triage_core/tests/test_triage_core.py::test_pediatric_vital_danger_zones PASSED
packages/triage_core/tests/test_triage_core.py::test_emergency_red_flag_chest_pain PASSED
packages/triage_core/tests/test_triage_core.py::test_urgent_tier_presentation PASSED
packages/triage_core/tests/test_triage_core.py::test_routine_presentation PASSED
apps/api/tests/test_backend.py::test_pii_encryption_roundtrip PASSED
apps/api/tests/test_backend.py::test_tenant_data_isolation PASSED
apps/api/tests/test_backend.py::test_audit_hash_chain_tamper_detection PASSED
apps/api/tests/test_backend.py::test_account_lockout_policy PASSED
tests/test_performance_load.py::test_database_explain_query_plan_uses_indexes PASSED
tests/test_performance_load.py::test_concurrent_intake_throughput_and_latencies PASSED
tests/test_performance_load.py::test_concurrent_queue_polling_index_efficiency PASSED
tests/test_performance_load.py::test_concurrent_websocket_broadcast PASSED
tests/test_runtime_smoke.py::test_health_endpoint PASSED
tests/test_runtime_smoke.py::test_auth_login_and_lockout PASSED
tests/test_runtime_smoke.py::test_jwt_refresh_rotation PASSED
tests/test_runtime_smoke.py::test_bilingual_encounter_and_sse_streaming PASSED
tests/test_runtime_smoke.py::test_websocket_auth_and_tenant_isolation PASSED
tests/test_runtime_smoke.py::test_hitl_workflow_and_audit_chain PASSED
tests/test_runtime_smoke.py::test_fhir_r4_structural_validation PASSED
tests/test_runtime_smoke.py::test_degraded_mode_toggle_and_offline_floor PASSED
tests/test_safety_and_correctness.py::test_negex_english_negation_phrases PASSED
tests/test_safety_and_correctness.py::test_negex_double_negation_guards PASSED
tests/test_safety_and_correctness.py::test_negex_tamil_negation_and_affirmation PASSED
tests/test_safety_and_correctness.py::test_mixed_english_tamil_handling PASSED
tests/test_safety_and_correctness.py::test_prompt_injection_safety_floor PASSED
tests/test_safety_and_correctness.py::test_extreme_and_garbage_narratives PASSED
tests/test_safety_and_correctness.py::test_pediatric_vital_danger_boundaries PASSED
tests/test_safety_and_correctness.py::test_geriatric_vital_danger_boundaries PASSED
tests/test_safety_and_correctness.py::test_cardiac_arrest_vitals_esi_1 PASSED
tests/test_safety_and_correctness.py::test_cross_tenant_strict_isolation PASSED
tests/test_safety_and_correctness.py::test_audit_chain_tamper_delete_reorder_detection PASSED

============================= 39 passed in 10.15s =============================
```

---

## Quickstart Guide

### Option 1: 1-Command Windows Startup (Recommended)
Double-click `start_dev.bat` or run in PowerShell:
```powershell
.\start_dev.ps1
```
This automatically verifies Python 3.11+ and Node.js environments, seeds default `.env` credentials, and launches both the FastAPI backend (`:8000`) and Next.js frontend (`:3000`) in synchronized windows.

### Option 2: Full Docker Compose (Containerized Setup)
```bash
cd triageflow/infra
docker-compose up --build
```
- Frontend UI: `http://localhost:3000`
- FastAPI Backend: `http://localhost:8000`
- API Docs (Swagger): `http://localhost:8000/docs`
- PostgreSQL: `localhost:5432`
- Redis: `localhost:6379`

### Option 3: Manual Step-by-Step Setup
1. **Virtual Environment & Dependencies**:
```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -e packages/triage_core
pip install -r apps/api/requirements.txt
```
2. **Start Backend**:
```bash
$env:PYTHONPATH=".;packages/triage_core;apps/api"
python -m uvicorn apps.api.src.main:app --port 8000 --reload
```
3. **Start Frontend**:
```bash
cd apps/web
npm install
npm run dev
```

### Option 4: Clinical Benchmark Gate Evaluation
```bash
$env:PYTHONPATH=".;packages/triage_core;apps/api"
python eval/evaluate_benchmarks.py
```

### Pre-Seeded Demo Accounts
- **Triage Nurse**: `nurse@triageflow.io` / `Nurse@1234` (Intake & Queue Access)
- **Attending Doctor**: `doctor@triageflow.io` / `Doctor@1234` (HITL Review, Override, Escalate)
- **Facility Admin**: `admin@triageflow.io` / `Admin@1234` (Audit Ledger Verification & Ops)
