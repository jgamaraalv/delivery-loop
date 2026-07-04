from __future__ import annotations
"""Phase-2 lesson extraction — gated on the real producer status enum.

Calls OpenAI chat completions when the episode warrants a lesson: any
failed/blocked/escalated status (always-learn), or a completed status carrying
a learnable signal (free-form notes OR any acceptance criterion not passed).
`unexpected` is never gated and never requested from the producer.

Feeds the FULL episode (objective, commit, gatesRun, acVerification beyond
task/status/files/notes) to the extraction prompt so lessons generalize. A
{skip:true} response yields no lesson. Writes a JSON file with four English keys
(situation, action, result, lesson) to the reflection store; every lesson value
is REDACTED in place before write — never dropped. Degrades silently (returns
None, never raises) when the key/network is absent.

Supported floor: Python 3.9+ (see memory_store); `from __future__ import
annotations` keeps PEP 585 generics out of evaluated signatures.

Exports:
  extract_lesson(parsed_status, agent_type) → dict | None
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import config
import openai_client
import secrets_filter
from memory_store import _host_root, atomic_write

# Always-learn statuses, aligned to the dispatched-persona status-block producer enum
# (completed|blocked|escalated|failed). `completed` is gated separately by
# _completed_with_signal; `unexpected` is never produced and never gated.
_GATED_STATUSES = {"failed", "blocked", "escalated"}


def _store_root() -> Optional[Path]:
    """Return the shared lessons store, or None via the env->cwd->None resolver."""
    host_root = _host_root({})
    if host_root is None:
        return None
    return host_root / ".claude" / "reflection_store" / "lessons"


def _ac_failed(ac) -> bool:
    """Return True when one acVerification entry reads as a NOT-passed criterion.

    memory_store.parse_status_block stores acVerification as a list of CSV
    STRINGS ("AC-1, TestX, true") whose trailing field is the passed flag; a
    dict form ({"passed": bool}) is accepted defensively too. A missing or
    unparseable flag counts as passed (conservative — never fire a lesson on
    noise). This is what makes the failed-AC half of the completed-gate REAL:
    the prior isinstance(ac, dict)-only check was inert against the live string
    shape, so a clean completion carrying a failed AC and no notes never gated
    (the L-1 defect).
    """
    if isinstance(ac, dict):
        return not ac.get("passed", True)
    text = str(ac).strip()
    if not text:
        return False
    flag = text.rsplit(",", 1)[-1].strip().lower()
    return flag in {"false", "no", "fail", "failed", "0"}


def _completed_with_signal(parsed_status: dict) -> bool:
    """Return True when a `completed` episode still warrants a lesson.

    A clean completion (no notes, every acceptance criterion passed) teaches
    nothing. A completion warrants a lesson only when it carries a learnable
    signal: free-form notes OR any acceptance criterion not passed. The failed-AC
    half handles the live CSV-string acVerification shape via _ac_failed (the
    dict form is still honored for callers/tests that pass it).
    """
    has_notes = bool(str(parsed_status.get("notes", "")).strip())
    ac_verification = parsed_status.get("acVerification") or []
    has_failed_ac = any(_ac_failed(ac) for ac in ac_verification)
    return has_notes or has_failed_ac


def _should_extract(parsed_status: dict) -> bool:
    """Return True when this episode's status warrants a lesson extraction."""
    status = str(parsed_status.get("status", "")).lower()
    if status in _GATED_STATUSES:
        return True
    if status == "completed":
        return _completed_with_signal(parsed_status)
    return False


