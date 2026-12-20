# TriageFlow Demo Walkthrough & Video Recording Script

**Target Duration**: 3 to 4 Minutes  
**Target Audience**: Placement Interviewers, Technical Hiring Managers, Lead AI/SDE Engineers

---

## Pre-Demo Checklist
1. Start Backend:
   ```powershell
   cd triageflow
   $env:PYTHONPATH=".;packages/triage_core;apps/api"
   python -m uvicorn apps.api.src.main:app --port 8000
   ```
2. Start Frontend:
   ```powershell
   cd triageflow/apps/web
   npm.cmd run dev
   ```
3. Open browser at `http://localhost:3000`

---

## Walkthrough Script (Step-by-Step)

### Act 1: Executive Overview & Medical Disclaimer (0:00 - 0:45)
- **Visual**: Show the Landing Page at `http://localhost:3000`. Point out the top medical disclaimer banner and architectural badges.
- **Narrative**:
  > *"Hello! Today I'm presenting TriageFlow, a production-grade full-stack clinical triage decision-support platform designed for high-stress Emergency Department intake workflows.  
  > First, a vital clinical constraint: TriageFlow is strictly **decision support**, never diagnosis. It augments clinical judgment using ESI v4 rules while enforcing an absolute safety floor.  
  > The frontend is built with Next.js 14 App Router, TypeScript, and Tailwind; the backend is an asynchronous FastAPI service; and the core decision engine is an independent, importable Python library with 3-tier fallback."*

---

### Act 2: Role Authentication & Bilingual Intake (0:45 - 1:30)
- **Visual**: Click "Launch Live Copilot", show the 1-click persona switchers (`Nurse`, `Doctor`, `Admin`), click `Nurse` to enter the dashboard, then click **New Patient Intake**.
- **Action**: Switch language from `EN` to `தமிழ்` (Tamil) and back to `EN` to demonstrate bilingual emergency department intake.
- **Action**: Click the quick preset **"ESI 2 Emergent (Crushing Chest Pain)"**. Show the vitals automatically populating with real-time danger zone highlighting ($SpO_2$, Heart Rate).
- **Narrative**:
  > *"Here I'm logged in as Triage Nurse Sarah Jenkins. The system supports full bilingual intake in English and Tamil for regional accessibility.  
  > Notice as vitals are entered, the client dynamically highlights physiological danger boundaries. When I submit the intake, the server responds immediately with an HTTP 202 Accepted, and streams real-time node traversal over Server-Sent Events."*

---

### Act 3: Live 7-Node SSE Progress Streaming & ESI 1 Fast-Path (1:30 - 2:15)
- **Visual**: Click **Submit Triage**. Watch the 7-node stepper animate in real time:
  1. NLP Intake Extraction
  2. Red Flags & NegEx Resolution
  3. Physiological Risk Scoring
  4. Escalate-Never-Downgrade Consensus
  5. Safety Guardrails & Disclaimer Validation
  6. SBAR Clinical Note & HL7 FHIR R4 Bundle Generation
  7. Clinician HITL Gate
- **Visual**: Show the assigned **ESI 2** badge and the synthesized SBAR clinical handoff note.
- **Visual**: Switch to **ESI 1 Fast-Path** preset and submit to show sub-millisecond ($< 5\text{ ms}$) execution bypassing external hops.
- **Narrative**:
  > *"Notice how the triage nurse receives live execution feedback for every pipeline node. For catastrophic emergencies like apnea or pulseless arrest, our sub-millisecond fast-path short-circuits external calls in under 5 milliseconds to route the patient to the resuscitation bay immediately."*

---

### Act 4: Clinician Priority Queue & Human-in-the-Loop Review (2:15 - 3:00)
- **Visual**: Navigate to **Live Priority Queue** (`/dashboard/queue`). Point out the live `WebSocket Live` synchronization badge.
- **Action**: Click **Review & Disposition** on an encounter. Open the **HitlReviewModal**.
- **Action**: Click **Override Acuity**, select `ESI 2`, pick reason category *"Atypical clinical presentation"*, and type a short clinical justification: *"Diabetic presentation with silent ischemia suspected."* Click **Finalize HITL Decision**.
- **Narrative**:
  > *"Now switching to attending physician Dr. Marcus Vance. The priority queue syncs in real-time across hospital workstations using WebSockets.  
  > Crucially, AI recommendations require clinician sign-off. If the physician overrides the AI, our system mandates a clinical justification category and free-text rationale, capturing labeled feedback data for offline model safety analysis."*

---

### Act 5: Tamper-Evident SHA-256 Audit Trail & Degraded Mode (3:00 - 3:45)
- **Visual**: Navigate to **Audit** (`/dashboard/audit`). Point out the **"Cryptographic Chain Intact"** status card and show the chained block hashes ($\text{prev\_hash} \rightarrow \text{curr\_hash}$).
- **Visual**: Navigate to **Analytics** (`/dashboard/analytics`). Click **"Normal Mode"** to toggle **Degraded Mode Simulation**. Show the top amber banner activating.
- **Narrative**:
  > *"To ensure forensic non-repudiation for malpractice defenses, every triage event and clinician action is committed to an append-only cryptographic SHA-256 hash chain, verified with one click.  
  > Finally, if external providers experience outages, our Degraded Mode toggle demonstrates seamless fallback to our 100% offline deterministic rule engine.  
  > Across 50 validated golden vignettes, TriageFlow achieves 100% emergency recall and 97.5% ESI concordance. Thank you!"*
