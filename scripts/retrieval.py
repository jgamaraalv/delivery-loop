from __future__ import annotations
"""Phase-3 semantic retrieval — OpenAI embeddings + local cosine ranking.

Exports:
  rank_fragments(agent_type, objective) -> list[dict]
    Ranks fragments across all three memory tiers — long/ (curated facts),
    episodic/ (raw episodes), and the shared reflection lessons/ — by cosine
    similarity to the *task objective* (most relevant first).  This is the
    objective-ranked path: distinct objectives yield distinct top-K (not a
    role-constant ranking).  Falls back to [] on any error.

Architecture:
  - Vectors are fetched via openai_client.embed (HTTP, text-embedding-3-small).
  - Cosine similarity is computed locally in pure Python (math.sqrt + zip).
  - The vector index is persisted as indice.json under the agent's contextual/
    subdirectory.  It is model-stamped (_embed_model) and lazily rebuilt when a
    fragment changes (mtime-based) or the embed model differs from the stamp.
  - Index keys are repo-relative (str(path.relative_to(project_root))) so the
    index is portable across machines and checkouts.
  - The index is written atomically (temp file + os.replace) so an interrupted
    write never leaves a corrupt indice.json.
  - No local embedding model is loaded at any point.

Supported floor: Python 3.9+ (see memory_store); `from __future__ import
annotations` keeps PEP 585 generics out of evaluated signatures.
"""

import json
import math
from pathlib import Path
from typing import Optional

import config
import openai_client
from memory_store import _host_root, atomic_write, safe_agent_segment
from secrets_filter import redact


# ---------------------------------------------------------------------------
# Scoring constants
# ---------------------------------------------------------------------------

# Minimum cosine similarity a fragment must score against the objective query
# vector to be included in the result.  Trims within the already-computed scored
# set — never raises _TOP_K_RANKED.
#
# Calibrated for text-embedding-3-small, whose cosines run low. Measured against a
# real per-agent store (jurandir / frontend-engineer, 387 indexed fragments): an
# on-topic objective<->fragment pair scores ~0.37-0.43, a same-domain-but-off-topic
# pair ~0.29-0.31, and gibberish ~0.20-0.23. The earlier 0.45 bar sat ABOVE the
# real signal (best on-topic match 0.428) so [relevant_knowledge] never fired
# end-to-end in production. 0.35 sits in the empirical gap between the on-topic
# floor (~0.37) and the off-topic ceiling (~0.31); combined with the _TOP_K_RANKED
# cap it admits the genuinely-relevant fragments while excluding noise. Tune as the
# corpus grows.
SIMILARITY_THRESHOLD = 0.35

# Maximum number of ranked fragments returned by rank_fragments.
_TOP_K_RANKED = 5

# The embed model the index vectors were produced with.  Stamped into the index
# so a model change invalidates the whole index (vectors from different models
# are not comparable) and forces a full rebuild.
EMBED_MODEL = openai_client._EMBED_MODEL


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def _agent_dir(agent_type: str) -> Optional[Path]:
    """Return .claude/agent-memory/<agent_type>/, or None when no host root."""
    host_root = _host_root({})
    if host_root is None:
        return None
    agent = safe_agent_segment(agent_type)
    if agent is None:
        return None
    return host_root / ".claude" / "agent-memory" / agent


def _contextual_dir(agent_type: str) -> Optional[Path]:
    """Return the contextual/ dir for agent_type, or None via env->cwd->None."""
    agent_dir = _agent_dir(agent_type)
    return None if agent_dir is None else agent_dir / "contextual"


def _index_path(contextual: Path) -> Path:
    return contextual / "indice.json"


def _rel_key(entry: Path) -> str:
    """Return the repo-relative index key for a fragment path.

    Keys are persisted relative to the host repo root so the index is portable —
    an absolute key would pin the index to one machine's filesystem and is a
    neverDo.  Falls back to the bare filename when the path is not under the
    project root (defensive; should not happen for in-store fragments).
    """
    host_root = _host_root({})
    if host_root is not None:
        try:
            return str(entry.relative_to(host_root))
        except ValueError:
            pass
    return entry.name


