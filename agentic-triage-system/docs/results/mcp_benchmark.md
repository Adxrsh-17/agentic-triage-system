# MCP Overhead Benchmark (Measured)

Measured on local Windows workstation with `python scripts/benchmark_mcp.py`.
Note: `stdio` spawns a fresh Python subprocess per call in this single-shot client;
persistent sessions amortize subprocess startup.

## Latency: `assess_acuity`

| Backend | Runs | p50 (ms) | p95 (ms) | Mean (ms) |
|:---|:---:|:---:|:---:|:---:|
| `local` (in-process) | 50 | 0.90 | 1.69 | 2.35 |
| `stdio` (cold subprocess) | 5 | 7114.41 | 9797.23 | 7456.92 |

## Tool Schema Footprint

| Server | Tools | Schema Bytes | Approx. Tokens (~chars/4) |
|:---|:---:|:---:|:---:|
| `triage-rules` | 3 | 2076 | 519 |
| `triage-handoff` | 4 | 4717 | 1179 |
| `triage-context` | 3 | 1872 | 468 |

Reproduce with: `python scripts/benchmark_mcp.py`
