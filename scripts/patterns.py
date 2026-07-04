from __future__ import annotations
"""Pattern detection — deterministic (situation,lesson) K>=3 grouping.

Reads the shared reflection lesson store and surfaces RECURRING lessons as
patterns. Grouping is purely deterministic and KEYLESS: lessons are grouped by
their exact-normalized (situation, lesson) pair, and a group materializes a
pattern only once it has CROSSED the K>=3 recurrence bar. The OpenAI seam is
used for ONE thing only — phrasing the suggested_adjustment prose — never for
grouping; with no key (or any failure) phrasing falls back to a deterministic
sentence and the pattern still materializes.

Each detected pattern is written to TWO destinations so it reaches BOTH
consumers of the agent-memory system:

  1. .claude/agent-memory/<agent>/patterns/<id>.json — the canonical record the
     delivery orchestrator reads via load_patterns(agent_type).
  2. .claude/agent-memory/<agent>/long/<id>.pattern.md — the curated long/ tier
     that memory_store.assemble_injection_blocks injects as a [known_facts]
     block at SubagentStart into EVERY dispatched agent (the frontend personas
     dispatched by frontend-delivery-loop). That is the agent consumption path —
     no separate human-summary path is built (a non-goal).

Both destinations are written atomically (temp + os.replace) and capped. Every
persisted value is redacted in place via secrets_filter.redact, so a secret that
leaked into a source lesson never reaches a pattern artefact. detect() never
raises — any failure degrades to a no-op, preserving the SubagentStop tail's
never-raise / always-exit-0 invariant (it is wired into Phase 4 by T-13).

Supported floor: Python 3.9+ (see memory_store); `from __future__ import
annotations` keeps PEP 585 generics out of evaluated signatures.

Exports:
  detect(agent_type: str) -> None         (materialize patterns/ + long/ entries)
  load_patterns(agent_type: str) -> list  (the orchestrator-facing reader)
  PATTERN_THRESHOLD: int
  MAX_PATTERNS: int
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Optional

import openai_client
import secrets_filter
from memory_store import _host_root, atomic_write, safe_agent_segment

# Recurrence bar: a (situation,lesson) group materializes a pattern only once it
# has at least this many members. K>=3 keeps detection cheap and keyless.
PATTERN_THRESHOLD = 3

# Cap on the patterns/ dir so a long-lived store cannot grow without bound; the
# most-frequent patterns are kept (frequency desc, then id for a stable tie-break).
MAX_PATTERNS = 50


# ---------------------------------------------------------------------------
# Path helpers (mirror curation.py / reflection.py — same env->cwd->None resolver)
# ---------------------------------------------------------------------------

def _agent_root(agent_type: str) -> Optional[Path]:
    """Return this agent's memory root, or None via the env->cwd->None resolver."""
    host_root = _host_root({})
    if host_root is None:
        return None
    agent = safe_agent_segment(agent_type)
    if agent is None:
        return None
    return host_root / ".claude" / "agent-memory" / agent


def _lessons_dir() -> Optional[Path]:
    """Return the shared reflection lesson store, or None when unresolved."""
    host_root = _host_root({})
    if host_root is None:
        return None
    return host_root / ".claude" / "reflection_store" / "lessons"


# ---------------------------------------------------------------------------
# Normalization + grouping (deterministic, keyless — no LLM)
# ---------------------------------------------------------------------------

def _normalize(text: str) -> str:
    """Return a case/whitespace-insensitive key for exact-match grouping.

    Lowercased, collapsed internal whitespace, stripped — so two lessons that
    differ only in casing or spacing group together, while genuinely different
    phrasings stay in separate groups. Grouping is exact on this normalized
    form: there is no fuzzy/similarity step and no LLM call.
    """
    return re.sub(r"\s+", " ", str(text).strip().lower())


def _group_key(situation: str, lesson: str) -> tuple:
    """The deterministic grouping key: the normalized (situation, lesson) pair."""
    return (_normalize(situation), _normalize(lesson))