def _fragment_key(fragment: dict) -> str:
    """Return a fragment's index key — its explicit repo-relative `key`, else the
    repo-relative path of its source file.

    Host-doc fragments carry a precomputed `key` (repo-relative path + "#<n>"
    chunk anchor) because one source file yields several chunks; memory-tier
    fragments have no `key` and key on their file path via _rel_key.
    """
    return fragment.get("key") or _rel_key(fragment["path"])


# ---------------------------------------------------------------------------
# Fragment discovery — long/ + episodic/ + lessons/
# ---------------------------------------------------------------------------

_FRAGMENT_SUFFIXES = (".txt", ".md", ".json")


def _read_fragments_from_dir(directory: Optional[Path], tier: str) -> list:
    """Return {path, mtime, text, tier} dicts for every readable file in dir."""
    if directory is None or not directory.is_dir():
        return []
    fragments = []
    for entry in sorted(directory.iterdir()):
        if entry.is_file() and entry.suffix in _FRAGMENT_SUFFIXES:
            try:
                text = entry.read_text(encoding="utf-8").strip()
                if not text:
                    continue
                # Episodic migration gate: skip an episode stamped with an
                # UNRECOGNIZED schema so it is not embedded and ranked into
                # context — mirroring memory_store.assemble_injection_blocks and
                # curation. Unstamped → lenient. Only episodic .txt carries this
                # line stamp; the long/lesson/host-doc tiers are left untouched.
                if tier == "episodic":
                    stamp = config.parse_schema_version(text)
                    if stamp is not None and not config.is_recognized_schema_version(stamp):
                        continue
                fragments.append({
                    "path": entry,
                    "mtime": entry.stat().st_mtime,
                    "text": text,
                    "tier": tier,
                })
            except OSError:
                pass
    return fragments


def _lessons_dir() -> Optional[Path]:
    """Return the shared reflection lessons/ dir (role-agnostic), or None."""
    host_root = _host_root({})
    if host_root is None:
        return None
    return host_root / ".claude" / "reflection_store" / "lessons"


def _load_fragments(agent_type: str) -> list:
    """Return all rankable fragments across long/ + episodic/ + lessons/ + host docs."""
    agent_dir = _agent_dir(agent_type)
    long_dir = None if agent_dir is None else agent_dir / "long"
    episodic_dir = None if agent_dir is None else agent_dir / "episodic"
    return (
        _read_fragments_from_dir(long_dir, "long")
        + _read_fragments_from_dir(episodic_dir, "episodic")
        + _read_fragments_from_dir(_lessons_dir(), "lesson")
        + _load_host_doc_fragments(agent_type)
    )


# ---------------------------------------------------------------------------
# Host-document indexing — operator-curated repo docs as a contextual source
# ---------------------------------------------------------------------------

# The tier label carried into the wire format for an indexed host-doc fragment,
# matching the entrypoint's _LABEL_RANKED so retrieved host knowledge surfaces
# under the [relevant_knowledge] field at SubagentStart.
_HOST_DOC_TIER = "relevant_knowledge"

# An H2 heading line ("## …").  A doc with two or more H2 sections is chunked one
# fragment per section; a doc with no/one H2 is indexed whole-file (it is small).
_H2_PREFIX = "## "


def _host_config_path() -> Optional[Path]:
    """Return the host repo's index.config.json path, or None with no host root."""
    host_root = _host_root({})
    if host_root is None:
        return None
    return host_root / "index.config.json"


def _load_host_doc_config() -> list:
    """Return the configured repo-relative doc paths, or [] when OFF.

    Host-document indexing is OFF unless index.config.json is present and a valid
    JSON object whose "docs" is a list of strings.  A missing file, unreadable
    file, malformed JSON, or wrong shape all fall back to OFF ([]) and NEVER
    raise — an operator's bad config degrades to no host docs, not a crash.
    """
    config_path = _host_config_path()
    if config_path is None or not config_path.is_file():
        return []
    try:
        loaded = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(loaded, dict):
        return []
    docs = loaded.get("docs")
    if not isinstance(docs, list):
        return []
    return [d for d in docs if isinstance(d, str) and d.strip()]


