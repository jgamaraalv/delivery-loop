from __future__ import annotations
"""Host-tunable caps + the single schema_version stamp for the sidecar.

The sidecar runs as a FRESH process per hook invocation, so configuration can be
resolved cheaply at import: each module backs its public cap CONSTANT with a
`config.cap(name, source_default)` lookup (e.g. ``MAX_EPISODES = config.cap(
"MAX_EPISODES", 100)``), keeping the constant NAME stable for readers/tests while
sourcing its VALUE from the host's settings.

Caps are read from ``$CLAUDE_PROJECT_DIR/.claude/settings.json`` under the
``agentMemory.caps`` object — namespaced so it never collides with Claude Code's
own ``env``/``permissions`` blocks in the same file. A missing file, unreadable
file, malformed JSON, wrong shape, or a value of the wrong type all fall back to
the SOURCE default and NEVER raise — an operator's bad config degrades to the
shipped defaults, never a crash (the hook's never-raise / always-exit-0 invariant).

Only the seven declared caps are tunable. Non-tunable knobs
(SIMILARITY_THRESHOLD, _TOP_K_RANKED, the EMBED_MODEL stamp,
_MAX_LESSONS_PER_RUN) are NOT routed through here and stay fixed in their owning
modules, so a settings.json override for them is ignored by construction.

Supported floor: Python 3.9+ (see memory_store); ``from __future__ import
annotations`` keeps PEP 585 generics out of evaluated signatures.

Exports:
  SCHEMA_VERSION: int                    the single store-format version stamp
  cap(name, default) -> int | float      host-tunable cap with source default
  schema_version_line() -> str           the episode-header stamp line (no newline)
  parse_schema_version(text) -> int|None  read a stamp from an episode .txt body
  is_recognized_schema_version(v) -> bool reader-skip gate (unknown -> skip)
"""

import json
import os
from pathlib import Path
from typing import Optional, Union

# ---------------------------------------------------------------------------
# Schema version — the single source of truth for the on-disk store format.
# ---------------------------------------------------------------------------
# Bump this when a persisted record's shape changes incompatibly. Writers stamp
# it (episode .txt header, lesson JSON, indice.json, fact JSON); readers SKIP any
# record stamped with an UNRECOGNIZED version (treated as absent) and rebuild the
# embedding index fully on a missing/absolute or mismatched stamp.
SCHEMA_VERSION = 1

# The eight host-tunable caps, each mapped to its SOURCE default. The default is
# the value the owning module shipped with before caps were tunable, so a missing
# or invalid config reproduces the pre-tunable behaviour exactly.
_TUNABLE_DEFAULTS = {
    "MAX_EPISODES": 100,
    "MAX_INJECTED_EPISODES": 10,
    "MAX_INJECTED_FACTS": 200,
    "MAX_LONG_FACTS": 500,
    "CURATION_THRESHOLD": 3,
    "_INJECTED_LESSONS": 5,
    "_TIMEOUT_SECONDS": 8,
    "_TOKEN_BUDGET": 2000,
}

# The key in episode .txt headers / JSON records carrying the schema stamp.
_SCHEMA_KEY = "schema_version"


def _settings_path() -> Optional[Path]:
    """Return $CLAUDE_PROJECT_DIR/.claude/settings.json, or None with no root.

    Resolution is CLAUDE_PROJECT_DIR only — config.py is read by every module at
    import, before any event dict is in scope, so there is no event['cwd'] to
    consult. A missing env var means "no host settings", which degrades to the
    source defaults (never os.getcwd()).
    """
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    if not project_dir:
        return None
    return Path(project_dir) / ".claude" / "settings.json"


def _load_caps() -> dict:
    """Return the agentMemory.caps object from settings.json, or {} on any issue.

    A missing file, unreadable file, malformed JSON, non-object root, or a
    non-object caps block all yield {} — never raises.
    """
    path = _settings_path()
    if path is None or not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return {}
    if not isinstance(loaded, dict):
        return {}
    agent_memory = loaded.get("agentMemory")
    if not isinstance(agent_memory, dict):
        return {}
    caps = agent_memory.get("caps")
    return caps if isinstance(caps, dict) else {}


def cap(name: str, default: Union[int, float]) -> Union[int, float]:
    """Return the host-tunable cap `name`, or `default` when unset/invalid.

    Only the seven declared tunable caps are honoured; any other name returns the
    passed default unconditionally (a non-tunable knob can never be overridden via
    settings.json). The override must be a real number of the same numeric kind as
    the default (an int default rejects a bool or non-int; a float default accepts
    int or float) — anything else falls back to the source default. NEVER raises.
    """
    if name not in _TUNABLE_DEFAULTS:
        return default

    caps = _load_caps()
    if name not in caps:
        return default

    value = caps[name]
    # bool is an int subclass — reject it explicitly so `true` never reads as 1.
    if isinstance(value, bool):
        return default
    if isinstance(default, int) and isinstance(value, int):
        return value
    if isinstance(default, float) and isinstance(value, (int, float)):
        return float(value)
    return default


# ---------------------------------------------------------------------------
# Schema-version stamping + reader-skip migration
# ---------------------------------------------------------------------------

def schema_version_line() -> str:
    """Return the episode-header stamp line (no trailing newline): 'schema_version: N'."""
    return f"{_SCHEMA_KEY}: {SCHEMA_VERSION}"


def parse_schema_version(text: str) -> Optional[int]:
    """Return the schema_version stamped in an episode .txt body, or None if absent.

    Scans header lines (a `key: value` block) for the `schema_version:` line and
    returns its int value. A missing line, a non-integer value, or an empty body
    all yield None — read as "unstamped" by is_recognized_schema_version. Never
    raises.
    """
    if not text:
        return None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(f"{_SCHEMA_KEY}:"):
            raw = stripped.split(":", 1)[1].strip()
            try:
                return int(raw)
            except ValueError:
                return None
    return None


def is_recognized_schema_version(version: Optional[int]) -> bool:
    """Return True only for the current SCHEMA_VERSION; unknown/absent -> skip.

    A record stamped with an unrecognized version (including an absent stamp,
    passed as None) is treated as absent by the reader and contributes nothing.
    """
    return version == SCHEMA_VERSION