def _load_lessons() -> list:
    """Return every readable lesson dict from the shared store (best-effort).

    A malformed/empty/non-JSON file is skipped, not raised on — so a corrupt
    entry never blocks detection of the rest.
    """
    store = _lessons_dir()
    if store is None or not store.is_dir():
        return []

    lessons: list = []
    for entry in sorted(store.iterdir()):
        if not (entry.is_file() and entry.suffix == ".json"):
            continue
        try:
            data = json.loads(entry.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict):
            lessons.append(data)
    return lessons


def _group_lessons(lessons: list) -> dict:
    """Group lessons by their normalized (situation,lesson) key.

    Returns {key: [lesson, ...]} over every lesson carrying both a non-empty
    situation and a non-empty lesson. This is the whole grouping algorithm —
    deterministic, keyless, no network.
    """
    groups: dict = {}
    for lesson in lessons:
        situation = str(lesson.get("situation", "")).strip()
        text = str(lesson.get("lesson", "")).strip()
        if not situation or not text:
            continue
        groups.setdefault(_group_key(situation, text), []).append(lesson)
    return groups


# ---------------------------------------------------------------------------
# LLM phrasing (the ONLY sanctioned LLM use — never for grouping)
# ---------------------------------------------------------------------------

def _phrase_adjustment(situation: str, lesson: str, frequency: int) -> str:
    """Phrase a suggested_adjustment for a recurring lesson.

    The one place the OpenAI seam is consulted. On no key / network error / a
    malformed response it returns a DETERMINISTIC fallback sentence, so the
    pattern still materializes without a key. Never raises.
    """
    fallback = (
        f"Recurring across {frequency} runs: {lesson.strip()} "
        f"Apply this proactively when {situation.strip()}."
    )
    try:
        messages = [
            {
                "role": "system",
                "content": (
                    "You turn a recurring agent lesson into one actionable "
                    "process adjustment. Respond ONLY with JSON: "
                    '{"suggested_adjustment": "<one concise sentence>"}.'
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Situation: {situation}\nLesson: {lesson}\n"
                    f"Observed {frequency} times."
                ),
            },
        ]
        result = openai_client.chat_completion(messages)
        if isinstance(result, dict):
            phrased = result.get("suggested_adjustment")
            if isinstance(phrased, str) and phrased.strip():
                return phrased.strip()
    except Exception:
        pass
    return fallback


# ---------------------------------------------------------------------------
# Pattern record construction
# ---------------------------------------------------------------------------

def _pattern_id(key: tuple) -> str:
    """Stable filename stem for a group — the dedup/update key (keyless of LLM)."""
    digest = hashlib.sha1("\x00".join(key).encode("utf-8")).hexdigest()
    return digest[:16]


def _build_pattern(key: tuple, members: list) -> dict:
    """Build the redacted pattern record for one >=K group.

    Schema (the documented contract both consumers read):
      id, pattern, frequency, impact, suggested_adjustment.
    Every free-text value is redacted in place before it can reach disk.
    """
    situation = str(members[0].get("situation", "")).strip()
    lesson = str(members[0].get("lesson", "")).strip()
    frequency = len(members)

    suggested = _phrase_adjustment(situation, lesson, frequency)
    impact = "high" if frequency >= 2 * PATTERN_THRESHOLD else "medium"

    return {
        "id": _pattern_id(key),
        "pattern": secrets_filter.redact(f"{situation} -> {lesson}"),
        "frequency": frequency,
        "impact": impact,
        "suggested_adjustment": secrets_filter.redact(suggested),
    }


# ---------------------------------------------------------------------------
# Atomic write + capping
# ---------------------------------------------------------------------------

def _atomic_write_text(path: Path, content: str) -> None:
    """Write `content` atomically via the shared per-writer-unique-temp seam.

    Delegates to memory_store.atomic_write so the process-unique `.tmp` staging
    (the fix for concurrent same-role writers colliding on a fixed temp name)
    lives in exactly one place across all memory modules.
    """
    atomic_write(path, content)


