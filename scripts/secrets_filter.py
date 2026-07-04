from __future__ import annotations

"""Value-level redaction engine for agent-memory write paths.

`redact(text)` masks secret VALUES in place — secret shapes, `key=value`
assignments, and email/home-path PII — and returns the text with each match
replaced by a `[REDACTED:<kind>]` marker. It NEVER drops a record and NEVER
raises: odd, None, or non-string input degrades to a safe passthrough. This is
the shared redaction seam every persistence boundary imports.

Stdlib `re` only — no pip dependency, no redaction library.

A span-local allowlist (token budget, CSRF token, tokenizer, password reset, …)
and a placeholder guard (xxx / <…> / none / null / changeme) prevent the
assignment rule from over-redacting benign prose; both are evaluated per matched
span (not text-wide), so a benign phrase can never shield a co-located real
assignment, and the placeholder VALUE is left unchanged.

Supported floor: Python 3.9+ (see memory_store); `from __future__ import
annotations` keeps the annotations lazy on that floor.
"""

import re
from typing import Iterable

# ---------------------------------------------------------------------------
# Value-level redaction
# ---------------------------------------------------------------------------

# A secret-shaped substring is masked wherever it appears, even mid-sentence,
# so surrounding prose is preserved. Order matters: the more specific shapes
# (ctx7 before the generic sk- key, conn-string before bare words) run first.
_SHAPE_PATTERNS = (
    (re.compile(r'\bctx7sk-[A-Za-z0-9-]{8,}\b'), '[REDACTED:ctx7_key]'),
    # Stripe secret keys are sk_live_/sk_test_ (underscore) — distinct from the
    # hyphenated OpenAI sk- below, so it is matched first by its own shape.
    (re.compile(r'\bsk_(?:live|test)_[A-Za-z0-9]{16,}\b'), '[REDACTED:stripe_key]'),
    (re.compile(r'\bsk-[A-Za-z0-9_-]{12,}\b'), '[REDACTED:openai_key]'),
    # Google API key: literal AIza prefix + 35 url-safe chars.
    (re.compile(r'\bAIza[0-9A-Za-z_-]{35}\b'), '[REDACTED:google_key]'),
    (re.compile(r'\bgh[pousr]_[A-Za-z0-9]{16,}\b'), '[REDACTED:github_token]'),
    (re.compile(r'\bxox[baprs]-[A-Za-z0-9-]{8,}\b'), '[REDACTED:slack_token]'),
    (re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'), '[REDACTED:aws_akid]'),
    (re.compile(r'\bBearer\s+[A-Za-z0-9._~+/=-]+'), '[REDACTED:bearer]'),
    (re.compile(r'\bBasic\s+[A-Za-z0-9+/=]+'), '[REDACTED:basic_auth]'),
    (re.compile(r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----'),
     '[REDACTED:private_key]'),
    # JWT: three base64url segments separated by dots.
    (re.compile(r'\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+'),
     '[REDACTED:jwt]'),
)

# Connection-string password: mask only the secret between `:` and `@`,
# keeping the scheme, user, host, and path intact. The userinfo before the `:`
# is OPTIONAL ([^:/@\s]* not +) so the passwordless-user form common to Redis /
# AMQP — `redis://:password@host` — is masked too, not just `user:pass@`.
_CONN_STRING = re.compile(r'(://[^:/@\s]*:)([^@/\s]+)(@)')

# email / home-path PII: mask the identifying token, keep surrounding text.
# The email local/domain quantifiers are BOUNDED (RFC-ish max lengths) and the
# whole rule is only run when an `@` is present (see redact), so a long no-`@`
# `a.a.a…` run can no longer drive catastrophic backtracking (H-02 ReDoS).
_EMAIL = re.compile(r'\b[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,24}\b')
_PII_PATTERNS = (
    (re.compile(r'(?:/Users/|/home/|[A-Za-z]:\\Users\\)[^/\\\s]+'),
     '[REDACTED:home_path]'),
)

# key=value / key: value assignment whose KEY names a secret. The value is a
# single non-space token of >= 6 chars (the length floor that keeps `pwd=ab`
# untouched). Captures (key+separator, value) so only the value is replaced.
# The key boundary is a negative-lookbehind for an alphanumeric — NOT `\b` —
# so an underscore-joined compound key (`aws_secret_access_key`, `client_secret`)
# still matches on its trailing secret word (a `\b` fails after the `_`), while
# a mid-word run like `mytokenvalue` (preceded by an alnum) is still rejected.
# Longer compound alternatives are listed first so they win the leftmost match.
_ASSIGNMENT = re.compile(
    r'(?<![A-Za-z0-9])'
    r'((?:secret[_-]?access[_-]?key|client[_-]?secret|account[_-]?key|'
    r'password|passwd|pwd|secret|senha|api[_-]?key|access[_-]?key|token)'
    r'\s*[=:]\s*)'
    r'([^\s]{6,})',
    re.IGNORECASE,
)

# A value that is an obvious placeholder is left as-is — masking it would lose
# the signal that nothing real was stored.
_PLACEHOLDER = re.compile(
    r'^(?:x{2,}|<[^>]*>|none|null|changeme|todo|\.\.\.|\*+)$',
    re.IGNORECASE,
)

# Benign phrases that contain a secret-ish word but carry no secret value.
# Checked SPAN-LOCALLY inside `_mask_assignment`: only a matched assignment
# span that IS one of these phrases is left alone, so prose like "added a CSRF
# token" is kept WITHOUT shielding a co-located real `api_key=…` in the same
# field. (A text-global check let one benign phrase suppress every assignment.)
_ALLOWLIST = (
    'token budget',
    'csrf token',
    'tokenizer',
    'token-refresh',
    'password reset',
    'reset password',
    'access token endpoint',
)


def _mask_assignment(match: "re.Match") -> str:
    key_sep, value = match.group(1), match.group(2)
    if _PLACEHOLDER.match(value):
        return match.group(0)
    span_lowered = match.group(0).lower()
    if any(phrase in span_lowered for phrase in _ALLOWLIST):
        return match.group(0)
    return key_sep + '[REDACTED:assigned_secret]'


def redact(text) -> str:
    """Mask secret values in `text` in place; never drop, never raise.

    Returns `''` for None/empty input and the str-coerced form for any other
    non-string, so every caller gets a safe string back.
    """
    try:
        if text is None:
            return ''
        result = text if isinstance(text, str) else str(text)
        if not result:
            return result

        for pattern, replacement in _SHAPE_PATTERNS:
            result = pattern.sub(replacement, result)

        result = _CONN_STRING.sub(r'\1[REDACTED:conn_pw]\3', result)

        # Email PII: only attempt when an `@` is present, so a long no-`@` run
        # cannot drive the local/domain quantifiers into pathological backtracking.
        if "@" in result:
            result = _EMAIL.sub('[REDACTED:email]', result)

        for pattern, replacement in _PII_PATTERNS:
            result = pattern.sub(replacement, result)

        # Run the assignment rule unconditionally; `_mask_assignment` applies
        # the allowlist/placeholder skip span-locally so a benign phrase in the
        # same field can no longer shield a co-located real assignment.
        result = _ASSIGNMENT.sub(_mask_assignment, result)

        return result
    except Exception:
        return text if isinstance(text, str) else ('' if text is None else str(text))


def redact_all(values: Iterable) -> list:
    """Redact every value in `values`, preserving order, arity, and None.

    Never drops an element — a None stays None, a redacted string stays in its
    slot — so callers can persist the masked record without losing structure.
    """
    masked: list = []
    try:
        for value in values:
            masked.append(None if value is None else redact(value))
    except Exception:
        return masked
    return masked
