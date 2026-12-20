# FIXES.md — Follow-up fixes for Smart Triage AI

> **How to use:** Put this file in the repo root and tell the coding agent:
> *"Read FIXES.md fully and execute every fix in order. Commit after each fix with message `fix-N: ...`. Never fabricate numbers. Report anything you could not do."*

This follows `IMPROVEMENT_PLAN.md` (all 6 phases done). These fixes close the gaps found in review.

## Ground rules (unchanged, plus new)

- Never invent or hand-edit metrics. Every number in README/docs must come from a script run.
- App and tests must still work with **no API keys**.
- Safety invariant stays: final risk is never below the rule-based floor.
- **Test-split discipline (new):** tune only on `dev`. The `test` split is frozen. Do not read test failures to change rules.
- Say "prototype" / "educational". Never "production-grade", "clinical decision support workstation", or imply HIPAA compliance.

---

## Fix 1 — Verify the real app uses the new hybrid code (CRITICAL)

**Problem:** `agent/multi_agent.py` is still a ~2,400-line monolith. It's unclear whether the graph Streamlit/FastAPI actually run calls `run_intake` and `run_hybrid_risk`, or whether those only run inside `eval/run_eval.py` and tests.

**Do:**
1. Trace the call path: `app.py` / `api.py` → graph → each node. Write the result as a short call-graph in `docs/audit.md` (new section "Verified runtime path").
2. If the live graph's Intake/Risk/Safety nodes do **not** call `agent/nodes/*`, rewire them so they do. No duplicate logic between eval and app: both must go through the same functions.
3. Add `tests/test_runtime_wiring.py`:
   - Monkeypatch `agent.nodes.risk.run_hybrid_risk` with a sentinel and assert the compiled graph calls it for a sample input.
   - Same for `run_intake` and `validate_safety_output`.
4. Add a `mode` config (`rules` | `llm` | `hybrid`) read from env `TRIAGE_MODE` (default `hybrid`, auto-degrading to `rules` if no key). Eval and app must use the same switch.
5. Optional, only if low-risk: split `multi_agent.py` into `agent/graph.py`, `agent/state.py` and keep node logic in `agent/nodes/`. Do this in small steps, with tests passing after each step. If it risks breakage, skip and list it in the final report instead.

**Done when:** a test proves the live graph invokes the hybrid risk function, and `grep -rn "run_hybrid_risk" app.py agent/` shows it wired into the graph.

---

## Fix 2 — Remove unsourced and trivial claims from README/docs

**Problem:** The results table includes a "Target Clinical Benchmark" column with "55%–65% (Human Nurse Baseline)" that has no citation, plus trivial rows (100% emergency precision, 0% disagreement in rules mode) that make results look better than they are.

**Do:**
1. Delete the "Target Clinical Benchmark" column everywhere (README, `eval/results/summary.md` template, docs).
2. Do not cite any external benchmark unless you add the exact source (paper/URL) next to it. If no source, remove the claim.
3. Remove the "Disagreement Rate" row when mode is `rules` (it is trivially 0). Show it only for `hybrid`.
4. Replace overclaiming wording across README, CHANGELOG, docs, `app.py` titles, and the repo description:
   - "production-grade" → "prototype"
   - "Clinical Decision Support Workstation" → "Triage assistant prototype"
   - "HIPAA de-identification pipelines" → "if productionized, would require de-identification, consent, encryption and audit logging (not implemented here)"
   - "Clinical safety framework" → "Safety notes and limitations"
5. Run `grep -rniE "production-grade|workstation|hipaa|clinically validated|nurse baseline" .` and fix every hit.

**Done when:** that grep returns only intentional, correctly-hedged mentions.

---

## Fix 3 — Report uncertainty and sample sizes honestly

**Problem:** Test split has n=60 (about 12 urgent cases). Per-class percentages look more precise than they are.

**Do:**
1. In `eval/run_eval.py`, for every per-class recall/precision, compute and print the **count** (e.g. `5/8`) and a **95% Wilson confidence interval** (use `statsmodels.stats.proportion.proportion_confint(method="wilson")` or implement directly; add to `requirements-dev.txt`).
2. Update `summary.md` generation so the table shows `value (k/n) [CI low–high]` for recall metrics and states `n` for the split.
3. Add a one-paragraph "How to read these numbers" note to `eval/README.md`: small n, wide CIs, synthetic data, results are indicative not conclusive.
4. Add a bootstrap (1000 resamples, fixed seed) CI for macro-F1.
5. Add a test that the CI function matches a known value (e.g. 5/8 → roughly [0.31, 0.86]).

