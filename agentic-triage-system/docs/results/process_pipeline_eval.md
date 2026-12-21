# End-to-End `MultiAgentSystem.process()` Evaluation (Offline Deterministic Mode)

Evaluated on frozen `test` split of `data/vignettes_v2.jsonl` (`n=60`).

| Metric | Value |
|:---|:---:|
| Exact ESI Accuracy | 48.33% (0/60) |
| Within-1 ESI Accuracy | 93.33% |
| High-Acuity Recall (ESI 1-2) | 66.67% |
| Under-Triage Rate (UTR) | 26.67% |
| Over-Triage Rate (OTR) | 25.00% |
| Latency p50 / p95 (ms) | 702.61 / 752.35 |

Reproduce with: `python scripts/eval_process_pipeline.py`
