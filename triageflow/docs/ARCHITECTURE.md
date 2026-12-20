# TriageFlow System Architecture & Design Specification

## Executive Summary
TriageFlow is a production-grade, full-stack clinical triage decision-support platform designed for emergency department and urgent care environments. It provides AI-assisted triage acuity classification based on the Emergency Severity Index (ESI v4), deterministic clinical safety floors, real-time node-by-node execution streaming, and human-in-the-loop (HITL) oversight with tamper-evident audit logging.

> **CRITICAL MEDICAL DISCLAIMER**: TriageFlow is a clinical decision-support and workflow optimization tool. It does NOT provide definitive medical diagnoses, prescribe treatments, or replace qualified physician or triage nurse clinical judgment. All suggested ESI priority scores and handoff recommendations must be verified by licensed healthcare practitioners.

---

## Monorepo Layout
```
triageflow/
├── apps/
│   ├── web/                     # Next.js 14 App Router, TypeScript, Tailwind CSS, Zustand
│   │   ├── src/
│   │   │   ├── app/             # Route handlers and layout components
│   │   │   ├── components/      # UI components (Intake, Queue, HITL, Analytics)
│   │   │   ├── lib/             # API client, utilities, bilingual dictionary
│   │   │   └── store/           # Zustand stores (Auth, Triage, Live Queue)
│   │   ├── package.json
│   │   └── tsconfig.json
│   └── api/                     # FastAPI async backend service
│       ├── alembic/             # Database migrations
│       ├── src/
│       │   ├── api/             # REST & SSE routers (v1: auth, patients, encounters, triage, audit)
│       │   ├── core/            # Config, security, database, logging, errors, telemetry
│       │   ├── models/          # SQLAlchemy 2.0 Declarative Models
│       │   ├── repositories/    # Data access layer with tenant isolation
│       │   ├── schemas/         # Pydantic v2 validation schemas
│       │   ├── services/        # Business logic services (Auth, Patient, Triage, Audit)
│       │   ├── worker.py        # ARQ Redis background worker
│       │   └── main.py          # FastAPI application entrypoint
│       └── requirements.txt
├── packages/
│   └── triage_core/             # Framework-agnostic clinical decision pipeline
│       ├── triage_core/
│       │   ├── nodes/           # Intake, Risk, Safety, SBAR execution nodes
│       │   ├── memory/          # Semantic cache and vector abstractions
│       │   ├── rules.py         # NegEx resolution, pediatric vitals, safety floors
│       │   ├── pipeline.py      # TriagePipeline runner with async event generator
│       │   ├── schemas.py       # Pydantic clinical models
│       │   └── sbar.py          # SBAR handoff note & HL7 FHIR R4 Bundle generator
│       ├── tests/               # PyTest test suite
│       └── pyproject.toml
├── infra/                       # Docker Compose, Prometheus, Grafana, k6
├── docs/                        # ADRs, API specifications, and interview guide
└── .env.example
```

---

## Core Technical Decisions

### 1. "Escalate-Never-Downgrade" Invariant
To guarantee patient safety, the consensus algorithm enforces:
$$\text{FinalRisk} = \max(\text{InfermedicaRisk}, \text{LLMRisk}, \text{DeterministicRuleFloor})$$
Where severity order is: $\text{EMERGENCY} (3) > \text{URGENT} (2) > \text{ROUTINE} (1)$. An LLM or external API can never downgrade a patient whom deterministic vitals or red-flag keywords place in an emergency category.

### 2. Multi-Tier Fault Tolerance
The system operates across three tiers with automated degradation:
- **Tier 1 (High Acuity External)**: Infermedica Clinical API / Pinecone semantic cache.
- **Tier 2 (Internal LLM Reasoning)**: Groq (Llama-3.3-70b-versatile) with chain-of-thought clinical rationale.
- **Tier 3 (Deterministic Safety Floor)**: ESI v4 rules engine, windowed NegEx negation parser, and age-stratified pediatric physiological bounds. Operates 100% offline with zero external dependencies.

### 3. Asynchronous Job Processing (ARQ + Redis)
Intake submissions return immediate HTTP 202 status codes with a job identifier. The ARQ worker executes the 7-node pipeline asynchronously, publishing node traversal events to Redis Pub/Sub channels which are streamed live to the triage nurse via Server-Sent Events (SSE).

### 4. Multi-Tenant Architecture & Data Isolation
Every hospital or clinic is modeled as an isolated tenant. The tenant context is extracted from authenticated JWT tokens and strictly enforced at the repository layer. All PII fields (Patient Name, National ID/MRN, Contact Numbers) are encrypted at rest using AES-128-CBC + HMAC-SHA256 authenticated encryption (Fernet).

### 5. Tamper-Evident SHA-256 Audit Trail
Every clinical action (triage proposal, clinician approval, override, escalation) is recorded in an append-only audit ledger where:
$$\text{Hash}_n = \text{SHA-256}(\text{Hash}_{n-1} \,\|\, \text{Payload}_n \,\|\, \text{Timestamp}_n)$$
A public verification endpoint validates the cryptographic integrity of the encounter history.