def _build_messages(parsed_status: dict, agent_type: str) -> list:
    """Build the chat messages list for the lesson extraction prompt.

    Feeds the FULL episode — objective, commit, gatesRun, acVerification on top
    of task/status/files/notes — so the extracted lesson can generalize from the
    whole outcome rather than the headline alone.
    """
    task_id = parsed_status.get("taskId") or parsed_status.get("taskid") or "unknown"
    status = parsed_status.get("status", "unknown")
    notes = parsed_status.get("notes", "")
    files = parsed_status.get("filesTouched", [])
    objective = parsed_status.get("objective", "")
    commit = parsed_status.get("commit") or {}
    gates = parsed_status.get("gatesRun", [])
    acs = parsed_status.get("acVerification", [])

    lines = [
        f"Agent: {agent_type}",
        f"Task: {task_id}",
        f"Status: {status}",
    ]
    if objective:
        lines.append(f"Objective: {objective}")
    if isinstance(commit, dict) and (commit.get("sha") or commit.get("message")):
        lines.append(
            f"Commit: {commit.get('sha', '')} {commit.get('message', '')}".strip()
        )
    lines.append(f"Files touched: {', '.join(str(f) for f in files) if files else 'none'}")
    if gates:
        lines.append("Gates run:")
        lines.extend(f"  - {g}" for g in gates)
    if acs:
        lines.append("Acceptance criteria:")
        lines.extend(f"  - {ac}" for ac in acs)
    lines.append(f"Notes: {notes}")
    # Redact the whole assembled summary before it crosses the network boundary.
    # Every field above interpolates an episode value verbatim (notes, objective,
    # commit, files, gates, ACs), any of which can carry a secret shape, a
    # connection-string password, or a /Users/<name> home path. This mirrors
    # retrieval.rank_fragments redacting the objective before embed() — the
    # masked summary is what reaches chat_completion, never the raw values.
    episode_summary = secrets_filter.redact("\n".join(lines))

    system_prompt = (
        "You are a retrospective coach. Given a software agent's episode summary, "
        "extract a concise lesson in JSON with exactly these four English keys:\n"
        "  situation: brief description of the situation / context\n"
        "  action: what action was taken\n"
        "  result: what outcome or result occurred\n"
        "  lesson: the reusable lesson learned\n\n"
        "The key names must be exactly as shown (English). "
        "The values may be written in the model's language.\n"
        "If the episode holds no generalizable lesson, respond with {\"skip\": true}.\n"
        "Respond ONLY with valid JSON — no markdown, no extra keys."
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": episode_summary},
    ]


def _validate_lesson(data: dict) -> bool:
    """Return True only when all four required keys are present and non-empty."""
    required = {"situation", "action", "result", "lesson"}
    return all(
        key in data and isinstance(data[key], str) and data[key].strip()
        for key in required
    )


def _redact_lesson(lesson: dict) -> dict:
    """Return the lesson with every value redacted in place; never drop a key.

    Reuses the shared redact_all seam (which preserves order and arity) and
    re-pairs the masked values with their original keys, so a secret-bearing
    lesson is persisted masked rather than discarded.
    """
    keys = list(lesson.keys())
    masked_values = secrets_filter.redact_all([lesson[k] for k in keys])
    return dict(zip(keys, masked_values))


def _write_lesson(lesson: dict, task_id: str) -> None:
    """Write the lesson JSON to the reflection store; create dirs as needed."""
    store = _store_root()
    if store is None:
        return
    store.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    safe_task = "".join(c if c.isalnum() or c in "-_" else "_" for c in task_id)
    # Count existing lesson files for this task to form a deterministic
    # tie-breaker when two lessons land within the same microsecond.
    existing_count = sum(
        1 for f in store.iterdir()
        if f.is_file() and safe_task in f.name
    )
    filename = f"{ts}_{safe_task}_{existing_count:03d}.json"

    # Stamp the schema version alongside the four lesson keys (additive — the
    # four English keys readers depend on are untouched).
    stamped = dict(lesson)
    stamped["schema_version"] = config.SCHEMA_VERSION
    atomic_write(
        store / filename,
        json.dumps(stamped, ensure_ascii=False, indent=2),
    )


def extract_lesson(parsed_status: dict, agent_type: str) -> Optional[dict]:
    """Extract and persist a lesson when the episode warrants one.

    Fires for failed/blocked/escalated (always-learn) and for completed episodes
    carrying a learnable signal (notes OR a failed AC). Returns the redacted
    lesson dict on success, None otherwise (clean episode, {skip:true}, or any
    failure). Never raises — any failure degrades to None so Phase-1 determinism
    is not affected.
    """
    if not parsed_status:
        return None

    if not _should_extract(parsed_status):
        return None

    # Require a writable store root before making any network call.
    if _store_root() is None:
        return None

    try:
        messages = _build_messages(parsed_status, agent_type)
        result = openai_client.chat_completion(messages)
        if result is None:
            return None

        if result.get("skip") is True:
            return None

        if not _validate_lesson(result):
            return None

        safe_lesson = _redact_lesson(result)
        task_id = parsed_status.get("taskId") or parsed_status.get("taskid") or "unknown"
        _write_lesson(safe_lesson, task_id)
        return safe_lesson
    except Exception:
        return None
