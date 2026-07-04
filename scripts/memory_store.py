from __future__ import annotations
"""Phase-1 file-based agent memory store.

Owns: store-root derivation, inject_memory (SubagentStart), status-block
parsing, and persist_episode (SubagentStop).  Stdlib only — no OpenAI import.

Supported floor: Python 3.9+.  `from __future__ import annotations` (line 1)
keeps PEP 585 builtin generics (list[str], tuple[...]) out of evaluated
signatures so older interpreters still import this module; below the floor the
hook is silently disabled, never a crash.
"""

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import config
import secrets_filter

# Maximum number of episodic entries injected at SubagentStart. Longa/ (curated)
# entries are always included; only the episodic/ dump is capped.
# Host-tunable via .claude/settings.json agentMemory.caps (source default 10).
MAX_INJECTED_EPISODES = config.cap("MAX_INJECTED_EPISODES", 10)

# Maximum number of long/ (curated) blocks injected at SubagentStart. The on-disk
# KB is capped at MAX_LONG_FACTS=500 with each fact's evidence[] unbounded; the
# fact projection (see _project_fact) keeps no evidence, so this is a defensive
# backstop on the COUNT of injected fact lines, not their size. Most-recent-first
# by filename, matching the episodic cap.
# Host-tunable via .claude/settings.json agentMemory.caps (source default 200).
MAX_INJECTED_FACTS = config.cap("MAX_INJECTED_FACTS", 200)

# Maximum number of episodic files retained on disk per role. Beyond this, the
# oldest NON-critical episodes are pruned on each persist; failed/escalated
# episodes are exempt and never pruned (they carry the outcome signal worth most).
# Host-tunable via .claude/settings.json agentMemory.caps (source default 100).
MAX_EPISODES = config.cap("MAX_EPISODES", 100)

# Statuses whose episodes are never pruned by the cap — the high-signal outcomes.
_CRITICAL_STATUSES = frozenset({"failed", "escalated"})

# English field name prefixed onto each injected block so a reader knows what the
# tier is: long/ = curated facts, episodic/ = raw past runs.
_INJECT_LABELS = {"long": "known_facts", "episodic": "prior_experience"}


# ---------------------------------------------------------------------------
# Fingerprinting
# ---------------------------------------------------------------------------

def _fingerprint(text: str) -> str:
    """Return a stable fingerprint for dedup, excluding volatile timestamp lines.

    Mirrors curation._fingerprint so an episode written verbatim into long/ by
    the curation pass compares equal to its source episodic/ file even though
    both carry a `timestamp:` line with potentially different values.
    """
    return "\n".join(
        line for line in text.strip().splitlines()
        if not line.startswith("timestamp:")
    )


def _project_fact(content: str) -> str:
    """Return a compact one-line projection of a curation .fact.json body.

    A fact is meant to be "a tiny, deduped (subject,predicate) record"
    (curation.py docstring), but on disk each fact bundles one COMPLETE redacted
    episode body per same-(subject,predicate) sighting in its `evidence[]` array.
    Injecting that verbatim turns the [known_facts] tier into a dump of raw
    episode bodies (the bulk of the injection bloat). The agent only needs the
    fact's signal — subject/predicate/object/count/ts — never the evidence
    bodies (which stay on disk for audit/curation).

    Defensive by construction: a body that is not parseable JSON, or is JSON but
    not a fact record (no `subject` key), is returned UNCHANGED so non-fact long
    entries (.md/.txt, or future record shapes) inject as-is. Never raises.
    """
    try:
        fact = json.loads(content)
    except (ValueError, TypeError):
        return content  # non-JSON long entry (.md/.txt): inject verbatim
    if not isinstance(fact, dict) or "subject" not in fact:
        return content  # JSON but not a fact record — pass through unchanged
    subject = fact.get("subject", "")
    predicate = fact.get("predicate", "")
    obj = fact.get("object", "")
    count = fact.get("count", "")
    ts = fact.get("ts", "")
    return f"{subject} — {predicate}: {obj} (count {count}, last {ts})"


# ---------------------------------------------------------------------------
# Store layout
# ---------------------------------------------------------------------------

