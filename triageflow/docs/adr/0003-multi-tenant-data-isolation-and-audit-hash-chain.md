# ADR 0003: Multi-Tenant Data Isolation and Tamper-Evident Hash-Chained Audit Ledger

## Status
Accepted

## Context
Healthcare applications operating across multi-facility hospital networks require:
1. Strict logical data isolation so that clinic personnel cannot access or leak patient records across tenant boundaries (HIPAA-aligned controls; not a certified system, demonstration only).
2. Tamper-evident audit logging for forensic verification, tracking AI triage proposals, clinician reviews, and manual overrides.
3. Cryptographic protection of Protected Health Information (PHI) at rest.

## Decision
1. **Repository-Level Multi-Tenancy**: Every entity schema (`patients`, `encounters`, `users`, `audit_logs`) includes a foreign key `tenant_id`. Every repository method injects and filters by the authenticated user's `tenant_id`.
2. **AES-128-CBC + HMAC-SHA256 (Fernet) PII Encryption at Rest**: Patient identifying fields (`encrypted_name`, `encrypted_identifier`, `encrypted_phone`) are encrypted at rest using symmetric authenticated encryption (`Fernet`: AES-128-CBC with HMAC-SHA256 integrity).
3. **Cryptographic SHA-256 Hash Chain**: The `audit_logs` table forms an append-only hash chain:
   $$\text{Hash}_0 = \text{SHA-256}(\text{"GENESIS"} \,\|\, \text{tenant\_id})$$
   $$\text{Hash}_n = \text{SHA-256}(\text{Hash}_{n-1} \,\|\, \text{action} \,\|\, \text{payload} \,\|\, \text{timestamp})$$
   A dedicated verification service endpoint re-computes the entire chain sequentially and returns tamper detection alerts if any historical record is modified or deleted.

## Rationale
- Enforcing tenant checks at the repository layer prevents accidental leaks in higher-level service or router abstractions.
- Fernet encryption ensures database dumps or compromised read-replicas do not expose plain text patient identities.
- Cryptographic hash chaining provides non-repudiation for clinical malpractice defenses, proving exactly what AI recommendations were shown to the clinician and what rationale was provided for overrides.

## Consequences
- PII fields cannot be indexed with plain B-Tree equality without deterministic HMAC tokens or blinded indexing.
- Modifying audit log rows breaks the chain, ensuring immutable accountability.
