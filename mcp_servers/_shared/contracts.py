"""Shared MCP error contracts and W3C traceparent helpers."""

from __future__ import annotations

import os
import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

_TRACEPARENT_RE = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")


class MCPErrorPayload(BaseModel):
    """Structured domain error contract returned across MCP server boundaries."""

    code: str = Field(..., description="Stable machine-readable error code")
    message: str = Field(..., description="Human-readable error description (secrets redacted)")
    retryable: bool = Field(False, description="Whether caller should retry with backoff")
    severity: Literal["info", "warning", "error", "critical"] = Field("error")
    fallback_action: str = Field(
        ...,
        description="Deterministic fallback directive for the host (e.g. 'fail_closed_emergency_review')",
    )


def generate_traceparent(trace_id: Optional[str] = None, sampled: bool = True) -> str:
    """Create a valid W3C traceparent header value (version 00)."""
    tid = trace_id if (trace_id and re.fullmatch(r"[0-9a-f]{32}", trace_id)) else os.urandom(16).hex()
    span_id = os.urandom(8).hex()
    flags = "01" if sampled else "00"
    return f"00-{tid}-{span_id}-{flags}"


def parse_traceparent(traceparent: Optional[str]) -> Optional[dict[str, str]]:
    """Parse a W3C traceparent header into trace_id, parent_id, and flags."""
    if not traceparent:
        return None
    m = _TRACEPARENT_RE.match(traceparent.strip())
    if not m:
        return None
    return {"trace_id": m.group(1), "parent_id": m.group(2), "flags": m.group(3)}


def extract_trace_id(meta: Optional[dict] = None) -> str:
    """Extract trace_id from MCP `_meta.traceparent` or mint a new 32-hex trace_id."""
    if isinstance(meta, dict):
        parsed = parse_traceparent(meta.get("traceparent"))
        if parsed:
            return parsed["trace_id"]
    return os.urandom(16).hex()