def _chunk_doc(text: str) -> list:
    """Split a doc into fragments: one per H2 when there are ≥2, else whole-file.

    A doc with two or more H2 ("## ") headings is chunked one fragment per H2
    section (the heading line plus its body up to the next H2); content before
    the first H2 is dropped as a preamble.  A doc with no H2 or a single H2 is
    "small" and returned as one whole-file fragment.
    """
    sections = []
    current = None
    for line in text.splitlines():
        if line.startswith(_H2_PREFIX):
            if current is not None:
                sections.append("\n".join(current).strip())
            current = [line]
        elif current is not None:
            current.append(line)
    if current is not None:
        sections.append("\n".join(current).strip())

    sections = [s for s in sections if s]
    if len(sections) >= 2:
        return sections
    whole = text.strip()
    return [whole] if whole else []


def _load_host_doc_fragments(agent_type: str) -> list:
    """Return chunked host-doc fragments labeled relevant_knowledge, or [].

    Reads index.config.json (absent/malformed = OFF), chunks each configured doc
    (one fragment per H2, whole-file if small), and returns fragment dicts whose
    `key` is the doc's repo-relative path plus a "#<n>" chunk anchor — repo-
    relative so the persisted index is portable (an absolute key is a neverDo).
    Each fragment shares the source file's mtime so a doc edit re-embeds all its
    chunks.  Never raises: any failure yields [] (OFF), degrading to the three
    memory tiers alone.
    """
    try:
        host_root = _host_root({})
        if host_root is None:
            return []
        rel_paths = _load_host_doc_config()
        fragments = []
        for rel in rel_paths:
            doc_path = host_root / rel
            if not doc_path.is_file():
                continue
            try:
                text = doc_path.read_text(encoding="utf-8")
                mtime = doc_path.stat().st_mtime
            except OSError:
                continue
            chunks = _chunk_doc(text)
            for i, chunk in enumerate(chunks):
                fragments.append({
                    "path": doc_path,
                    "key": f"{rel}#{i}",
                    "mtime": mtime,
                    "text": chunk,
                    "tier": _HOST_DOC_TIER,
                })
        return fragments
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Index: model-stamped, repo-relative, atomic read-modify-write
# ---------------------------------------------------------------------------

def _empty_index() -> dict:
    return {
        "schema_version": config.SCHEMA_VERSION,
        "_embed_model": EMBED_MODEL,
        "entries": {},
    }


def _load_index(index_path: Path) -> dict:
    """Load indice.json, or return a fresh empty index.

    A missing file, unreadable file, malformed JSON, a stamp that differs from
    the current EMBED_MODEL, OR a missing/absolute/unrecognized schema_version all
    yield a fresh empty index — each forcing a full rebuild. The embed-model
    mismatch invalidates because vectors from a different model are not
    comparable; the schema_version mismatch invalidates because a pre-stamp or
    newer-format index may not match the current entry shape (and its keys may not
    be repo-relative). A rebuild always re-stamps both with the current values.
    """
    if not index_path.is_file():
        return _empty_index()
    try:
        loaded = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _empty_index()
    if not isinstance(loaded, dict):
        return _empty_index()
    if loaded.get("_embed_model") != EMBED_MODEL:
        return _empty_index()
    if not config.is_recognized_schema_version(loaded.get("schema_version")):
        return _empty_index()
    entries = loaded.get("entries")
    if not isinstance(entries, dict):
        return _empty_index()
    return {
        "schema_version": config.SCHEMA_VERSION,
        "_embed_model": EMBED_MODEL,
        "entries": entries,
    }


def _save_index(index_path: Path, index: dict) -> None:
    """Write indice.json atomically via the shared per-writer-unique-temp seam.

    Delegates to memory_store.atomic_write, which stages a process-unique
    `<name>.<pid>.tmp` so two concurrent same-role writers of this single shared
    indice.json never collide on one temp.  An interrupted write leaves the prior
    indice.json untouched (os.replace is atomic on POSIX) and removes the temp,
    leaving no residue.  The directory is created first; a mkdir failure degrades
    to a no-op.
    """
    try:
        index_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    atomic_write(index_path, json.dumps(index))