def _host_root(event: dict) -> Optional[Path]:
    """Return the host repo root, or None when it cannot be resolved.

    The one canonical store-root resolver shared by every file-writing module
    (memory_store, retrieval, reflection, curation).  Resolution order is
    strictly CLAUDE_PROJECT_DIR -> event['cwd'] -> None:

      1. CLAUDE_PROJECT_DIR — the canonical source, exported into every hook
         process by the harness.
      2. event['cwd'] — a fallback for harness builds that do not export the
         env var but do carry the launching cwd in the event payload.
      3. None — no os.getcwd() fallback.  A missing root is a UNIFORM silent
         no-op across all four modules, never a scatter to an arbitrary cwd and
         never a raise (which would crash the un-wrapped inject path and violate
         the never-raise / always-exit-0 invariant).
    """
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd")
    if not project_dir:
        return None
    return Path(project_dir)


# A store directory segment is ONE safe path component: letters, digits, dash,
# underscore, dot, and the plugin-namespace COLON.  The colon is REQUIRED: the
# harness namespaces a plugin-provided agent as "<plugin>:<agent>" (e.g.
# "delivery-chain:frontend-engineer"), so the live agent_type carries a `:` and
# rejecting it would silently disable the per-agent store for every real install.
# A `/`, `\`, or a `..` parent segment is still excluded, so a crafted agent_type
# can never traverse out of .claude/agent-memory/.
_AGENT_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_.:-]+$")


def safe_agent_segment(agent_type) -> Optional[str]:
    """Return agent_type when it is a single safe path segment, else None.

    The one place the agent_type→directory rule lives, shared by every store
    resolver (memory_store, reflection, retrieval, curation, patterns) so the
    traversal guard cannot drift between them.  Accepts the plugin-namespaced
    form ("delivery-chain:frontend-engineer") — the colon is not a path
    separator — but rejects any value with a `/`, `\\`, or a `..` segment (or a
    lone `.`/`..`).  A None return degrades to the SAME uniform no-op as a
    missing host root — never a write/read outside the store, never a raise.
    """
    if not isinstance(agent_type, str):
        return None
    if not _AGENT_SEGMENT_RE.match(agent_type):
        return None
    if ".." in agent_type or agent_type in (".", ".."):
        return None
    return agent_type


def _store_root(event: dict) -> Optional[Path]:
    """Return the per-agent store root, or None when the host root is absent.

    Composes the shared _host_root resolver with this agent's sub-path.  A None
    host root — or an agent_type that is not a safe single path segment —
    propagates as a None store root, so callers degrade to a no-op instead of
    writing under an arbitrary cwd or traversing out of the store.
    """
    host_root = _host_root(event)
    if host_root is None:
        return None
    agent = safe_agent_segment(event.get("agent_type", "unknown"))
    if agent is None:
        return None
    return host_root / ".claude" / "agent-memory" / agent


def _ensure_store(root: Path) -> None:
    """Create the episodic/ sub-dir on first use.

    long/ is created by the curation writer (curation.py) and contextual/ by
    retrieval._save_index, each on their own first write — so only episodic/ is
    created here to avoid phantom empty dirs before those writers have run.
    """
    (root / "episodic").mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Inject memory (SubagentStart)
# ---------------------------------------------------------------------------