**Done when:** `summary.md` shows counts and CIs for all recall figures.

---

## Fix 4 — Protect the frozen test split and add a fresh holdout

**Problem:** The error analysis was written from test-split failures. Tuning rules on them would contaminate the benchmark.

**Do:**
1. Add `eval/SPLIT_POLICY.md`: dev = tune freely; test = frozen, run at most once per milestone; holdout = never looked at until final.
2. Add `eval/holdout_cases.jsonl` with **at least 30 new hand-written cases** (not derived from existing vignettes), balanced across routine/urgent/emergency, including negation, vague wording, Indian-English/code-mixed phrasing, and chronic-condition context. Add `"split": "holdout"`.
   - Mark clearly as **author-written, not clinically validated**. Do not copy labels from an LLM without review; add a `"reviewed": false` field that the human must flip to `true` after checking each label.
3. In `run_eval.py`, add `--split holdout` and a guard: running `--split test` or `--split holdout` prints a warning reminding that these are frozen, and appends a line to `eval/results/run_log.jsonl` (timestamp, mode, split, git commit) so reuse is visible.
4. Move `docs/error_analysis.md` content that cites **test** failures into a clearly labeled section, and add an equivalent **dev**-based error analysis. Any rule change from now on must cite dev cases only.

**Done when:** holdout file exists with ≥30 cases, split policy is documented, and run log is written on each frozen-split run.

---

## Fix 5 — Improve the weakest metric: urgent-class and emergency recall (dev only)

**Problem (rules-only, test split):** emergency recall 62.5%, under-triage 28.3%, urgent recall 33.3%. The rules rarely output "urgent".

**Do (use `--split dev` only):**
1. Run `python -m eval.run_eval --mode rules --split dev` and list misclassified cases by category.
2. Add an explicit **urgent tier** to `agent/rules.py`: moderate red flags (e.g. persistent fever > 3 days, moderate pain with comorbidity, age < 2 or > 65 with infection signs, abnormal-but-not-critical vitals) → `urgent`. Keep rules in a data structure (YAML/dict), not nested ifs.
3. Add vital-sign-based escalation using the vitals already in the dataset (SpO2, HR, RR, SBP, temperature), age-adjusted. Document thresholds with a source in comments (cite the standard used, e.g. ESI v4 danger-zone vitals) or mark as "heuristic".
4. Add `tests/test_rules_urgent.py` covering each new rule and one negation case per rule.
5. Re-run on dev, and record before/after in `docs/error_analysis.md` (dev section): which rule fixed which cases, and any new over-triage introduced.
6. State the trade-off explicitly in README: higher recall costs more over-triage.
7. Do **not** run on test to check progress. Run test once at the end of this fix and log it.

**Done when:** dev emergency recall and urgent recall improve with before/after numbers documented, and no safety invariant test fails.

---

## Fix 6 — Run LLM and hybrid evaluation (needs the user's API key)

**Problem:** Hybrid mode is the project's main claim and has no measured results.

**Do:**
1. If `GROQ_API_KEY` is set, run in this order:
   ```
   python -m eval.run_eval --mode llm    --split dev
   python -m eval.run_eval --mode hybrid --split dev
   python -m eval.run_eval --mode rules  --split dev
   ```
   Then once each on `test` (log it), and once each on `holdout` when its labels are reviewed.
2. If the key is **not** set, do not fake anything. Leave the LLM/hybrid columns as "Not yet evaluated (needs GROQ_API_KEY)" and add a clear section in the final report with the exact commands for the user to run.
3. Produce one comparison table (rules vs llm vs hybrid) with counts, CIs, under-triage, over-triage, latency p50/p95 and disagreement rate (hybrid only). Save to `eval/results/summary.md` and copy into README.
4. Add `docs/llm_vs_rules.md` with 5–8 concrete cases where (a) LLM caught what rules missed, (b) rules caught what LLM missed, (c) they disagreed. Use real outputs from the run logs.
5. Record the model name, temperature, date and git commit in every results file.

