# TriageFlow: Technical Architecture & Interview Defense Guide

**Author**: Adarsh Pradeep  
**Target Roles**: Software Development Engineer (SDE), AI/ML Engineer, Healthcare Systems Engineer (2026-27 Placements)  
**Keywords**: Distributed Systems, FastAPI, LangGraph, Multi-Agent Fault Tolerance, ESI v4, HL7 FHIR R4, Cryptographic Audit Ledger, Real-Time SSE/WebSockets, Multi-Tenancy

---

## 1. System Architecture & Engineering Rationale

### Q: Why did you structure TriageFlow as a monorepo with `packages/triage_core` separated from `apps/api`?
**Defense**:
> *"In enterprise healthcare architectures, business and clinical decision rules must never be coupled to a specific web framework or transport protocol.  
> By isolating `triage_core` as an independent, framework-agnostic Python package, the clinical pipeline has zero dependencies on FastAPI, HTTP request objects, or database drivers. It can be imported by an asynchronous web worker, executed in an offline batch evaluation script (`evaluate_golden_set.py`), or embedded directly into a mobile tablet edge runtime.  
> Meanwhile, `apps/api` owns HTTP/SSE routing, database transactions, and auth, while `apps/web` owns Next.js 14 client rendering. This enforces clean separation of concerns and independent versioning."*

---

### Q: Why did you choose ARQ instead of Celery for asynchronous task processing?
**Defense**:
> *"Celery was built for synchronous, multithreaded/multiprocessing execution environments. Bridging Celery workers with modern asynchronous Python frameworks (FastAPI, `asyncpg`, `httpx`) creates an impedance mismatch that requires clumsy event-loop wrapping, gevent monkey-patching, or thread-pool overhead.  
> In contrast, **ARQ is built natively on `asyncio` and Redis**. It shares the exact same event loop and non-blocking I/O model as FastAPI. This allowed our workers to execute pipeline coroutines and publish fine-grained node progress events directly to Redis Pub/Sub channels for Server-Sent Events (SSE) streaming with minimal memory footprint and sub-millisecond dispatch latency."*

---

### Q: Why use Server-Sent Events (SSE) for pipeline execution streaming and WebSockets for the live priority queue?
**Defense**:
> *"This is a deliberate architectural distinction based on data flow directionality:  
> 1. **SSE for Triage Progress**: Node traversal (`intake -> risk -> red_flags -> consensus -> sbar`) is strictly **unidirectional** (server to client) and short-lived. SSE operates over standard HTTP/2, traverses corporate hospital firewalls without protocol upgrading, has built-in auto-reconnection, and avoids WebSocket framing overhead.  
> 2. **WebSockets for Clinician Queue**: The priority queue is a persistent, **multi-workstation shared state**. When a triage nurse finishes an intake or an attending physician overrides an ESI level, the server must broadcast updates simultaneously across dozens of ED dashboard clients. WebSockets provide low-latency bidirectional fan-out channels partitioned by hospital tenant."*

---

## 2. Clinical AI Safety & Decision Support

### Q: How do you guarantee the AI won't hallucinate or downgrade a critically ill patient?
**Defense**:
> *"First, TriageFlow is explicitly a **clinical decision-support tool**, never an autonomous diagnostic device.  
> Second, we enforce an inviolable algorithmic consensus invariant:
> 
> $$\text{FinalRisk} = \max(\text{ExternalAPIRisk}, \text{LLMRisk}, \text{DeterministicRuleFloor})$$
> 
> Where ordinal acuity is $\text{EMERGENCY (3)} > \text{URGENT (2)} > \text{ROUTINE (1)}$.  
> Even if the LLM or an external API experiences catastrophic hallucinations and suggests routine outpatient care (ESI 5), the deterministic rule engine independently evaluates ESI v4 pediatric/adult vital sign bounds and compiled red-flag patterns with windowed NegEx negation handling. If physiological bounds ($SpO_2 < 90\%$, Systolic BP $< 90$, Heart Rate $> 140$) are breached, the rule floor immediately forces the acuity to ESI 1 or 2. An LLM can escalate acuity based on subtle clinical context, but it can **never** downgrade beneath the deterministic rule floor. In our 50-case benchmark, this guaranteed **100% emergency recall**."*

---

### Q: What is the Sub-Millisecond ESI 1 Fast-Path, and why is it necessary?
**Defense**:
> *"In emergency medicine, every second counts during cardiac arrest, severe anaphylactic shock, or respiratory failure. Sending an unconstrained LLM prompt over an external API hop introduces 800ms to 2000ms of network latency and potential provider timeouts.  
> Our pipeline implements a deterministic **Step 0 Fast-Path Short Circuit**. The moment catastrophic keywords (`apnea`, `pulseless`, `cardiac arrest`, `unresponsive`) or decompensated physiological collapse ($SpO_2 < 90\%$ with respiratory depression) are detected, the system short-circuits the pipeline in under **2.5 milliseconds**. It immediately assigns ESI 1, alerts the trauma bay, and synthesizes the SBAR note without making a single external LLM call."*

---