def assemble_injection_blocks(event: dict) -> tuple[list[str], set[str]]:
    """Return the ordered [tag]\\nbody blocks to inject and their fingerprints.

    Single source of truth for what SubagentStart emits: the caller joins the
    returned blocks for additionalContext, and the returned fingerprint set
    covers exactly those blocks (long/ + episodic/) so a later enrichment tier
    can dedup ranked episodes against what was actually emitted — the unknown-
    skip and the long/-already-curated dedup are honored by construction.

    Each block is one atomic list element ("[tag]\\n" + the file's full body),
    so a body containing a blank line never fragments into a tagged head and an
    untagged tail.  Longa/ (curated) entries are always included; episodica/
    entries are capped at MAX_INJECTED_EPISODES (most-recent first, by filename).
    """
    root = _store_root(event)
    blocks: list[str] = []
    fingerprints: set[str] = set()

    # No resolvable host root → uniform silent no-op (no scatter, no raise).
    if root is None:
        return blocks, fingerprints

    # Include long/ (curated) entries, capped at MAX_INJECTED_FACTS (most-recent
    # first by filename) so the hot injection cost cannot grow without bound as
    # the KB accumulates. Each .fact.json is injected as a COMPACT projection
    # (subject/predicate/object/count/ts), never its raw evidence bodies; non-fact
    # entries (.md/.txt) pass through verbatim. Collect fingerprints so episodic
    # blocks already curated verbatim — and bodies bundled inside a fact's
    # evidence[] — are not injected again.
    long_fingerprints: set[str] = set()
    long_dir = root / "long"
    if long_dir.is_dir():
        long_entries = sorted(
            e for e in long_dir.iterdir()
            if e.is_file() and e.suffix in (".md", ".txt", ".json")
        )
        # Newest filenames sort last; keep the most recent MAX_INJECTED_FACTS.
        long_entries = long_entries[-MAX_INJECTED_FACTS:]
        for entry in long_entries:
            try:
                content = entry.read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if not content:
                continue
            # Fingerprint the FULL raw body (not the projection) so the cross-tier
            # dedup key against the source episodic file stays stable.
            fingerprint = _fingerprint(content)
            long_fingerprints.add(fingerprint)
            fingerprints.add(fingerprint)
            # Bug 1: also fingerprint each evidence body bundled inside a fact, so
            # a later episodic file whose body matches is suppressed. A fact file
            # wraps N episode bodies in evidence[]; without this, the per-episode
            # dedup never fires (the whole-file fingerprint can never equal a bare
            # episode body). Defensive: non-JSON / non-evidence entries no-op.
            try:
                fact = json.loads(content)
                if isinstance(fact, dict):
                    for ev in fact.get("evidence", []):
                        if isinstance(ev, str):
                            ev_fp = _fingerprint(ev)
                            long_fingerprints.add(ev_fp)
                            fingerprints.add(ev_fp)
            except (ValueError, TypeError):
                pass  # non-JSON long entry — no embedded evidence to dedup
            # Bug 2: inject the compact projection of a .fact.json; non-fact
            # entries (and unparseable JSON) pass through unchanged.
            projected = _project_fact(content)
            blocks.append(
                f"[{_INJECT_LABELS['long']}] [long/{entry.name}]\n{projected}"
            )

    # Include only the N most-recent episodic/ entries to bound context size.
    # Skip any entry whose content is already present in long/ (verbatim copy
    # written by curation) — injecting it twice doubles the payload for no gain.
    episodic_dir = root / "episodic"
    if episodic_dir.is_dir():
        episode_entries = sorted(
            (e for e in episodic_dir.iterdir()
             if e.is_file() and e.suffix in (".md", ".txt", ".json")),
            key=lambda e: e.name,
        )
        # Newest filenames sort last (timestamps are lexicographically ordered).
        recent_episodes = episode_entries[-MAX_INJECTED_EPISODES:]
        for entry in recent_episodes:
            try:
                content = entry.read_text(encoding="utf-8").strip()
                if not content or _fingerprint(content) in long_fingerprints:
                    continue
                # Schema-version migration: a record carrying an UNRECOGNIZED
                # stamp is from a newer (or corrupt) store format and is treated
                # as absent (skipped). An UNSTAMPED (old) episode parses None ->
                # allowed, so pre-stamp episodes still inject leniently.
                stamp = config.parse_schema_version(content)
                if stamp is not None and not config.is_recognized_schema_version(stamp):
                    continue
                parsed_ep = parse_status_block(content)
                if parsed_ep:
                    ep_task = (parsed_ep.get("taskId") or "").lower()
                    ep_status = (parsed_ep.get("status") or "").lower()
                    if ep_task == "unknown" or ep_status == "unknown":
                        continue
                blocks.append(
                    f"[{_INJECT_LABELS['episodic']}] [episodic/{entry.name}]\n{content}"
                )
                fingerprints.add(_fingerprint(content))
            except OSError:
                pass

    return blocks, fingerprints


def inject_memory(event: dict) -> dict:
    """Return a SubagentStart output dict with additionalContext from disk.

    Missing or empty memory yields an empty additionalContext without error.
    Longa/ (curated) entries are always included.  Episodica/ entries are capped
    at MAX_INJECTED_EPISODES (most-recent first, sorted by filename).
    """
    blocks, _ = assemble_injection_blocks(event)
    additional_context = "\n\n".join(blocks) if blocks else ""

    return {
        "hookSpecificOutput": {
            "hookEventName": "SubagentStart",
            "additionalContext": additional_context,
        }
    }