def _serialize(pattern: dict) -> str:
    """Deterministic JSON — sorted keys so an unchanged pattern round-trips identically."""
    return json.dumps(pattern, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def _render_long_block(pattern: dict) -> str:
    """Render a pattern as the Markdown block injected from the long/ tier.

    Kept terse and field-labeled so the injected [known_facts] block reads as a
    recurring-pattern advisory to the consuming agent.
    """
    return (
        "recurring_pattern:\n"
        f"  pattern: {pattern['pattern']}\n"
        f"  frequency: {pattern['frequency']}\n"
        f"  impact: {pattern['impact']}\n"
        f"  suggested_adjustment: {pattern['suggested_adjustment']}\n"
    )


def _prune_to_cap(patterns_dir: Path, kept_ids: set) -> None:
    """Drop pattern files whose id is no longer kept (eviction reflected on disk)."""
    if not patterns_dir.is_dir():
        return
    for entry in patterns_dir.iterdir():
        if not (entry.is_file() and entry.suffix == ".json"):
            continue
        if entry.stem not in kept_ids:
            try:
                entry.unlink()
            except OSError:
                pass


def _prune_long(long_dir: Path, kept_ids: set) -> None:
    """Drop stale pattern entries from the long/ tier (never touch non-pattern files)."""
    if not long_dir.is_dir():
        return
    for entry in long_dir.iterdir():
        if not (entry.is_file() and entry.name.endswith(".pattern.md")):
            continue
        if entry.name[: -len(".pattern.md")] not in kept_ids:
            try:
                entry.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Public entrypoint + reader
# ---------------------------------------------------------------------------

def detect(agent_type: str) -> None:
    """Detect recurring (situation,lesson) patterns and materialize them.

    Reads the shared reflection lesson store, groups by the normalized
    (situation,lesson) pair (deterministic, keyless), and for each group that has
    CROSSED the K>=3 bar writes a redacted pattern record to BOTH
    .claude/agent-memory/<agent>/patterns/ (the orchestrator reader's surface)
    and the long/ tier (the SubagentStart injection surface for every dispatched
    agent). Atomic writes, capped at MAX_PATTERNS, byte-identical on a no-op
    rerun. Returns None and never raises — any failure degrades to a no-op.
    """
    try:
        root = _agent_root(agent_type)
        if root is None:
            return

        groups = _group_lessons(_load_lessons())
        qualifying = {
            key: members
            for key, members in groups.items()
            if len(members) >= PATTERN_THRESHOLD
        }
        if not qualifying:
            return

        records = [_build_pattern(key, members) for key, members in qualifying.items()]
        # Keep the most-frequent patterns when over the cap (stable tie-break by id).
        records.sort(key=lambda p: (-p["frequency"], p["id"]))
        records = records[:MAX_PATTERNS]
        kept_ids = {r["id"] for r in records}

        patterns_dir = root / "patterns"
        long_dir = root / "long"
        patterns_dir.mkdir(parents=True, exist_ok=True)
        long_dir.mkdir(parents=True, exist_ok=True)

        for record in records:
            content = _serialize(record)
            path = patterns_dir / f"{record['id']}.json"
            try:
                if path.is_file() and path.read_text(encoding="utf-8") == content:
                    pass
                else:
                    _atomic_write_text(path, content)
            except OSError:
                _atomic_write_text(path, content)

            long_block = _render_long_block(record)
            long_path = long_dir / f"{record['id']}.pattern.md"
            try:
                if long_path.is_file() and \
                        long_path.read_text(encoding="utf-8") == long_block:
                    continue
            except OSError:
                pass
            _atomic_write_text(long_path, long_block)

        _prune_to_cap(patterns_dir, kept_ids)
        _prune_long(long_dir, kept_ids)

    except Exception:
        return


def load_patterns(agent_type: str) -> list:
    """Return the detected pattern records for `agent_type` (orchestrator reader).

    The delivery orchestrator's consumption surface: reads the canonical
    patterns/ dir and returns the records (most-frequent first). Returns an empty
    list when nothing is detected or the store is unresolved. Never raises.
    """
    try:
        root = _agent_root(agent_type)
        if root is None:
            return []
        patterns_dir = root / "patterns"
        if not patterns_dir.is_dir():
            return []

        records: list = []
        for entry in sorted(patterns_dir.iterdir()):
            if not (entry.is_file() and entry.suffix == ".json"):
                continue
            try:
                data = json.loads(entry.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(data, dict):
                records.append(data)
        records.sort(key=lambda p: (-p.get("frequency", 0), p.get("id", "")))
        return records
    except Exception:
        return []
