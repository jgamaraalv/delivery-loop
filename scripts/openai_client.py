from __future__ import annotations
"""OpenAI HTTP seam — stdlib urllib only, no third-party packages.

This is the SINGLE network boundary for all OpenAI calls in the sidecar.
All degradation logic lives here: missing key or network error → return None.

Supported floor: Python 3.9+ (see memory_store); `from __future__ import
annotations` keeps PEP 585 generics out of evaluated signatures.

Exports:
  chat_completion(messages) → dict | None
  embed(text) → list[float] | None   (for T-05 to import)
"""

import json
import os
import urllib.error
import urllib.request
from typing import Optional

import config

_CHAT_URL = "https://api.openai.com/v1/chat/completions"
_EMBED_URL = "https://api.openai.com/v1/embeddings"
_CHAT_MODEL = "gpt-4o-mini"
_EMBED_MODEL = "text-embedding-3-small"
# 8s timeout: a dead network must not stall the SubagentStop tail (a 30s hang
# delayed every Stop).  Lower bound balanced against a real embed/chat round-trip.
# Host-tunable via .claude/settings.json agentMemory.caps (source default 8).
_TIMEOUT_SECONDS = config.cap("_TIMEOUT_SECONDS", 8)


def _api_key() -> Optional[str]:
    return os.environ.get("OPENAI_API_KEY") or None


def has_api_key() -> bool:
    """Public, mockable predicate: True iff an OPENAI_API_KEY is configured.

    Callers use this to decide whether a network-bound batch path (embed_many)
    can be attempted at all. Without a key every _post returns None, so this
    lets callers degrade to the per-text embed() seam without a wasted call —
    and, critically, keeps the keyless/test path off the batch seam entirely.
    """
    return _api_key() is not None


def _post(url: str, body: dict) -> Optional[dict]:
    """POST JSON body to url; return parsed response or None on any failure."""
    key = _api_key()
    if not key:
        return None

    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def chat_completion(messages: list) -> Optional[dict]:
    """POST to chat completions with json_object response format.

    Returns the parsed content dict (json.loads of choices[0].message.content),
    or None on any failure (no key, network error, malformed response).
    """
    body = {
        "model": _CHAT_MODEL,
        "messages": messages,
        "response_format": {"type": "json_object"},
    }
    response = _post(_CHAT_URL, body)
    if response is None:
        return None
    try:
        raw_content = response["choices"][0]["message"]["content"]
        return json.loads(raw_content)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        return None


def embed(text: str) -> Optional[list]:
    """POST to embeddings endpoint; return the embedding vector or None.

    Used by T-05 for semantic search over the lesson store.
    """
    body = {
        "input": text,
        "model": _EMBED_MODEL,
        "encoding_format": "float",
    }
    response = _post(_EMBED_URL, body)
    if response is None:
        return None
    try:
        return response["data"][0]["embedding"]
    except (KeyError, IndexError, TypeError):
        return None


def embed_many(texts: list) -> Optional[list]:
    """Embed many texts in ONE request; return vectors in input order, or None.

    The embeddings endpoint accepts an array `input`, so N fragments cost one
    round-trip instead of N sequential blocking calls (the reindex hot-path win).
    Returns a list aligned 1:1 with `texts` (sorted by the response `index`), or
    None on any failure — callers fall back to per-text `embed`. An empty input
    list returns [] without a network call.
    """
    if not texts:
        return []
    body = {
        "input": list(texts),
        "model": _EMBED_MODEL,
        "encoding_format": "float",
    }
    response = _post(_EMBED_URL, body)
    if response is None:
        return None
    try:
        data = sorted(response["data"], key=lambda d: d["index"])
        vectors = [d["embedding"] for d in data]
    except (KeyError, IndexError, TypeError):
        return None
    if len(vectors) != len(texts):
        return None
    return vectors