**Done when:** README table has three populated columns with real numbers, or an explicit "not yet evaluated" note plus run instructions.

---

## Fix 6b — Make LLM runs reproducible and cheap

- Cache LLM responses to `eval/results/llm_cache.jsonl` keyed by hash of (model, prompt, case id) so reruns are deterministic and don't burn quota.
- Add `--no-cache` flag.
- Handle rate limits (HTTP 429) with backoff; never crash the whole run, and count failures as `llm_failed` and report the number (fallback-to-rules cases must be visible in the metrics).

---

## Fix 7 — Security and history hygiene

**Do:**
1. Run and capture the output (do not just check last 10 commits):
   ```
   git log -p --all | grep -nE "gsk_|pcsk_|api[_-]?key|secret|token" 
   ```
2. Check that `docs/triage_encounters_log.jsonl` (committed in phase 5, removed in phase 6) contains no real personal data. If it does, or if any real key ever appeared in history, report it prominently and give the user the exact steps: rotate the key and purge with `git filter-repo`. Do not force-push on your own.
3. Ensure `.gitignore` covers: `.env`, `*.jsonl` logs under `docs/` and runtime log paths, `__pycache__`, `.pytest_cache`, `eval/results/llm_cache.jsonl` (optional), model caches.
4. Add `detect-secrets` or `gitleaks` to CI (a simple gitleaks action step is fine).
5. Make sure the audit logger never writes raw patient free-text to a tracked path, and document where logs go.

**Done when:** a scan result is pasted into the final report, and CI includes a secret-scan step.

---

## Fix 8 — Scope control: explain or trim extras

**Problem:** The repo also contains `api.py` (FastAPI), an audit logger, Infermedica integration and more, and every one of them is something an interviewer can ask about.

**Do:**
1. Add `docs/components.md`: one short paragraph per component (what it does, why it exists, what's incomplete). Be honest about anything that is a stub.
2. If Infermedica or any external service is not actually exercised by tests or the default path, mark it "optional / experimental" in README, or remove it if unused.
3. Make sure `api.py` has at least a basic test that passes offline, and README says it is a demo wrapper.

---

## Fix 9 — Demo and presentation

**Do:**
1. Add `assets/` screenshots (the agent cannot record a GIF; list this as a manual step) and reference them in README. If no screenshots exist yet, put a clearly marked placeholder and list as manual TODO.
2. Add a "Quick demo" section with the two example inputs and the exact expected outputs (copied from a real run).
3. Add a 60-second "Project in brief" block at the very top of the README: problem, approach (hybrid with safety floor), key result (real numbers only), honest limitation.
4. Add `docs/interview_notes.md` with answers to these questions grounded in the real repo and results (no generic text):
   - Why hybrid instead of LLM-only or rules-only?
   - How do you prevent dangerous false negatives?
   - What did memory change, with a concrete test case?
   - What are the dataset weaknesses?
   - What failed in your first evaluation and what did you change?
   - What would you do with real data?

---

## Final checklist

- [ ] Live app/API proven (by test) to use the hybrid nodes
- [ ] Unsourced benchmark column and overclaiming wording removed (grep clean)
- [ ] Recall metrics show counts and 95% CIs; n stated everywhere
- [ ] Split policy documented; ≥30-case holdout added; frozen-split runs are logged
- [ ] Urgent tier + vital-sign rules added using dev only; before/after documented
- [ ] LLM and hybrid evaluated with real numbers, or clearly marked pending with run commands
- [ ] Full git-history secret scan pasted; CI has a secret-scan step
- [ ] `docs/components.md` written; optional integrations labeled honestly
- [ ] README top block, quick demo and interview notes added
- [ ] `ruff check .` and `pytest -q` pass offline with no keys; CI green

## Final report format (agent must output)

1. Per fix: files changed, commit hash, one-line outcome
2. Exact commands to reproduce tests and every evaluation
3. Final results table, real numbers only, with n and CIs
4. Items skipped or blocked and why (for example, no API key)
5. Manual steps left for the user: review holdout labels (`reviewed: true`), supply `GROQ_API_KEY`, set GitHub topics, record demo GIF, deploy demo, rotate keys if the history scan found anything
