# Repository layout

## Plugin manifest and configuration

- `.claude-plugin/plugin.json` — the manifest. **Agents must be listed here explicitly** (one path
  per agent); the `skills` field points at the whole `./.claude/skills/` dir so skills are
  auto-discovered. If you add an agent, add its path to this file or it won't load. The standard
  `./hooks/hooks.json` (which wires the agent-memory hooks) is **auto-loaded by the harness** —
  the manifest must NOT reference it (`manifest.hooks` is for *additional* hook files only;
  re-referencing the standard file is a duplicate-load hard error at install).
- `.mcp.json` — bundled MCP servers (currently `context7` for live library docs).

## Agent memory and hooks

- `hooks/hooks.json` — plugin hook config. Wires the agent-memory `SubagentStart` (inject) and
  `SubagentStop`/`Stop` (persist) hooks, each invoking the Python sidecar via `${CLAUDE_PLUGIN_ROOT}`
  (see the agent-memory convention in CLAUDE.md). The `SubagentStart`/`SubagentStop` matchers list the
  seven frontend agents by name — and, as an alternation, every other dispatched agent too (the
  full set spans frontend + backend, not only the frontend seven); keep them in
  sync with the manifest (parity is enforced by `test_hooks_coverage.py`, so the matcher
  alternation and the manifest agent list must stay equal — never prune the alternation down to
  seven).

## Python sidecar runtime

- `scripts/` — the bundled stdlib-only Python sidecar: `agent_memory_hook.py` (the hook entrypoint
  orchestrating the 5 `SubagentStop` phases) plus its leaf modules — `config.py` (host-tunable caps
  + `schema_version`), `secrets_filter.py` (the value-level `redact()`/`redact_all()` engine),
  `memory_store.py` (episodic persist + inject), `reflection.py` (the lesson gate), `retrieval.py`
  (objective-ranked embedding index), `curation.py` (the `(subject,predicate)` long-tier Fact KB),
  `patterns.py` (K≥3 pattern detection), and `openai_client.py` (the urllib OpenAI seam) — plus
  `smoke_subagent_start.py` (phase-0 smoke hook). Also `validate_toon.py` (the TOON linter) and
  `secret_scan.sh` — the static-gate secret scanner: it fails the gate on a committed key VALUE
  (`ctx7sk-…`/`sk-…`/PEM header — never the bare `OPENAI_API_KEY` NAME, which is legit everywhere),
  with a `.secretscanallow` of audited token/`path:` exceptions (detector test fixtures + the known
  `.mcp.json` leak pending rotation).

## Skills and agents

- `.claude/skills/<name>/SKILL.md` — one skill per directory; `frontend-delivery-loop` is the
  orchestrator, the rest are the frontend/support skills its agents preload (cypress-*, playwright-*,
  react-*, ui-ux-pro-max, accessibility-a11y, css-architecture, components-composition-patterns,
  core-web-vitals, figma-code-connect, frontend-fundamentals, mermaid-diagrams,
  pro-state-machine, spec-driven, system-design, …).
- `.claude/agents/frontend/*.md` — the seven dispatched frontend personas (see CLAUDE.md for details).
