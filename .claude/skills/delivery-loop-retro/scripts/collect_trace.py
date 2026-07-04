#!/usr/bin/env python3
"""Collect the tracing evidence a delivery-loop retro needs, deterministically.

The retro that runs this skill is usually the same session that just drove a
delivery loop, so it already *remembers* most of what happened. This script's job
is the part memory is bad at: pinning the exact session id, the transcript path,
and a precise per-subagent roster with real token/duration/tool-use numbers
pulled from the harness transcript — plus the persisted episode for each persona.

It is stdlib-only (matching this repo's no-deps rule) and best-effort: a missing
file or an odd line never aborts the run, it just narrows the evidence. Output is
Markdown by default (drop it straight into the report's trace section); pass
--json for the machine-readable summary.

Usage:
  python3 collect_trace.py [--cwd PATH] [--session ID] [--project-dir PATH]
                           [--memory-root PATH] [--since-min N] [--json]

Defaults: --cwd = $PWD (the host repo), newest transcript in that project's
Claude history, agent-memory under <cwd>/.claude/agent-memory.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

CLAUDE_PROJECTS = os.path.expanduser("~/.claude/projects")
LOOP_SKILLS = {
    "frontend-delivery-loop",
    "backend-delivery-loop",
    "fullstack-delivery-loop",
}


def munge(path: str) -> str:
    """Reproduce Claude Code's project-dir name: every '/' and '.' becomes '-'."""
    return re.sub(r"[/.]", "-", os.path.abspath(path))


def find_project_dir(cwd: str, override: str | None) -> str | None:
    if override:
        return override if os.path.isdir(override) else None
    guess = os.path.join(CLAUDE_PROJECTS, munge(cwd))
    if os.path.isdir(guess):
        return guess
    # Fallback: scan every project dir and match the cwd recorded inside a transcript.
    if not os.path.isdir(CLAUDE_PROJECTS):
        return None
    target = os.path.abspath(cwd)
    best = None
    for name in os.listdir(CLAUDE_PROJECTS):
        d = os.path.join(CLAUDE_PROJECTS, name)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d), reverse=True)[:1]:
            if not fn.endswith(".jsonl"):
                continue
            try:
                with open(os.path.join(d, fn)) as fh:
                    for line in fh:
                        rec = json.loads(line)
                        if rec.get("cwd") == target:
                            return d
                        break
            except Exception:
                pass
    return best


def pick_transcript(project_dir: str, session: str | None) -> str | None:
    if session:
        p = os.path.join(project_dir, f"{session}.jsonl")
        return p if os.path.isfile(p) else None
    jsonls = [
        os.path.join(project_dir, f)
        for f in os.listdir(project_dir)
        if f.endswith(".jsonl")
    ]
    if not jsonls:
        return None
    return max(jsonls, key=os.path.getmtime)


def iter_records(path: str):
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except Exception:
                continue


