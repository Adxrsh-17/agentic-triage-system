# MCP Overhead Benchmark (Measured)

Measured on local Windows workstation with `python scripts/benchmark_mcp.py`.
Note: `stdio` spawns a fresh Python subprocess per call in this single-shot client;
persistent sessions amortize subprocess startup.

## Latency: `assess_acuity`

| Backend | Runs | p50 (ms) | p95 (ms) | Mean (ms) |
|:---|:---:|:---:|:---:|:---:|
| `local` (in-process) | 50 | 1.73 | 2.19 | 3.58 |
| `stdio` (warm persistent session) | 50 | 4.01 | 5.58 | 4.25 |
| `stdio` (cold subprocess) | 5 | 5154.05 | 5523.90 | 5176.80 |

## Tool Schema Footprint

| Server | Tools | Schema Bytes | Approx. Tokens (~chars/4) |
|:---|:---:|:---:|:---:|
| `triage-rules` | 3 | 2076 | 519 |
| `triage-handoff` | 4 | 4717 | 1179 |
| `triage-context` | 3 | 1872 | 468 |

Reproduce with: `python scripts/benchmark_mcp.py`
