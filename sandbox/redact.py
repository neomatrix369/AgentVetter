"""Redact secret-looking values from evidence text before it is stored.

Scanned third-party code can contain real credentials. Finding snippets and
scanner console output are written to Supabase, where the dashboard's anon key
can read them. The CLI masks these values only when printing, so the sandbox
masks them at write time too. The rules mirror ``cli/src/evidenceVerify.js``
(``SECRET_RULES``); keep the two lists in step.
"""

from __future__ import annotations

import re
import string
from typing import Any, Protocol

# Evidence columns that can carry raw scanned text.
EVIDENCE_FIELDS: tuple[str, ...] = ("snippet", "console_output", "detail", "message")

# One explicit whitespace set, mirrored in cli/src/evidenceVerify.js, so both sides agree on Unicode spaces.
_SECRET_WS = r"\t\n\v\f\r \x1c-\x1f\x85\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\u200b\u2060\ufeff"
_SECRET_VALUE = r"(?:\"[^\"]*\"|'[^']*'|[\"'][^\n]*|[^\"'&" + _SECRET_WS + r"]+)"


class _Substituter(Protocol):
    def sub(self, repl: str, text: str) -> str: ...


# Linear-time JWT scan (slice 79, operator decision 2026-12-03: fail closed).
# A token is "eyJ" then three runs of token characters joined by dots: header and payload need at least one, the signature may be empty.
# There is no length cap, so an oversized JWT is masked in full. A start that fails
# skips its whole character run, so each run is scanned a bounded number of times.
_JWT_CHARS = frozenset(string.ascii_letters + string.digits + "_-")


def _jwt_end(text: str, start: int) -> int:
    p = start + 3
    for seg in range(3):
        q = p
        while q < len(text) and text[q] in _JWT_CHARS:
            q += 1
        if q - p < (0 if seg == 2 else 1):
            return -1
        if seg == 2:
            return q
        if q >= len(text) or text[q] != ".":
            return -1
        p = q + 1
    return -1


def _mask_jwts(text: str, replacement: str) -> str:
    out: list[str] = []
    i = 0
    while True:
        j = text.find("eyJ", i)
        if j == -1:
            break
        end = _jwt_end(text, j)
        if end == -1:
            k = j + 3
            while k < len(text) and text[k] in _JWT_CHARS:
                k += 1
            out.append(text[i:k])
            i = k
        else:
            out.append(text[i:j])
            out.append(replacement)
            i = end
    out.append(text[i:])
    return "".join(out)


class _JwtMasker:
    def sub(self, repl: str, text: str) -> str:
        return _mask_jwts(text, repl)


_SECRET_RULES: tuple[tuple[_Substituter, str], ...] = (
    (
        re.compile(
            r"Bearer[" + _SECRET_WS + r"]+[^" + _SECRET_WS + r"]+", re.IGNORECASE | re.ASCII
        ),
        "Bearer [REDACTED]",
    ),
    (
        re.compile(
            r"(?<![A-Za-z0-9])(sk-|sk-ant-|ospy_|tsi_|dashscope)[A-Za-z0-9_-]{8,}(?![A-Za-z0-9])",
            re.IGNORECASE | re.ASCII,
        ),
        "[REDACTED_KEY]",
    ),
    (
        re.compile(
            r"api[_-]?key[\"']?[" + _SECRET_WS + r"]*[:=][" + _SECRET_WS + r"]*" + _SECRET_VALUE,
            re.IGNORECASE | re.ASCII,
        ),
        "api_key=[REDACTED]",
    ),
    (
        re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}(?![A-Za-z0-9])", re.ASCII),
        "[REDACTED_TOKEN]",
    ),
    (
        re.compile(r"github_pat_[A-Za-z0-9_]{20,}(?![A-Za-z0-9])", re.ASCII),
        "[REDACTED_TOKEN]",
    ),
    (re.compile(r"AKIA[0-9A-Z]{16}(?![A-Za-z0-9])", re.ASCII), "[REDACTED_TOKEN]"),
    (
        re.compile(
            r"(?<![A-Za-z0-9])(sk|rk)[_-](live|test)[_-][A-Za-z0-9]{8,}(?![A-Za-z0-9])",
            re.IGNORECASE | re.ASCII,
        ),
        "[REDACTED_KEY]",
    ),
    (
        re.compile(
            r"password[\"']?[" + _SECRET_WS + r"]*[:=][" + _SECRET_WS + r"]*" + _SECRET_VALUE,
            re.IGNORECASE | re.ASCII,
        ),
        "password=[REDACTED]",
    ),
    (_JwtMasker(), "[REDACTED]"),
    (
        re.compile(
            r"(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|rediss?|amqps?)(?:\+[A-Za-z0-9_]+)?://[^"
            + _SECRET_WS
            + r"'\"<>]+",
            re.IGNORECASE | re.ASCII,
        ),
        "[REDACTED]",
    ),
    (
        re.compile(
            r"(?:FlyV1["
            + _SECRET_WS
            + r"]+)?(?:fo1|fm2)_[A-Za-z0-9_-]{16,}(?![A-Za-z0-9])|cf(?:ut|at|k)_[A-Za-z0-9]{40,}(?![A-Za-z0-9])",
            re.ASCII,
        ),
        "[REDACTED]",
    ),
    (
        re.compile(
            r"(?<![A-Za-z0-9])netlify[_-]?(?:auth[_-]?)?token[\"']?["
            + _SECRET_WS
            + r"]*[:=]["
            + _SECRET_WS
            + r"]*"
            + _SECRET_VALUE,
            re.IGNORECASE | re.ASCII,
        ),
        "netlify_token=[REDACTED]",
    ),
)


def redact_secrets(text: str) -> str:
    """Return *text* with secret-looking values replaced by placeholders.

    Raises TypeError for non-string input (operator decision, 2026-12-03).
    """
    if not isinstance(text, str):
        raise TypeError(f"redact_secrets expects str, got {type(text).__name__}")
    out = text
    for pattern, replacement in _SECRET_RULES:
        out = pattern.sub(replacement, out)
    return out


def redact_row(row: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of *row* with every evidence field redacted (non-strings untouched)."""
    redacted = dict(row)
    for field in EVIDENCE_FIELDS:
        value = redacted.get(field)
        if isinstance(value, str):
            redacted[field] = redact_secrets(value)
    return redacted
