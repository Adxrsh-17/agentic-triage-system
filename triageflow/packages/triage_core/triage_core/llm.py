"""LLM Provider Integration for TriageCore.

Supports Groq with timeout enforcement and graceful degradation to deterministic rules.
"""

import json
import logging
import os
from typing import TypeVar

from pydantic import BaseModel

logger = logging.getLogger("triage_core.llm")

T = TypeVar("T", bound=BaseModel)


def is_llm_available() -> bool:
    """Return True if LLM provider API key is configured and not in offline mode."""
    if os.getenv("OFFLINE_MODE", "false").lower() in ("true", "1", "yes"):
        return False
    if os.getenv("DEGRADED_MODE", "false").lower() in ("true", "1", "yes"):
        return False
    if os.getenv("TRIAGE_MODE", "hybrid").lower() == "rules":
        return False
    return bool(os.getenv("GROQ_API_KEY") or os.getenv("GEMINI_API_KEY"))


def call_structured_llm[T: BaseModel](
    schema: type[T],
    user_prompt: str,
    system_prompt: str = "",
    timeout: float = 6.0,
) -> T | None:
    """Call Groq / OpenAI-compatible endpoint with JSON schema validation.

    Falls back gracefully to None if network fails, times out, or API key is absent.
    """
    if not is_llm_available():
        return None

    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        return None

    try:
        from groq import Groq

        client = Groq(api_key=groq_api_key, timeout=timeout)
        schema_json = json.dumps(schema.model_json_schema())

        system_instruction = (
            f"{system_prompt}\n"
            f"You MUST output valid JSON conforming exactly to this JSON schema:\n{schema_json}\n"
            "Do NOT include markdown formatting or backticks. Return raw JSON only."
        )

        response = client.chat.completions.create(
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            messages=[
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=1024,
        )

        raw_content = response.choices[0].message.content
        if not raw_content:
            return None
        return schema.model_validate_json(raw_content)
    except Exception as exc:
        logger.warning("LLM invocation failed (%s). Falling back gracefully to deterministic rules.", exc)
        return None
