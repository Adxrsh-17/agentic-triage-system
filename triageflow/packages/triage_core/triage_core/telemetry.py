"""Telemetry, Tracing & Langfuse Integration for TriageCore.

Provides structured trace propagation, latency instrumentation, and optional Langfuse
export for LLM prompt/generation observability.
"""

import contextlib
import logging
import os
import time
from collections.abc import Generator
from typing import Any

logger = logging.getLogger("triage_core.telemetry")

_LANGFUSE_CLIENT = None
_LANGFUSE_INITIALIZED = False


def get_langfuse_client() -> Any:
    """Lazy initialize Langfuse client if API keys are set."""
    global _LANGFUSE_CLIENT, _LANGFUSE_INITIALIZED
    if _LANGFUSE_INITIALIZED:
        return _LANGFUSE_CLIENT

    _LANGFUSE_INITIALIZED = True
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY")
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    if public_key and secret_key:
        try:
            from langfuse import Langfuse
            _LANGFUSE_CLIENT = Langfuse(public_key=public_key, secret_key=secret_key, host=host)
            logger.info("Langfuse observability initialized successfully.")
        except Exception as exc:
            logger.warning("Could not initialize Langfuse: %s", exc)
            _LANGFUSE_CLIENT = None
    return _LANGFUSE_CLIENT


@contextlib.contextmanager
def record_node_span(
    step_name: str,
    metadata: dict[str, Any] | None = None,
) -> Generator[dict[str, Any], None, None]:
    """Context manager tracking node latency and telemetry metadata."""
    span_data: dict[str, Any] = {"step": step_name, "metadata": metadata or {}}
    start_time = time.perf_counter()
    try:
        yield span_data
    finally:
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        span_data["latency_ms"] = round(elapsed_ms, 2)
        logger.debug("Executed pipeline node %s in %.2f ms", step_name, elapsed_ms)
