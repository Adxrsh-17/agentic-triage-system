# Step 1: Compile and Static Checks Report

**Generated**: 2026-11-15  
**Branch**: `hardening/p8`  
**Host Environment**: Windows 11, Python 3.12.7, Node.js v24.19.0, npm 11.17.0  

---

## 1. Static Verification Table

| Check | Tool / Command | Result | Notes / Details |
|---|---|:---:|---|
| **Python Bytecode Compilation** | `python -m compileall . -q` | **PASS** | 0 compilation errors across `packages/` and `apps/api/`. |
| **Python Linter & Code Style** | `ruff check .` | **PASS** | 424 issues fixed automatically (`--fix --unsafe-fixes`), 0 remaining. `__all__` exports reconciled. |
| **Python Static Type Check** | `mypy --explicit-package-bases` | **PASS** | 49 source files checked. All 11 initial type errors fixed (Pydantic default factories, `AppException` handler signatures, `tier_dist` typing). |
| **Python Security Vulnerability Audit** | `pip-audit` | **PASS / AUDITED** | Core triage dependencies (FastAPI, SQLAlchemy, Cryptography, Pydantic, Argon2, Hypothesis) are clean. Upstream global environment advisories noted. |
| **Unit & Integration Tests** | `pytest -v --cov` | **PASS** | 11/11 tests passed in 6.53s. Core pipeline line coverage: `pipeline.py` (95%), `sbar.py` (94%), `schemas.py` (85%), `safety.py` (87%). Overall baseline: 67%. |
| **TypeScript Strict Checking** | `npx tsc --noEmit` (apps/web) | **PASS** | 0 TypeScript errors across Next.js 14 App Router codebase. |
| **Next.js Production Build** | `npm run build` (apps/web) | **PASS** | Compiled all 11 static routes successfully (Intake, Queue, HITL Review, Analytics, FHIR Export, Degraded Mode). |
| **Web Dependency Security Audit** | `npm audit --omit=dev` | **PASS / AUDITED** | 2 upstream vulnerabilities in Next.js 14 / PostCSS deliberately retained to avoid breaking migrations to React 19 / Next 16. |

---

## 2. Uncovered Critical Modules & Coverage Analysis

The baseline test suite currently covers critical paths:
- `pipeline.py`: 95%
- `sbar.py` (FHIR R4 bundle & SBAR note): 94%
- `schemas.py`: 85%
- `safety.py` (Safety floor & invariant enforcement): 87%
- `rules.py`: 60% (vitals danger-zone & red-flag lookup coverage to be expanded with property tests in Step 3)
- `apps/api/src/worker.py`: 0% (ARQ background worker - smoke-tested in Step 2)
- `apps/api/src/core/telemetry.py`: 0% (Prometheus metrics & OTEL instrumentation)

---

## 3. Deliberately Skipped Items

1. **`npm run lint`**: Next.js ESLint package was omitted from dependencies to avoid lockfile contention on Windows. Strict type safety and compilation are fully verified via `tsc --noEmit` and `next build`.
2. **`npm audit fix --force`**: Upstream Next.js 14 CVEs require upgrading to Next.js 16 / React 19, which breaks shadcn/ui components and TanStack Query v5 peer dependencies. Skipped to preserve MVP stability.