def parse_transcript(path: str) -> dict:
    session_id = None
    cwd = None
    git_branch = None
    version = None
    attribution = {}  # skill -> count
    tool_calls = {}  # tool name -> count
    dispatches = []  # one per completed Agent/Task dispatch
    desc_by_tooluse = {}  # toolUseId -> description
    timestamps = []

    for rec in iter_records(path):
        session_id = rec.get("sessionId") or session_id
        cwd = rec.get("cwd") or cwd
        git_branch = rec.get("gitBranch") or git_branch
        version = rec.get("version") or version
        if rec.get("attributionSkill"):
            attribution[rec["attributionSkill"]] = attribution.get(rec["attributionSkill"], 0) + 1
        if rec.get("timestamp"):
            timestamps.append(rec["timestamp"])

        result_tool_use_id = None
        msg = rec.get("message")
        if isinstance(msg, dict) and isinstance(msg.get("content"), list):
            for blk in msg["content"]:
                if not isinstance(blk, dict):
                    continue
                if blk.get("type") == "tool_use":
                    name = blk.get("name") or "?"
                    tool_calls[name] = tool_calls.get(name, 0) + 1
                    if name in ("Agent", "Task") and blk.get("id"):
                        desc_by_tooluse[blk["id"]] = (blk.get("input") or {}).get("description")
                elif blk.get("type") == "tool_result" and blk.get("tool_use_id"):
                    # The record carrying a tool_result also carries its toolUseResult;
                    # this id links the dispatch back to its description.
                    result_tool_use_id = blk["tool_use_id"]

        tur = rec.get("toolUseResult")
        if isinstance(tur, dict) and tur.get("agentType") and "totalTokens" in tur:
            stats = tur.get("toolStats") or {}
            if isinstance(stats, dict):
                tool_breakdown = {
                    k: (v.get("count") if isinstance(v, dict) else v)
                    for k, v in stats.items()
                }
            else:
                tool_breakdown = {}
            dispatches.append(
                {
                    "agentType": tur.get("agentType"),
                    "agentId": tur.get("agentId"),
                    "status": tur.get("status"),
                    "model": tur.get("resolvedModel"),
                    "totalTokens": tur.get("totalTokens"),
                    "totalDurationMs": tur.get("totalDurationMs"),
                    "totalToolUseCount": tur.get("totalToolUseCount"),
                    "toolBreakdown": tool_breakdown,
                    "description": desc_by_tooluse.get(result_tool_use_id),
                }
            )

    timestamps.sort()
    return {
        "session_id": session_id,
        "transcript": path,
        "cwd": cwd,
        "git_branch": git_branch,
        "version": version,
        "attribution_skills": attribution,
        "tool_calls": tool_calls,
        "dispatches": dispatches,
        "started": timestamps[0] if timestamps else None,
        "ended": timestamps[-1] if timestamps else None,
    }


def detect_loop(info: dict) -> str | None:
    for skill in info["attribution_skills"]:
        base = skill.split(":")[-1]
        if base in LOOP_SKILLS:
            return base
    types = {d["agentType"] or "" for d in info["dispatches"]}
    has_fe = any("frontend" in t or "cypress" in t or "playwright" in t or "ui-ux" in t for t in types)
    has_be = any("backend" in t or "postman" in t or "database" in t or "websocket" in t or "security" in t for t in types)
    if has_fe and has_be:
        return "fullstack-delivery-loop"
    if has_fe:
        return "frontend-delivery-loop"
    if has_be:
        return "backend-delivery-loop"
    return None


def collect_episodes(memory_root: str, lo_epoch: float | None, hi_epoch: float | None) -> list[dict]:
    out = []
    if not os.path.isdir(memory_root):
        return out
    for agent in sorted(os.listdir(memory_root)):
        epdir = os.path.join(memory_root, agent, "episodic")
        if not os.path.isdir(epdir):
            continue
        for fn in sorted(os.listdir(epdir)):
            if not fn.endswith(".txt"):
                continue
            full = os.path.join(epdir, fn)
            try:
                mtime = os.path.getmtime(full)
            except OSError:
                continue
            if lo_epoch and mtime < lo_epoch:
                continue
            if hi_epoch and mtime > hi_epoch:
                continue
            fields = {}
            try:
                with open(full) as fh:
                    for line in fh:
                        if ":" in line and not line.startswith(" "):
                            k, _, v = line.partition(":")
                            if k.strip() in ("taskId", "status", "objective", "specDrift", "timestamp"):
                                fields[k.strip()] = v.strip()
            except Exception:
                pass
            out.append({"agent": agent, "file": full, **fields})
    out.sort(key=lambda e: e.get("timestamp", ""))
    return out


def fmt_int(n) -> str:
    return f"{n:,}" if isinstance(n, int) else "—"