# ---------------------------------------------------------------------------
# Status-block parser
# ---------------------------------------------------------------------------

# TOON tabular array-of-objects header, e.g. `gatesRun[]{cmd,exit,...}:` — must be
# tried BEFORE the plain-list and object forms, which would otherwise miss it and
# let the line fall through into the preceding list field.
_LISTOBJ_FIELD_RE = re.compile(r"^(\w+)\[\]\{[^}]*\}:\s*(.*)$")
_LIST_FIELD_RE = re.compile(r"^(\w+)\[\]:\s*(.*)$")
_OBJECT_FIELD_RE = re.compile(r"^(\w+)\{([^}]*)\}:\s*(.*)$")
_SCALAR_FIELD_RE = re.compile(r"^(\w+):\s*(.+)$")
# A bare `key:` header with NO value (e.g. `notes:` alone). Matched AFTER the
# list/object/scalar forms (which all carry a value or a [] / {} delimiter) and
# BEFORE the list-item fallback, so it is recorded as an empty scalar and closes
# any open list instead of being mis-appended as a spurious list item (L-2).
_BARE_FIELD_RE = re.compile(r"^(\w+):\s*$")


def _normalize_list_item(stripped: str) -> str:
    """Return a continuation line's bare list-item value, or '' to ignore it.

    The live producer emits Markdown list items ('- path') and some legacy
    blocks wrap items in angle brackets ('<path>').  Strip a leading '- '
    (and the legacy '<' / '<…>' wrapper) so the stored value is the bare path;
    a line that is only a dash (no value) is ignored — returned as '' so the
    caller never appends an empty-string item.
    """
    if stripped == "-":
        return ""
    if stripped.startswith("- "):
        stripped = stripped[2:].strip()
    elif stripped.startswith("<"):
        stripped = stripped[1:].strip()
        if stripped.endswith(">"):
            stripped = stripped[:-1].strip()
    return stripped


def _open_list_field(result: dict, key: str, value: str) -> None:
    """Record a list-field header, EXTENDING an already-open list of the same key.

    A re-declared `foo[]:` header (a wrapped or re-stated block) used to RESET the
    list and silently drop the items already accumulated under it (H-08); instead
    the inline value, if any, is appended to the existing list so no item is lost.
    """
    existing = result.get(key)
    if isinstance(existing, list):
        if value:
            existing.append(value)
    else:
        result[key] = [value] if value else []


def _set_scalar_field(result: dict, key: str, value: str) -> Optional[str]:
    """Record a scalar/object field; return the new current_list_key.

    Normal case: store the scalar and close any open list (return None). But when
    `key` already maps to a LIST (a scalar line re-declaring an open list field,
    e.g. `gatesRun: x` after `gatesRun[]:`), the value is absorbed as another list
    item and the list type is preserved — rather than silently flipping the field
    from a list to a string and discarding the accumulated items (H-08). The list
    stays open so subsequent `- item` continuations still extend it.
    """
    existing = result.get(key)
    if isinstance(existing, list):
        if value:
            existing.append(value)
        return key
    result[key] = value
    return None


def parse_status_block(text: str) -> Optional[dict]:
    """Parse a TOON-style status block and return a dict, or None if invalid.

    Accepts the status-block contract returned by dispatched subagents:
        taskId, status, objective, filesTouched[], commit{sha,message,paths[]},
        gatesRun[]{cmd,exit,duration_ms,summary},
        acVerification[]{ac,test,passed}, specDrift, notes
    """
    if not text or not text.strip():
        return None

    result: dict = {}
    lines = text.strip().splitlines()
    current_list_key: Optional[str] = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            current_list_key = None
            continue

        m_listobj = _LISTOBJ_FIELD_RE.match(stripped)
        if m_listobj:
            _open_list_field(result, m_listobj.group(1), m_listobj.group(2).strip())
            current_list_key = m_listobj.group(1)
            continue

        m_list = _LIST_FIELD_RE.match(stripped)
        if m_list:
            _open_list_field(result, m_list.group(1), m_list.group(2).strip())
            current_list_key = m_list.group(1)
            continue

        m_obj = _OBJECT_FIELD_RE.match(stripped)
        if m_obj:
            current_list_key = _set_scalar_field(result, m_obj.group(1), m_obj.group(3).strip())
            continue

        m_scalar = _SCALAR_FIELD_RE.match(stripped)
        if m_scalar:
            current_list_key = _set_scalar_field(result, m_scalar.group(1), m_scalar.group(2).strip())
            continue

        # A bare `key:` (no value) closes any open list and records an empty
        # scalar — so e.g. `notes:` after an open filesTouched[] is the (empty)
        # notes field, never a spurious filesTouched item that also drops the
        # real field (L-2). Bracketed/braced headers matched earlier are unaffected.
        # If the bare key re-declares an ALREADY-open list of the same name, the
        # accumulated list is kept (not clobbered to "") — see _set_scalar_field.
        m_bare = _BARE_FIELD_RE.match(stripped)
        if m_bare:
            key = m_bare.group(1)
            if isinstance(result.get(key), list):
                current_list_key = None
            else:
                result[key] = ""
                current_list_key = None
            continue

        if current_list_key:
            item = _normalize_list_item(stripped)
            if item:
                result[current_list_key].append(item)

    if not result:
        return None

    return result