def _reindex_if_changed(agent_type: str) -> dict:
    """Return the up-to-date index, re-embedding only new or changed fragments.

    The index maps repo-relative fragment key -> {mtime, embedding, text, tier}.
    Re-embeds only fragments whose mtime differs from the stored value.  Prunes
    entries whose source file no longer exists in lockstep with the store.  A
    model-stamp mismatch (handled in _load_index) discards the whole index and
    rebuilds.  Returns the (possibly empty) index without raising on any failure.
    """
    contextual = _contextual_dir(agent_type)
    if contextual is None:
        return _empty_index()

    fragments = _load_fragments(agent_type)
    index_path = _index_path(contextual)
    index = _load_index(index_path)
    entries = index["entries"]

    # Nothing on disk and nothing in index — nothing to do.
    if not fragments and not entries:
        return index

    # Collect only the new/changed fragments, then embed them in ONE batched
    # request (N round-trips → 1). Falls back to per-fragment embed() when the
    # batch path is unavailable (no key → batch returns None fast, or a partial
    # response), which also keeps the per-call embed() seam the tests mock intact.
    pending = [
        frag for frag in fragments
        if (entries.get(_fragment_key(frag)) or {}).get("mtime") != frag["mtime"]
    ]

    changed = False
    if pending:
        # Only attempt the batched network call when a key is actually
        # configured. Without a key embed_many would round-trip to None anyway;
        # gating it here keeps the per-fragment embed() seam authoritative on the
        # keyless/test path (where embed is the single mockable seam) while
        # preserving the one-round-trip batch win whenever a key is present.
        batched = None
        if openai_client.has_api_key():
            batched = openai_client.embed_many([frag["text"] for frag in pending])
        for i, frag in enumerate(pending):
            if batched is not None:
                vector = batched[i]
            else:
                vector = openai_client.embed(frag["text"])
            if vector is None:
                # No key / network down — skip this fragment, don't corrupt index.
                continue
            entries[_fragment_key(frag)] = {
                "mtime": frag["mtime"],
                "embedding": vector,
                "text": frag["text"],
                "tier": frag["tier"],
            }
            changed = True

    # Prune stale entries (fragment file no longer exists) in lockstep.
    live_keys = {_fragment_key(frag) for frag in fragments}
    stale = [k for k in list(entries.keys()) if k not in live_keys]
    if stale:
        for k in stale:
            del entries[k]
        changed = True

    if changed:
        _save_index(index_path, index)

    return index


# ---------------------------------------------------------------------------
# Cosine similarity (pure stdlib — no local model)
# ---------------------------------------------------------------------------

def _cosine(a: list, b: list) -> float:
    """Return cosine similarity in [-1, 1]. Returns 0.0 on zero-length vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(x * x for x in b))
    if mag_a == 0.0 or mag_b == 0.0:
        return 0.0
    return dot / (mag_a * mag_b)


def _score_entries(query_vector: list, index: dict) -> list:
    """Return entries scored by cosine vs query_vector, threshold-filtered,
    sorted descending, capped at _TOP_K_RANKED."""
    scored = []
    for key, entry in index.get("entries", {}).items():
        embedding = entry.get("embedding")
        if not embedding:
            continue
        score = _cosine(query_vector, embedding)
        scored.append({
            "path": key,
            "text": entry.get("text", ""),
            "tier": entry.get("tier", "episodic"),
            "score": score,
        })
    scored.sort(key=lambda x: x["score"], reverse=True)
    scored = [s for s in scored if s["score"] >= SIMILARITY_THRESHOLD]
    return scored[:_TOP_K_RANKED]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def rank_fragments(agent_type: str, objective: str) -> list:
    """Return fragments ranked by cosine similarity to the task OBJECTIVE.

    Ranks across all three tiers — long/ (curated facts), episodic/ (raw
    episodes), and the shared lessons/ pool — by similarity to the objective
    embedding, so two distinct objectives yield distinct top-K (not a
    role-constant ranking).  Fragments scoring
    below SIMILARITY_THRESHOLD are dropped; at most _TOP_K_RANKED are returned.

    The objective is redacted before embedding so a secret in the dispatch goal
    never crosses the network boundary as plaintext.

    Falls back to [] on any failure (missing env, no key, network down) and
    never raises — the hook degrades to the deterministic base context.
    """
    try:
        safe_objective = redact(objective)
        query_vector = openai_client.embed(safe_objective)
        if query_vector is None:
            return []

        index = _reindex_if_changed(agent_type)
        if not index.get("entries"):
            return []

        return _score_entries(query_vector, index)

    except Exception:
        return []