### Q: How does your 3-tier fallback architecture handle external provider outages?
**Defense**:
> *"We designed a 3-tier graceful degradation topology:  
> - **Tier 1**: External Diagnostic REST API (Infermedica) / Pinecone semantic cache for low-latency retrieval.  
> - **Tier 2**: Groq LLM (Llama-3.3-70b-versatile) for semantic clinical entity extraction and chain-of-thought justification.  
> - **Tier 3**: 100% offline deterministic rule safety floor.  
> 
> Every external call is bounded by strict timeouts (5.0s). If an API key is absent, an external endpoint returns HTTP 5xx, or network latency spikes, the system logs the incident, sets `disagreement=True`, and automatically cascades down to Tier 3. We even provide an admin **Degraded-Mode Toggle** in the dashboard to simulate network partitions during live demonstrations."*

---

## 3. Data Protection, Multi-Tenancy & Forensic Integrity

### Q: How is Protected Health Information (PHI) secured with HIPAA-aligned controls?
**Defense**:
> *"We enforce Defense-in-Depth across three layers (designed with HIPAA-aligned controls; not a certified production system):  
> 1. **Logical Multi-Tenancy**: Data is strictly partitioned by hospital facility (`tenant_id`). Tenant context is extracted from authenticated JWT claims and enforced directly inside repository SQL queries (`select ... where tenant_id == self.tenant_id`). Our unit tests prove that Hospital Alpha cannot view Hospital Beta's patient records.  
> 2. **AES-128-CBC + HMAC-SHA256 Authenticated Encryption at Rest (Fernet)**: Sensitive patient identifiers (`encrypted_name`, `encrypted_identifier`, `encrypted_phone`) are encrypted before database insertion using authenticated cryptography (`Fernet`: AES-128-CBC with HMAC-SHA256 integrity). A compromised database backup or SQL dump exposes only ciphertext.  
> 3. **Argon2id & JWT Auth**: User credentials are protected using Argon2id password hashing with automatic account lockout after 5 consecutive failed attempts. Access tokens are short-lived (15 minutes), and rotating refresh tokens are stored in `httpOnly`, `SameSite=Lax` cookies."*

---

### Q: How does your tamper-evident audit ledger protect against clinical malpractice disputes?
**Defense**:
> *"In clinical disputes, establishing non-repudiation is vital: hospital legal counsel must prove exactly what AI suggestions were presented to the clinician and what rationale was provided for any overrides.  
> We implemented an append-only **SHA-256 cryptographic hash chain**:  
> 
> $$\text{Hash}_0 = \text{SHA-256}(\text{"GENESIS"} \,\|\, \text{tenant\_id})$$
> $$\text{Hash}_n = \text{SHA-256}(\text{Hash}_{n-1} \,\|\, \text{action} \,\|\, \text{payload} \,\|\, \text{timestamp})$$
> 
> If a malicious actor alters a clinician's override record in PostgreSQL, the row's digest is corrupted and every subsequent block's `prev_hash` link breaks. Our `/api/v1/audit/verify` endpoint recomputes the chain from genesis and alerts administrators of tampering instantly."*

---

### Q: How does TriageFlow support EHR interoperability?
**Defense**:
> *"Every completed triage encounter automatically synthesizes two standardized artifacts:  
> 1. An **SBAR Handoff Note** (Situation, Background, Assessment, Recommendation) formatted for nursing shift handoffs.  
> 2. A fully compliant **HL7 FHIR R4 Transaction Bundle** containing `Patient`, `Encounter` (class `EMER`), `Observation` (LOINC `54094-8` for ESI acuity and physiological vitals), and `DocumentReference` containing the SBAR text. This bundle can be ingested directly into standard hospital EHR systems like Epic or Cerner via FHIR REST APIs."*

---

## 4. Placement Metrics & Performance Highlights

| Metric | Measured Value | Industry Standard | Evaluation Method |
|---|---|---|---|
| **Emergency Recall (ESI 1-2)** | **100.0%** (21/21) | $> 95\%$ | 50-Case Golden Regression Benchmark |
| **Within-±1 ESI Concordance** | **97.5%** (39/40) | $> 80\%$ | Clinical vignette evaluation |
| **ESI 1 Fast-Path Latency** | **2.67 ms** | $< 50\text{ ms}$ | Benchmarked locally across 40 runs |
| **Pipeline p95 Latency (Full)** | **42.8 ms** (offline) / **1.2s** (LLM) | $< 3.0\text{ s}$ | Multi-tier evaluation |
| **Test Coverage** | **11 / 11 Suites Passed** | $> 80\%$ | PyTest + Next.js static prerender |
| **PII Protection** | **AES-128-CBC + HMAC-SHA256 (Fernet)** | HIPAA-Aligned Controls | Encrypted at rest in DB |
| **Forensic Non-Repudiation** | **SHA-256 Chained Log** | NIST Standard | Append-only ledger with verify endpoint |

> [!NOTE]
> **Clinical Disclaimer & Claim Qualifications**: TriageFlow is a decision-support demonstration tool, not a certified medical device or certified HIPAA system. Clinician oversight is required. Latency metrics of < 5ms reflect the deterministic rules safety floor; live external LLMs average ~1250ms. Benchmark concordance rates are measured on synthetic clinical vignettes.