# Fence that wraps the producer's status block, e.g. ```status … ```. Sliced out
# in preference to the surrounding prose; absent fence → the whole text is used.
_STATUS_FENCE_RE = re.compile(
    r"```status[^\n]*\n(.*?)\n?```",
    re.DOTALL,
)


def _slice_fenced_status(text: str) -> str:
    """Return the body of the first ```status fenced region, else the whole text.

    The live producer wraps its status block in a ```status … ``` fence inside a
    larger assistant message; slicing the fence keeps the surrounding prose out
    of the persisted episode.  Legacy/unfenced messages carry the status block
    raw, so a missing fence falls back to the whole text unchanged.
    """
    match = _STATUS_FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()


def _assistant_text_from_entry(entry: dict) -> Optional[str]:
    """Return the assistant text of one transcript entry, or None if not one.

    Handles both transcript shapes: the live harness nests role/content under
    `entry['message']` with content as a list of typed blocks (text picked from
    type=='text' blocks), and the legacy flat shape carries role/content at the
    top level.  Non-assistant entries and entries with no text block yield None.
    """
    message = entry.get("message")
    source = message if isinstance(message, dict) else entry
    if source.get("role") != "assistant":
        return None

    content = source.get("content", "")
    if isinstance(content, str):
        return content if content.strip() else None
    if isinstance(content, list):
        texts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        joined = "\n".join(t for t in texts if t.strip())
        return joined if joined.strip() else None
    return None


def _extract_status_block_text(event: dict) -> Optional[str]:
    """Pull the raw status-block text from the SubagentStop event.

    Walks the transcript at `transcript_path`, picking the LAST assistant
    message (the live harness nests it under message.content[] type-text blocks;
    the legacy flat role/content shape is also handled), then slices the fenced
    ```status region from it.  `last_assistant_message` is used opportunistically
    when present but is never the sole path — it is not a guaranteed hook field.
    Malformed or user-only input yields None and never raises, so the hook exits
    0.  Never exec/eval content.
    """
    last_msg = event.get("last_assistant_message", "")
    if isinstance(last_msg, str) and last_msg.strip():
        return _slice_fenced_status(last_msg)

    transcript_path = event.get("transcript_path", "")
    if not transcript_path:
        return None

    expanded = os.path.expanduser(transcript_path)
    try:
        path = Path(expanded)
        if not path.is_file():
            return None
        lines = path.read_text(encoding="utf-8").splitlines()
        for raw in reversed(lines):
            raw = raw.strip()
            if not raw:
                continue
            try:
                entry = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(entry, dict):
                continue
            text = _assistant_text_from_entry(entry)
            if text:
                return _slice_fenced_status(text)
    except OSError:
        pass

    return None


# ---------------------------------------------------------------------------
# Persist episode (SubagentStop)
# ---------------------------------------------------------------------------

# A filesTouched entry that is itself the parsed commit object (e.g.
# `commit{sha: ..., message: ...}`) must never be persisted as a touched file —
# it belongs under the dedicated commit: field, not in the path list.
_COMMIT_ENTRY_RE = re.compile(r"^commit\s*\{", re.IGNORECASE)


