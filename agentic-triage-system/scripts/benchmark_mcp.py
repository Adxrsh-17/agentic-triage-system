"""Measure local vs MCP stdio backend overhead (p50/p95) and tool-schema size."""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agent.mcp.registry import REPO_ROOT, TriageMCPClient
from mcp_servers._shared.contracts import generate_traceparent
from mcp_servers.triage_context.server import mcp as context_mcp
from mcp_servers.triage_handoff.server import mcp as handoff_mcp
from mcp_servers.triage_rules.server import mcp as rules_mcp


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


async def benchmark_warm_stdio(complaint: str, vitals: dict, runs: int = 50) -> list[float]:
    """Measure per-call MCP stdio latency over a single warm persistent ClientSession."""
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_servers.triage_rules.server"],
        cwd=str(REPO_ROOT),
    )
    timings: list[float] = []
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            # Warm-up call
            await session.call_tool(
                "assess_acuity",
                {
                    "complaint": complaint,
                    "age": 58,
                    "vitals": vitals,
                    "traceparent": generate_traceparent(),
                },
            )
            for _ in range(runs):
                t0 = time.perf_counter()
                await session.call_tool(
                    "assess_acuity",
                    {
                        "complaint": complaint,
                        "age": 58,
                        "vitals": vitals,
                        "traceparent": generate_traceparent(),
                    },
                )
                timings.append((time.perf_counter() - t0) * 1000.0)
    return timings


def main() -> int:
    local_client = TriageMCPClient(backend="local")
    stdio_client_cold = TriageMCPClient(backend="stdio", timeout_seconds=15.0)
    complaint = "Patient has crushing chest pain radiating to left arm"
    vitals = {"hr": 110, "spo2": 94, "sbp": 130, "rr": 22}

    local_ms: list[float] = []
    for _ in range(50):
        t0 = time.perf_counter()
        local_client.assess_acuity(complaint, age=58, vitals=vitals)
        local_ms.append((time.perf_counter() - t0) * 1000.0)

    warm_stdio_ms = asyncio.run(benchmark_warm_stdio(complaint, vitals, runs=50))

    stdio_ms: list[float] = []
    for _ in range(5):
        t0 = time.perf_counter()
        stdio_client_cold.assess_acuity(complaint, age=58, vitals=vitals)
        stdio_ms.append((time.perf_counter() - t0) * 1000.0)

    # Measure schema size across the 3 MCP servers
    async def schema_stats() -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = {}
        for name, srv in [("triage-rules", rules_mcp), ("triage-handoff", handoff_mcp), ("triage-context", context_mcp)]:
            tools = await srv.list_tools()
            payload = json.dumps([t.model_dump(mode="json") for t in tools])
            out[name] = {
                "tool_count": len(tools),
                "schema_bytes": len(payload.encode("utf-8")),
                "approx_tokens": max(1, len(payload) // 4),
            }
        return out

    schemas = asyncio.run(schema_stats())

    report_path = ROOT / "docs" / "results" / "mcp_benchmark.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# MCP Overhead Benchmark (Measured)",
        "",
        "Measured on local Windows workstation with `python scripts/benchmark_mcp.py`.",
        "Note: `stdio` spawns a fresh Python subprocess per call in this single-shot client;",
        "persistent sessions amortize subprocess startup.",
        "",
        "## Latency: `assess_acuity`",
        "",
        "| Backend | Runs | p50 (ms) | p95 (ms) | Mean (ms) |",
        "|:---|:---:|:---:|:---:|:---:|",
        f"| `local` (in-process) | {len(local_ms)} | {percentile(local_ms, 50):.2f} | {percentile(local_ms, 95):.2f} | {statistics.mean(local_ms):.2f} |",
        f"| `stdio` (warm persistent session) | {len(warm_stdio_ms)} | {percentile(warm_stdio_ms, 50):.2f} | {percentile(warm_stdio_ms, 95):.2f} | {statistics.mean(warm_stdio_ms):.2f} |",
        f"| `stdio` (cold subprocess) | {len(stdio_ms)} | {percentile(stdio_ms, 50):.2f} | {percentile(stdio_ms, 95):.2f} | {statistics.mean(stdio_ms):.2f} |",
        "",
        "## Tool Schema Footprint",
        "",
        "| Server | Tools | Schema Bytes | Approx. Tokens (~chars/4) |",
        "|:---|:---:|:---:|:---:|",
    ]
    for srv_name, st in schemas.items():
        lines.append(f"| `{srv_name}` | {st['tool_count']} | {st['schema_bytes']} | {st['approx_tokens']} |")
    lines.append("")
    lines.append("Reproduce with: `python scripts/benchmark_mcp.py`")
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {report_path}")
    print("\n".join(lines[7:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
