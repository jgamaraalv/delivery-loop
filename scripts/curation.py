from __future__ import annotations
"""Phase-4 deterministic distillation — folds episodic/ into the long/ Fact KB.

Reads this agent's .claude/agent-memory/<agent>/episodic/ files and, when the
qualifying-candidate count crosses CURATION_THRESHOLD, writes a self-correcting
set of (subject,predicate) facts under .claude/agent-memory/<agent>/long/.

Distillation is purely deterministic: no LLM call on the SubagentStop tail.
A second run over an unchanged fixture writes 0 files (idempotent by design — the
(subject,predicate) key plus byte-identical re-serialisation make each write a
no-op when nothing changed).

Supported floor: Python 3.9+ (see memory_store); `from __future__ import
annotations` keeps PEP 585 generics out of evaluated signatures.

Exports:
  distil(agent_type: str) → None            (the (subject,predicate) Fact KB)
  load_long_facts / extract_candidate_facts / normalize / evict_lru
  CURATION_THRESHOLD: int                    (when distil fires; host-tunable)
  MAX_LONG_FACTS: int
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Optional

import config
from memory_store import _host_root, atomic_write, safe_agent_segment
from secrets_filter import redact

# ---------------------------------------------------------------------------
# Policy constants (inlined — no separate TOON policy file)
# ---------------------------------------------------------------------------

# --- distil() Fact-KB constants (the (subject,predicate) tier) --------------
# MAX_LONG_FACTS bounds the KB: a fact is a tiny, deduped (subject,predicate)
# record, so the tier can hold many of them.
# Host-tunable via .claude/settings.json agentMemory.caps (source default 500).
MAX_LONG_FACTS = config.cap("MAX_LONG_FACTS", 500)

# Qualifying-candidate count at which distil() fires. The KB is deduped, so a
# handful of gate-passing episodes is already enough signal.
# Host-tunable via .claude/settings.json agentMemory.caps (source default 3).
CURATION_THRESHOLD = config.cap("CURATION_THRESHOLD", 3)

# distil() reads this; it is the host-tunable CURATION_THRESHOLD so the advertised
# knob controls when live distillation fires. The alias preserves the historical
# name for readers/tests while routing the firing bar through the one tunable cap.
_DISTIL_THRESHOLD = CURATION_THRESHOLD

# Marker file recording the newest episode ts seen by the last distil() run.
# A second run whose episodes are no newer than this short-circuits before any
# write — the (subject,predicate) key-match is the deeper idempotency guarantee,
# this marker just makes the no-op cheap.
_LAST_CURATION_MARKER = "_last_curation_ts"


# ---------------------------------------------------------------------------
# Path helpers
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
    """Return the shared lessons dir, or None via the env->cwd->None resolver."""
    host_root = _host_root({})
    if host_root is None:
        return None
    return host_root / ".claude" / "reflection_store" / "lessons"


# ---------------------------------------------------------------------------
# Fingerprint (mirrored by memory_store._fingerprint — kept identical so the
# inject-dedup path and any cross-module parity check agree byte-for-byte).
# ---------------------------------------------------------------------------

def _fingerprint(text: str) -> str:
    """Hash-free fingerprint that excludes volatile timestamp lines."""
    return "\n".join(
        line for line in text.strip().splitlines()
        if not line.startswith("timestamp:")
    )


# ===========================================================================
# distil() — the deterministic (subject,predicate) Fact KB
# ===========================================================================
#
# The curated equivalent of MEMORY.md: instead of a verbatim cap-7 cache of
# whole episodes, long/ becomes a small set of self-correcting facts keyed by
# (subject, predicate). Each fact records its object, the evidence that
# produced it, an observation count, and the newest ts that justified it.
#
#   subject   = the episode's taskId
#   predicate = "gates" (the gate-outcome relation; the only relation today)
#   object    = "pass" when the episode completed, "fail" otherwise
#
# Admission is gated by EVIDENCE, not by the object: an episode contributes a
# candidate fact only when all of its gatesRun exited 0 (the evidence gate).
# That is orthogonal to pass/fail — a `failed` episode whose gates all ran
# clean still yields a `fail` fact, which is exactly how a contradiction is
# recorded and pruned by newer ts.


def _parse_episode(text: str) -> Optional[dict]:
    """Parse one on-disk episode block into the fields distil() needs.

    Returns {taskId, status, ts, gate_exits[], evidence} or None when the two
    identifying fields (taskId/status) are absent. gate_exits is the list of
    per-gatesRun exit codes (2nd CSV field of each `  - cmd, exit, …` item).
    """
    task_id = ""
    status = ""
    ts = ""
    gate_exits: list[Optional[int]] = []
    in_gates = False

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("taskId:"):
            task_id = stripped.split(":", 1)[1].strip()
            in_gates = False
        elif stripped.startswith("status:"):
            status = stripped.split(":", 1)[1].strip()
            in_gates = False
        elif stripped.startswith("timestamp:"):
            ts = stripped.split(":", 1)[1].strip()
            in_gates = False
        elif stripped == "gatesRun:":
            in_gates = True
        elif in_gates and stripped.startswith("- "):
            gate_exits.append(_gate_exit(stripped[2:]))
        elif stripped.endswith(":") or re.match(r"^\w+:", stripped):
            # Any other field header ends the gatesRun block.
            in_gates = False

    if not task_id or not status:
        return None
    return {
        "taskId": task_id,
        "status": status,
        "ts": ts,
        "gate_exits": gate_exits,
        "evidence": text.strip(),
    }


# The persona status-block contract renders a gatesRun item as
# `<command — exit code and one-line outcome>` (free-form, em-dash), NOT the
# legacy `cmd, exit, duration_ms, summary` CSV — so the verdict recognizers
# below cover the shapes live agents actually write, with the CSV kept as the
# last fallback for old stores/tests.
_GATE_EXIT_TOKEN_RE = re.compile(r"\bexit(?:\s+code)?[:\s=]+(-?\d+)\b", re.IGNORECASE)
_GATE_NOT_OK_RE = re.compile(r"\bnot_ok=(\d+)\b")
_GATE_ERRS_RE = re.compile(r"\berrs?=(\d+)\b")
_GATE_RATIO_RE = re.compile(r"\b(\d+)/(\d+)\s+(?:passed|passing|green|verdes?|ok)\b", re.IGNORECASE)


def _gate_exit(item: str) -> Optional[int]:
    """Return the pass/fail verdict of one gatesRun item as an exit code, or None.

    Recognizers, in order (first match wins):
      1. an explicit `exit 0` / `exit code 1` / `exit: 0` token (the persona
         contract's `<command — exit code and one-line outcome>` shape);
      2. TAP-style `not_ok=N` (plus `errs=N` when present — any non-zero fails);
      3. an `N/M passed` ratio (verdict 0 only when N == M and M > 0);
      4. the legacy `cmd, exit, duration_ms, summary` CSV (2nd field integer).
    No recognizer matching yields None — treated as a non-passing gate by the
    evidence gate (a fact must be backed by positive pass evidence).
    """
    m = _GATE_EXIT_TOKEN_RE.search(item)
    if m:
        return int(m.group(1))

    m = _GATE_NOT_OK_RE.search(item)
    if m:
        not_ok = int(m.group(1))
        errs_m = _GATE_ERRS_RE.search(item)
        errs = int(errs_m.group(1)) if errs_m else 0
        return 0 if not_ok == 0 and errs == 0 else 1

    m = _GATE_RATIO_RE.search(item)
    if m:
        passed, total = int(m.group(1)), int(m.group(2))
        return 0 if total > 0 and passed == total else 1

    parts = [p.strip() for p in item.split(",")]
    if len(parts) < 2:
        return None
    try:
        return int(parts[1])
    except ValueError:
        return None


def normalize(episode: dict) -> Optional[dict]:
    """Map a parsed episode to a candidate Fact, or None when it is not admitted.

    Evidence gate: every gatesRun exit must be 0. An episode with NO gatesRun
    block carries no gate evidence and is not admitted (a fact must be backed by
    a clean gate run). object derives from status: completed → pass, else fail.
    Every candidate VALUE is redacted here, before it can reach disk.
    """
    gate_exits = episode.get("gate_exits", [])
    if not gate_exits or any(code != 0 for code in gate_exits):
        return None

    subject = redact(episode.get("taskId", ""))
    obj = "pass" if episode.get("status", "").lower() == "completed" else "fail"
    return {
        "subject": subject,
        "predicate": "gates",
        "object": obj,
        "ts": episode.get("ts", ""),
        "evidence": redact(episode.get("evidence", "")),
    }


def extract_candidate_facts(agent_type: str) -> list[dict]:
    """Read this agent's episodic/ dir and return the admitted candidate Facts."""
    root = _agent_root(agent_type)
    if root is None:
        return []
    ep_dir = root / "episodic"
    if not ep_dir.is_dir():
        return []

    candidates: list[dict] = []
    for entry in sorted(ep_dir.iterdir()):
        if not (entry.is_file() and entry.suffix in (".txt", ".md", ".json")):
            continue
        try:
            text = entry.read_text(encoding="utf-8")
        except OSError:
            continue
        # Schema-version migration: skip a record carrying an UNRECOGNIZED stamp
        # (from a newer/corrupt store); an UNSTAMPED old episode (None) is allowed
        # so distil still folds pre-stamp episodes into the Fact KB.
        stamp = config.parse_schema_version(text)
        if stamp is not None and not config.is_recognized_schema_version(stamp):
            continue
        parsed = _parse_episode(text)
        if parsed is None:
            continue
        fact = normalize(parsed)
        if fact is not None:
            candidates.append(fact)
    return candidates


def _fact_key(subject: str, predicate: str) -> str:
    """Stable filename stem for a (subject,predicate) pair — the dedup/update key."""
    digest = hashlib.sha1(f"{subject}\x00{predicate}".encode("utf-8")).hexdigest()
    return digest[:16]


def _merge_candidate(kb: dict, cand: dict) -> None:
    """Fold one candidate Fact into the KB keyed by (subject,predicate).

    - First sighting of a key  → insert (count 1, one evidence item).
    - Same object              → count++ and append evidence (update-not-duplicate).
    - Different object (contradiction) → newer ts wins; an older ts is ignored.
    """
    key = (cand["subject"], cand["predicate"])
    existing = kb.get(key)
    if existing is None:
        kb[key] = {
            "id": _fact_key(cand["subject"], cand["predicate"]),
            "subject": cand["subject"],
            "predicate": cand["predicate"],
            "object": cand["object"],
            "evidence": [cand["evidence"]],
            "confidence": 1.0,
            "ts": cand["ts"],
            "count": 1,
            "schema_version": config.SCHEMA_VERSION,
        }
        return

    if cand["object"] == existing["object"]:
        existing["count"] += 1
        existing["evidence"].append(cand["evidence"])
        if cand["ts"] > existing["ts"]:
            existing["ts"] = cand["ts"]
        return

    # Contradiction: replace only when strictly newer.
    if cand["ts"] > existing["ts"]:
        kb[key] = {
            "id": existing["id"],
            "subject": cand["subject"],
            "predicate": cand["predicate"],
            "object": cand["object"],
            "evidence": [cand["evidence"]],
            "confidence": 1.0,
            "ts": cand["ts"],
            "count": 1,
            "schema_version": config.SCHEMA_VERSION,
        }


def evict_lru(facts: list[dict], cap: int) -> list[dict]:
    """Return at most `cap` facts, evicting the oldest-ts (least-recent) first."""
    if len(facts) <= cap:
        return list(facts)
    # Newest ts first; keep the first `cap`, dropping the oldest tail.
    ordered = sorted(facts, key=lambda f: f.get("ts", ""), reverse=True)
    return ordered[:cap]


def load_long_facts(long_dir: Path) -> list[dict]:
    """Load the stored Fact records from long/ (the *.json fact files only)."""
    facts: list[dict] = []
    if not long_dir.is_dir():
        return facts
    for entry in sorted(long_dir.iterdir()):
        if not (entry.is_file() and entry.name.endswith(".fact.json")):
            continue
        try:
            fact = json.loads(entry.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(fact, dict):
            continue
        # Reader-skip migration: a fact carrying an UNRECOGNIZED stamp is treated
        # as absent. An UNSTAMPED old fact (stamp absent) is allowed for back-compat.
        stamp = fact.get("schema_version")
        if stamp is not None and not config.is_recognized_schema_version(stamp):
            continue
        facts.append(fact)
    return facts


def _fact_filename(fact: dict) -> str:
    return f"{fact['id']}.fact.json"


def _serialize_fact(fact: dict) -> str:
    """Deterministic JSON for a fact — sorted keys so an unchanged fact round-trips byte-identically."""
    return json.dumps(fact, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def _cheap_newest_episode_ts(ep_dir: Path) -> str:
    """Return the newest episode's timestamp WITHOUT parsing every episode.

    episodic/ filenames are timestamp-prefixed and chronological, so the max
    filename is the newest episode; only that ONE file is read (its `timestamp:`
    header line). Returns '' when the dir is absent/empty or carries no readable
    timestamp. This powers distil()'s cheap idempotency short-circuit: an
    unchanged store no-ops BEFORE the full extract_candidate_facts() scan (L-5).
    """
    try:
        files = [
            f for f in ep_dir.iterdir()
            if f.is_file() and f.suffix in (".txt", ".md", ".json")
        ]
    except OSError:
        return ""
    if not files:
        return ""
    newest = max(files, key=lambda f: f.name)
    try:
        for line in newest.read_text(encoding="utf-8").splitlines():
            if line.startswith("timestamp:"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return ""


def _purge_legacy_long(long_dir: Path) -> None:
    """Age out pre-rewrite / foreign files from long/ so injection sees only the current tiers.

    long/ legitimately holds ONLY the distilled Fact KB (``*.fact.json``), the
    pattern tier (``*.pattern.md`` — owned by patterns.py), and the
    ``_last_curation_ts`` marker. Anything else whose suffix is injectable
    (memory_store.assemble_injection_blocks surfaces ``.md`` / ``.txt`` /
    ``.json`` from long/ as a ``[known_facts]`` block) is stale or foreign —
    notably the verbatim ``*_curated_*.md`` episodes written by the removed
    cap-7 ``curate()``, which the Fact-KB cleanup (``*.fact.json`` only) never
    reclaims. Left in place they are injected forever as mislabeled, possibly
    stale "facts" and crowd the long/-dropped-last token budget. This sweep is
    the one-time store migration that ages them out on the next SubagentStop.
    Best-effort: a failed unlink is skipped, never raised.
    """
    if not long_dir.is_dir():
        return
    for entry in long_dir.iterdir():
        if not entry.is_file():
            continue
        name = entry.name
        if name.endswith(".fact.json") or name.endswith(".pattern.md"):
            continue  # current tiers — keep
        if name.endswith((".md", ".txt", ".json")):
            try:
                entry.unlink()
            except OSError:
                pass


def distil(agent_type: str) -> None:
    """Distil this agent's episodic/ into a self-correcting (subject,predicate) Fact KB.

    Returns None and never raises (degrades to a no-op on any error — the
    SubagentStop tail must always exit 0). Deterministic: update-not-duplicate,
    contradiction pruned by newer ts, gates-passed evidence gate, cap
    MAX_LONG_FACTS (LRU by ts), fires at the host-tunable CURATION_THRESHOLD. A
    second run over unchanged input writes 0 files — the (subject,predicate) key
    plus byte-identical re-serialisation make each write a no-op when nothing
    changed.
    """
    try:
        root = _agent_root(agent_type)
        if root is None:
            return
        long_dir = root / "long"

        # F1 migration: drop legacy verbatim *_curated_*.md (and any non-tier
        # injectable file) BEFORE the threshold gate, so a populated-but-quiet
        # store (< threshold candidates) still stops serving stale [known_facts].
        _purge_legacy_long(long_dir)

        # L-5 cheap idempotency: read the newest episode ts from ONE file (the
        # max filename) and compare to the marker BEFORE the full episode scan,
        # so an unchanged store no-ops without parsing every episode. The marker
        # records the newest EPISODE ts (>= the newest candidate ts), so the
        # compare is like-for-like and a new non-candidate episode still re-runs.
        marker = long_dir / _LAST_CURATION_MARKER
        newest_ts = _cheap_newest_episode_ts(root / "episodic")
        try:
            if newest_ts and marker.is_file():
                last_ts = marker.read_text(encoding="utf-8").strip()
                if last_ts and newest_ts <= last_ts:
                    return
        except OSError:
            pass

        candidates = extract_candidate_facts(agent_type)
        if len(candidates) < _DISTIL_THRESHOLD:
            return

        # Build the KB by folding every candidate under its (subject,predicate).
        kb: dict = {}
        for cand in candidates:
            _merge_candidate(kb, cand)

        facts = evict_lru(list(kb.values()), MAX_LONG_FACTS)

        long_dir.mkdir(parents=True, exist_ok=True)
        kept_filenames = {_fact_filename(f) for f in facts}

        # Drop fact files no longer in the (capped) KB so eviction is reflected
        # on disk; never touch the marker or any non-fact file.
        for entry in long_dir.iterdir():
            if entry.is_file() and entry.name.endswith(".fact.json") \
                    and entry.name not in kept_filenames:
                try:
                    entry.unlink()
                except OSError:
                    pass

        # Write each fact only when its on-disk content actually differs — this
        # is what makes a second run over unchanged input write 0 files.
        for fact in facts:
            content = _serialize_fact(fact)
            path = long_dir / _fact_filename(fact)
            try:
                if path.is_file() and path.read_text(encoding="utf-8") == content:
                    continue
            except OSError:
                pass
            _atomic_write_text(path, content)

        if newest_ts:
            _atomic_write_text(marker, newest_ts + "\n")

    except Exception:
        return


def _atomic_write_text(path: Path, content: str) -> None:
    """Write `content` atomically via the shared per-writer-unique-temp seam.

    Delegates to memory_store.atomic_write so the process-unique `.tmp` staging
    (the fix for concurrent same-role writers colliding on a fixed temp name)
    lives in exactly one place across all memory modules.
    """
    atomic_write(path, content)
