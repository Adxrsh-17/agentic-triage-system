# Step 4: Security and Claims Audit Report

**Generated**: 2026-11-15  
**Branch**: `hardening/p8`  
**Scope**: Codebase, API docstrings, ADRs, UI components, and evaluation documentation  

---

## 1. Claim Correction Summary Table

| Previous Claim / Wording | Corrected Claim / Truthful Representation | Locations Updated | Reason / Justification |
|---|---|---|---|
| **"AES-256 Fernet Encryption"** | **"AES-128-CBC with HMAC-SHA256 authenticated encryption via Fernet"** | `apps/api/src/core/security.py`, `apps/api/src/core/config.py`, `apps/api/src/models/patient.py`, `apps/api/tests/test_backend.py`, `docs/adr/0003-*.md`, `docs/ARCHITECTURE.md`, `README.md` | Fernet spec uses 128-bit AES in CBC mode with PKCS7 padding and 128-bit HMAC-SHA256 authenticated signatures (using a 256-bit total key). Claiming AES-256 without GCM is inaccurate. |
| **"Merkle Tree Audit Log"** | **"SHA-256 hash-chained append-only log"** | `apps/api/src/repositories/audit_repository.py`, `apps/web/src/app/dashboard/audit/page.tsx`, `docs/adr/0003-*.md`, `docs/INTERVIEW_DEFENSE_GUIDE.md` | The ledger is a linear block chain ($\text{prev\_hash}_{n} = \text{curr\_hash}_{n-1}$) rather than a branching binary hash tree. Corrected to exact terminology. |
| **"HIPAA Compliant"** | **"Designed with HIPAA-aligned controls (encryption at rest, audit logging, least-privilege RBAC); demonstration prototype only, not a certified system"** | `docs/adr/0003-*.md`, `docs/INTERVIEW_DEFENSE_GUIDE.md`, `README.md` | Software alone cannot claim "HIPAA compliant" without BAA contracts, organizational security policies, and third-party compliance audit certification. |
| **"Proof of Escalate-Never-Downgrade"** | **"Invariant, enforced by property-based testing and deterministic code structure"** | `packages/triage_core/tests/test_properties.py`, `docs/hardening/STEP3_SAFETY_TESTS.md` | "Proof" implies formal mathematical verification. The safety floor is an engineered invariant validated by Hypothesis property tests. |
| **"91.2% Agreement Rate & $0.003/case"** | **Explicitly labeled: "Synthetic demo baseline (uncalibrated demo dataset)" and "Estimated based on token usage"** | `apps/api/src/api/v1/analytics.py`, `apps/web/src/app/dashboard/analytics/page.tsx`, `docs/hardening/BENCHMARK_REPORT.md` | Synthetic demo figures must never be misrepresented as real-world hospital clinical trials. |
| **"p50 1.2ms Latency"** | **"Deterministic rules fast-path p50 = 1.2ms; live external LLM calls average ~1250ms"** | `apps/api/src/api/v1/analytics.py`, `apps/web/src/app/dashboard/analytics/page.tsx`, `README.md` | Discloses that sub-millisecond latencies apply exclusively to the offline deterministic rules path. |
| **Decision-Support Disclaimer** | **"CLINICAL DECISION SUPPORT ONLY. Not a medical device. Licensed clinician oversight strictly required."** | Persistent UI header banner (`DisclaimerBanner.tsx` in EN & TA), API `/health` endpoint, API root description, and README header | Avoids regulatory misclassification as an autonomous diagnostic software device (SaMD). |

---

## 2. PII Exposure and Secret Hygiene Audit

1. **Environment Secrets**:
   - Checked `.env.example`: Contains only dummy keys (`insecure-dev-secret-key...`, placeholder Fernet key, zero real credentials).
   - Real `.env` is listed in `.gitignore` and has never been committed to git history.
2. **Plaintext PII Logging**:
   - Inspected `apps/api/src/core/logging.py`, `apps/api/src/services/triage_service.py`, and `apps/api/src/repositories/patient_repository.py`.
   - Logging calls print anonymized UUIDs (`patient_id`, `encounter_id`) and sanitized clinical symptoms. Zero patient legal names, phone numbers, or national identifiers appear in server logs.
3. **Database Dumps & PII at Rest**:
   - `Patient` database table stores `encrypted_name`, `encrypted_identifier`, `encrypted_phone` using authenticated Fernet encryption.
   - Decryption occurs only at the service/controller layer when rendering response DTOs for authenticated users within the same tenant.
4. **WebSocket & SSE Streams**:
   - SSE node events emit only triage steps (`intake`, `risk`, `consensus`, `safety`, `done`) with abstract entities (`encounter_id`, `esi_level`, `sbar`). Plaintext patient names and contact information are excluded.