def to_markdown(info: dict, loop: str | None, episodes: list[dict]) -> str:
    L = []
    L.append("### Trace index (auto-collected)\n")
    L.append(f"- **Session id:** `{info['session_id'] or 'unknown'}`")
    L.append(f"- **Transcript:** `{info['transcript']}`")
    L.append(f"- **Host repo (cwd):** `{info['cwd'] or '?'}`  ·  **branch:** `{info['git_branch'] or '?'}`")
    L.append(f"- **Detected loop:** `{loop or 'undetermined — confirm manually'}`")
    if info["attribution_skills"]:
        skills = ", ".join(f"`{k}` ×{v}" for k, v in info["attribution_skills"].items())
        L.append(f"- **Skills attributed in session:** {skills}")
    L.append(f"- **Window:** {info['started'] or '?'} → {info['ended'] or '?'}")
    tc = info["tool_calls"]
    L.append(
        f"- **Orchestrator tool calls:** Agent ×{tc.get('Agent', 0) + tc.get('Task', 0)}, "
        f"AskUserQuestion ×{tc.get('AskUserQuestion', 0)}, SendMessage ×{tc.get('SendMessage', 0)}, "
        f"Bash ×{tc.get('Bash', 0)}"
    )

    d = info["dispatches"]
    tot_tok = sum(x["totalTokens"] for x in d if isinstance(x["totalTokens"], int))
    L.append(f"\n**Subagent dispatches:** {len(d)} completed · ≈{fmt_int(tot_tok)} subagent tokens\n")
    if d:
        L.append("| # | Persona | Status | Tokens | Duration | Tool calls | Task |")
        L.append("|---|---|---|---|---|---|---|")
        for i, x in enumerate(d, 1):
            dur = x["totalDurationMs"]
            dur_s = f"{dur/1000:.0f}s" if isinstance(dur, (int, float)) else "—"
            L.append(
                f"| {i} | `{x['agentType']}` | {x['status'] or '—'} | "
                f"{fmt_int(x['totalTokens'])} | {dur_s} | "
                f"{x['totalToolUseCount'] if x['totalToolUseCount'] is not None else '—'} | "
                f"{(x['description'] or '').replace(chr(124), '/')[:60]} |"
            )

    if episodes:
        L.append(f"\n**Persisted episodes (agent-memory):** {len(episodes)} in window\n")
        L.append("| Agent | status | drift | episode file |")
        L.append("|---|---|---|---|")
        for e in episodes:
            L.append(
                f"| `{e['agent']}` | {e.get('status', '—')} | "
                f"{(e.get('specDrift', '—') or '—')[:40].replace(chr(124), '/')} | "
                f"`{os.path.basename(e['file'])}` |"
            )
        # memory root = parent of <agent>/episodic/<file>.txt → three dirnames up
        mem_root = os.path.dirname(os.path.dirname(os.path.dirname(episodes[0]["file"])))
        L.append(f"\n_Episode dir: `{mem_root}/<agent>/episodic/`_")
    else:
        L.append("\n_No persisted episodes found in window (the memory hook may be off, or `$OPENAI_API_KEY` unset — deterministic persist still runs; check `<repo>/.claude/agent-memory/`)._")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cwd", default=os.getcwd())
    ap.add_argument("--session")
    ap.add_argument("--project-dir")
    ap.add_argument("--memory-root")
    ap.add_argument("--since-min", type=int, default=30,
                    help="slack in minutes added on each side of the session window when "
                         "scoping episodes (default 30). If the transcript has no timestamps, "
                         "falls back to 'episodes touched in the last N minutes'.")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    project_dir = find_project_dir(args.cwd, args.project_dir)
    if not project_dir:
        print(f"ERROR: no Claude project history for cwd {args.cwd!r}", file=sys.stderr)
        return 2
    transcript = pick_transcript(project_dir, args.session)
    if not transcript:
        print(f"ERROR: no transcript in {project_dir}", file=sys.stderr)
        return 2

    info = parse_transcript(transcript)
    loop = detect_loop(info)

    memory_root = args.memory_root or os.path.join(args.cwd, ".claude", "agent-memory")
    # Scope episodes to the session window [started, ended] with a small slack, so
    # the roster reflects THIS loop and not every episode the repo ever persisted.
    lo_epoch = hi_epoch = None
    slack = (args.since_min or 0) * 60
    def _epoch(ts):
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except Exception:
            return None
    if info.get("started"):
        s = _epoch(info["started"])
        lo_epoch = (s - slack) if s else None
    if info.get("ended"):
        e = _epoch(info["ended"])
        hi_epoch = (e + slack) if e else None
    if lo_epoch is None and args.since_min:
        lo_epoch = datetime.now(timezone.utc).timestamp() - args.since_min * 60
    episodes = collect_episodes(memory_root, lo_epoch, hi_epoch)

    if args.json:
        print(json.dumps({"detected_loop": loop, **info, "episodes": episodes}, indent=2))
    else:
        print(to_markdown(info, loop, episodes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
