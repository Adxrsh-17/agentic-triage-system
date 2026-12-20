"""Shared security controls for MCP servers.

Provides:
- Scoped bearer token verification (least-privilege per server)
- Untrusted text wrapping to defend against prompt injection through tool outputs
- Secret redaction for logs and error payloads
"""

from __future__ import annotations

import hmac
import re
from typing import Optional, Set

# Least-privilege scopes referenced in MCP_PLAN.md
VALID_SCOPES: Set[str] = {
    "rules:read",
    "audit:append",
    "audit:read",
    "handoff:write",
    "memory:read",
    "memory:write",
    "context:read",
}

_SECRET_PATTERNS = (
    re.compile(r"\bgsk_[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\bpcsk_[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"(?i)(api[_-]?key|secret|token)\s*[:=]\s*['\"]?([^\s'\"]{8,})['\"]?"),
)

_CLOSE_TAG_RE = re.compile(r"</\s*untrusted_clinical_data\s*>", re.IGNORECASE)


def redact_secrets(text: str) -> str:
    """Mask known API key formats and secret assignments before logging or returning."""
    if not text:
        return ""
    sanitized = text
    for pat in _SECRET_PATTERNS[:3]:
        sanitized = pat.sub("[REDACTED_SECRET]", sanitized)
    sanitized = _SECRET_PATTERNS[3].sub(r"\1=[REDACTED]", sanitized)
    return sanitized


def wrap_untrusted_data(text: str, source: str = "external") -> str:
    """Wrap untrusted free text or external tool payloads in explicit delimiters.

    Neutralizes embedded closing tags so adversarial content cannot escape the
    untrusted data block when passed to an LLM.
    """
    safe_source = re.sub(r"[^a-zA-Z0-9_-]", "", source)[:32] or "external"
    neutralized = _CLOSE_TAG_RE.sub("[/untrusted_clinical_data_escaped]", text or "")
    return f'<untrusted_clinical_data source="{safe_source}">\n{neutralized}\n</untrusted_clinical_data>'


def verify_scoped_token(
    presented_token: Optional[str],
    expected_token: Optional[str],
    required_scope: str,
    granted_scopes: Optional[Set[str]] = None,
) -> bool:
    """Constant-time verification of a scoped token for Streamable HTTP servers.

    If `expected_token` is unset (stdio local dev mode), callers must explicitly
    allow unauthenticated local stdio; HTTP deployments must always set a token.
    """
    if required_scope not in VALID_SCOPES:
        return False
    if not expected_token or not presented_token:
        return False
    if not hmac.compare_digest(presented_token.strip(), expected_token.strip()):
        return False
    if granted_scopes is not None and required_scope not in granted_scopes:
        return False
    return True