def _relativize(path_str: str, proj: Optional[Path]) -> str:
    """Return `path_str` made repo-relative to `proj`, never absolute on disk.

    An absolute path under the project root is stored as its relative form
    (str(entry.relative_to(proj))); a path already relative, or one outside the
    root, is returned unchanged. A never-absolute-on-disk guarantee, so the
    persisted artefact carries no host-specific path.
    """
    if not proj:
        return path_str
    try:
        candidate = Path(path_str)
        if candidate.is_absolute():
            return str(candidate.relative_to(proj))
    except (ValueError, OSError):
        pass
    return path_str


def _clean_files_touched(files_touched: list, proj: Optional[Path]) -> list:
    """Strip commit objects from filesTouched and make each path repo-relative."""
    cleaned = []
    for entry in files_touched:
        text = str(entry)
        if _COMMIT_ENTRY_RE.match(text.strip()):
            continue
        cleaned.append(_relativize(text, proj))
    return cleaned


def _split_commit(commit_value: str) -> Optional[tuple[str, str]]:
    """Split a flat `sha, message, …` commit string into (sha, message).

    parse_status_block flattens `commit{sha,message,paths[]}: <value>` to the
    bare value string; the declared schema is positional, so the first
    comma-delimited token is the sha and the remainder (minus a trailing paths
    list) is the message. Returns None when there is no usable value.
    """
    value = (commit_value or "").strip()
    if not value:
        return None
    parts = [p.strip() for p in value.split(",")]
    sha = parts[0]
    message = ", ".join(parts[1:]).strip() if len(parts) > 1 else ""
    return sha, message


def atomic_write(path: Path, content: str) -> None:
    """Write `content` to `path` atomically; the staging temp is process-unique.

    The shared atomic-write seam for every memory module (reflection, retrieval,
    curation, patterns import it from here). Each writer stages to its OWN
    `<name>.<pid>.tmp` rather than a fixed `<name>.tmp`, so two concurrent
    same-role SubagentStop processes writing the same target never collide on one
    temp — `write_text` is not atomic, and a shared temp could otherwise hold an
    interleave of both processes' bytes. `os.replace` is atomic, so a reader never
    sees a partial file. The temp is removed if the swap fails, leaving no residue
    and never raising.
    """
    tmp_path = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    # The whole stage+swap is guarded: write_text itself can raise (ENOSPC, a
    # parent dir removed by a concurrent prune, a permission error), and the seam
    # promises to never raise and leave no residue — so a write failure cleans up
    # the temp and returns a no-op rather than propagating out to the caller.
    try:
        tmp_path.write_text(content, encoding="utf-8")
        os.replace(tmp_path, path)
    except OSError:
        try:
            tmp_path.unlink()
        except OSError:
            pass


def _episode_status(content: str) -> str:
    """Return an episode file's lowercased status:, or '' when absent."""
    for line in content.splitlines():
        if line.startswith("status:"):
            return line.split(":", 1)[1].strip().lower()
    return ""


def _prune_episodes(episodic_dir: Path) -> None:
    """Cap episodic/ at MAX_EPISODES, pruning oldest NON-critical files first.

    failed/escalated episodes are exempt and never pruned. Pruning runs only
    when the count strictly EXCEEDS the cap (`>`, not `>=`), so exactly
    MAX_EPISODES on disk is left untouched.
    """
    try:
        files = [f for f in episodic_dir.iterdir() if f.is_file()]
    except OSError:
        return
    if len(files) <= MAX_EPISODES:
        return

    prunable = []
    for f in files:
        try:
            status = _episode_status(f.read_text(encoding="utf-8"))
        except OSError:
            status = ""
        if status not in _CRITICAL_STATUSES:
            prunable.append(f)

    # Oldest first (filenames are timestamp-prefixed, so name sort == time sort).
    prunable.sort(key=lambda f: f.name)
    overflow = len(files) - MAX_EPISODES
    for f in prunable[:overflow]:
        try:
            f.unlink()
        except OSError:
            pass


