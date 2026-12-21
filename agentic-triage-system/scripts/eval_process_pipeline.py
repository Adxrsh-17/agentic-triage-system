"""End-to-end MultiAgentSystem.process() evaluation on the frozen TEST split (data/vignettes_v2.jsonl).

Unlike rules-only benchmarks that call `rule_risk()` directly, this script exercises the full
`MultiAgentSystem().process()` orchestration (intake, fast-path, MCP rules floor, HITL routing,
and SBAR/FHIR generation) offline without external LLM/API network calls.
"""

from __future__ import annotations

import json
import os
import statistics
import sys
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.multi_agent import MultiAgentSystem
from scripts.run_ablation import evaluate_predictions, load_test_vignettes


def main() -> int:
    dataset_path = ROOT / "data" / "vignettes_v2.jsonl"
    test_cases = load_test_vignettes(dataset_path)
    if not test_cases:
        raise RuntimeError(f"No test split cases found in {dataset_path}")

    # Run deterministic end-to-end process() without external network keys
    env_overrides = {
        "GROQ_API_KEY": "",
        "PINECONE_API_KEY": "",
        "INFERMEDICA_APP_ID": "",
        "INFERMEDICA_APP_KEY": "",
        "TOOL_BACKEND": "local",
    }
    y_true: list[int] = []
    y_pred: list[int] = []
    latencies_ms: list[float] = []

    with patch.dict(os.environ, env_overrides):
        agent = MultiAgentSystem()
        for idx, case in enumerate(test_cases):
            t0 = time.perf_counter()
            res = agent.process(
                user_input=case["chief_complaint"],
                user_id=f"eval_pt_{idx}",
                age=int(case.get("age", 30)),
                sex=case.get("sex", "unknown"),
                vitals=case.get("vitals") or {},
                conditions=case.get("comorbidities") or [],
            )
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            y_true.append(int(case["gold_esi"]))
            y_pred.append(int(res["esi_level"]))

    metrics = evaluate_predictions(y_true, y_pred, latencies=latencies_ms)
    p50_ms = statistics.median(latencies_ms)
    p95_ms = sorted(latencies_ms)[min(len(latencies_ms) - 1, int(0.95 * (len(latencies_ms) - 1)))]

    report_path = ROOT / "docs" / "results" / "process_pipeline_eval.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# End-to-End `MultiAgentSystem.process()` Evaluation (Offline Deterministic Mode)",
        "",
        f"Evaluated on frozen `test` split of `data/vignettes_v2.jsonl` (`n={len(test_cases)}`).",
        "",
        "| Metric | Value |",
        "|:---|:---:|",
        f"| Exact ESI Accuracy | {metrics.get('exact_accuracy_pct', 0):.2f}% ({metrics.get('exact_matches', 0)}/{len(test_cases)}) |",
        f"| Within-1 ESI Accuracy | {metrics.get('within_1_accuracy_pct', 0):.2f}% |",
        f"| High-Acuity Recall (ESI 1-2) | {metrics.get('high_acuity_recall_pct', 0):.2f}% |",
        f"| Under-Triage Rate (UTR) | {metrics.get('under_triage_rate_pct', 0):.2f}% |",
        f"| Over-Triage Rate (OTR) | {metrics.get('over_triage_rate_pct', 0):.2f}% |",
        f"| Latency p50 / p95 (ms) | {p50_ms:.2f} / {p95_ms:.2f} |",
        "",
        "Reproduce with: `python scripts/eval_process_pipeline.py`",
    ]
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"metrics": metrics, "p50_ms": round(p50_ms, 2), "p95_ms": round(p95_ms, 2)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