def persist_episode(event: dict) -> None:
    """Parse the status block and write the full-schema episode to disk.

    Persists the full contract — objective, commit{sha,message}, gatesRun[],
    acVerification[] beyond the original 6 fields — with every value redacted in
    place (never dropped), the commit object kept out of filesTouched, paths
    stored repo-relative, written atomically, and the episodic tier capped.
    Skips gracefully on malformed input; never raises.
    """
    raw_text = _extract_status_block_text(event)
    if not raw_text:
        return

    parsed = parse_status_block(raw_text)
    if not parsed:
        return

    # The status block is the dispatched-persona implementer contract, whose two
    # mandatory identifying fields are taskId and status. parse_status_block is
    # deliberately lenient (any "key: value" line yields a dict), so an agent's
    # free prose — which never emits this contract — can parse to a dict that
    # carries neither field. Persisting it writes a meaningless
    # taskId=unknown/status=unknown episode (junk from a prose-only turn).
    # Require both real fields; otherwise this is not an episode.
    task_id = parsed.get("taskId") or parsed.get("taskid")
    status = parsed.get("status")
    if not task_id or not status:
        return

    root = _store_root(event)
    # No resolvable host root → uniform silent no-op (no scatter to cwd).
    if root is None:
        return

    proj = _host_root(event)

    # Redact every persisted value in place — taskId and status reach BOTH the
    # body and the on-disk filename, so a secret there is masked before either.
    # Never drop: a secret-bearing episode is written once, masked, not discarded.
    safe_task_id = secrets_filter.redact(task_id)
    safe_status = secrets_filter.redact(status)
    safe_notes = secrets_filter.redact(parsed.get("notes", ""))
    safe_files = secrets_filter.redact_all(
        _clean_files_touched(parsed.get("filesTouched", []), proj)
    )
    safe_objective = secrets_filter.redact(parsed.get("objective", ""))
    safe_drift = secrets_filter.redact(parsed.get("specDrift", ""))
    safe_gates = secrets_filter.redact_all(parsed.get("gatesRun", []))
    safe_acs = secrets_filter.redact_all(parsed.get("acVerification", []))
    commit_split = _split_commit(parsed.get("commit", ""))

    episode_lines = [
        config.schema_version_line(),
        f"taskId: {safe_task_id}",
        f"status: {safe_status}",
        f"timestamp: {datetime.now(timezone.utc).isoformat()}",
        f"agent_type: {event.get('agent_type', 'unknown')}",
    ]

    if safe_objective:
        episode_lines.append(f"objective: {safe_objective}")

    if commit_split:
        sha, message = commit_split
        episode_lines.append("commit:")
        episode_lines.append(f"  sha: {secrets_filter.redact(sha)}")
        if message:
            episode_lines.append(f"  message: {secrets_filter.redact(message)}")

    if safe_files:
        episode_lines.append("filesTouched:")
        for f in safe_files:
            episode_lines.append(f"  - {f}")

    if safe_gates:
        episode_lines.append("gatesRun:")
        for g in safe_gates:
            episode_lines.append(f"  - {g}")

    if safe_acs:
        episode_lines.append("acVerification:")
        for ac in safe_acs:
            episode_lines.append(f"  - {ac}")

    if safe_drift:
        episode_lines.append(f"specDrift: {safe_drift}")

    if safe_notes:
        episode_lines.append(f"notes: {safe_notes}")

    episode_content = "\n".join(episode_lines) + "\n"

    _ensure_store(root)
    episodic_dir = root / "episodic"

    # Filename uses the redacted taskId so no raw secret reaches the on-disk name.
    safe_task = re.sub(r"[^a-zA-Z0-9_-]", "_", safe_task_id)

    # Dedup: skip writing when an episode with the same task/status/notes/files
    # already exists.  timestamp: is excluded because it changes on every call.
    incoming_fp = _fingerprint(episode_content)
    for existing in episodic_dir.iterdir():
        if existing.is_file() and safe_task in existing.name:
            try:
                if _fingerprint(existing.read_text(encoding="utf-8")) == incoming_fp:
                    return
            except OSError:
                pass

    # Microsecond timestamp + counter suffix guarantees uniqueness within a
    # single process even if two calls land in the same wall-clock microsecond.
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    # Count existing files for this task to form a deterministic tie-breaker.
    existing_count = sum(
        1 for f in episodic_dir.iterdir()
        if f.is_file() and safe_task in f.name
    )
    filename = f"{ts}_{safe_task}_{existing_count:03d}.txt"
    episode_path = episodic_dir / filename

    atomic_write(episode_path, episode_content)
    _prune_episodes(episodic_dir)
