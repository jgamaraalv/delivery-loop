# Evidence sources — where every retro signal lives

Read this before judging the run. It maps each thing you need to claim to the place
on disk (or in your live memory) that proves it, and gives the file map you target in
Step 3. The collector (`scripts/collect_trace.py`) automates the tedious parts; this
doc is for the evidence the collector can't summarize — the *why* behind the numbers.

## Table of contents

1. The session transcript (the ground truth)
2. The agent-memory episodes (each persona's own account)
3. The collector, and what each field means
4. OpenSpec change + vault artefacts (what the loop was building against)
5. The file map — which file carries which behaviour (your Step-3 targets)
6. Reading list per axis (a checklist)

---

## 1. The session transcript

Claude Code logs every session as JSONL at:

```
~/.claude/projects/<munged-cwd>/<sessionId>.jsonl
```

`<munged-cwd>` is the host repo's absolute path with every `/` and `.` replaced by `-`
(so `/Users/me/app` → `-Users-me-app`). The collector resolves this for you; you rarely
open the raw file, but when you need the *content* of a specific dispatch, this is where
it is.

Per-line shape that matters:

- **`sessionId`, `cwd`, `gitBranch`, `version`, `timestamp`** — session identity and the
  window. The session id and transcript path are part of your deliverable.
- **`attributionSkill`** — which skill the harness credited for a turn. A high count of
  `…:frontend-delivery-loop` is how you confirm which loop ran (the collector uses this).
- **`message.content[]` `tool_use` blocks** — every orchestrator action. `name: "Agent"`
  (or `"Task"`) with `input.subagent_type` + `input.description` + `input.prompt` is a
  **dispatch**; the prompt shows *exactly what the orchestrator told that persona* — read
  it when a dispatch went wrong to see whether the brief was thin, over-broad, or missing
  context. `AskUserQuestion` blocks are the human-interrupt points. `SendMessage` blocks
  are resumes of an existing subagent (context-preserving re-engagement).
- **`toolUseResult`** (on the matching result line) — for a dispatch this carries the
  gold: `agentType`, `status`, `totalTokens`, `totalDurationMs`, `totalToolUseCount`,
  `toolStats` (per-tool counts — this is how you spot a persona that ran Bash 60 times or
  re-Read the same files), `resolvedModel`, and **`content`** = the subagent's full final
  return. The return content is your single richest qualitative source: the reviewer's
  findings, the driver's pass/fail verdict and evidence, the fixer's status block.

The collector reduces all of this to the Trace index table; go back to the raw
`content`/`prompt` for the handful of dispatches your narrative actually turns on.

### Subagent sub-transcripts

Newer harness versions also store per-subagent transcripts and meta under
`~/.claude/projects/<munged-cwd>/<sessionId>/subagents/…/agent-*.jsonl` (+ `.meta.json`
with `agentType`/`description`/`toolUseId`). If present they let you trace *inside* a
subagent's turn; usually the `toolUseResult.content` in the main transcript is enough.

## 2. The agent-memory episodes

The plugin's memory sidecar persists one **episode** per persona turn into the host repo:

```
<host-repo>/.claude/agent-memory/<agent>/episodic/<ts>_<task-slug>_<agent>_<seq>.txt
```

The filename alone is a roster: timestamp + task slug + which persona. Inside is the
persona's persisted **status block** — `taskId`, `status`, `objective`, `filesTouched`,
`gatesRun`, **`specDrift`** (the fixers' drift channel — honest declarations of where the
spec was internally inconsistent or they had to reconcile), and `notes` (often the most
candid account of what was hard). These are first-person and durable; cross-read them
against the transcript's third-person view. The collector lists the in-window episodes
and their `status`/`specDrift`; open the `.txt` for the `notes` when an episode looks
like it explains a friction point.

Also present: `long/` (curated `.fact.json` + `.pattern.md`) and `patterns/` — recurring
lessons the sidecar distilled. A `K≥3` recurring pattern across runs is a strong signal
the underlying instruction needs changing, not just this run.

> These are **host-repo runtime artefacts** — never commit them, and never copy raw
> episode contents that might carry secrets into the report. Cite paths and summarize.

## 3. The collector

`scripts/collect_trace.py` (run from the host repo root):

| Flag | Use |
|---|---|
| (none) | newest transcript in the current repo's history → Markdown Trace index |
| `--session <id>` | target a specific (e.g. past) run |
| `--cwd <path>` | analyze a different repo than `$PWD` |
| `--json` | raw summary (dispatches[], tool_calls{}, episodes[]) for your own tallies |
| `--since-min N` | slack (min) around the session window when scoping episodes (default 30) |

Field meanings you'll lean on: `totalToolUseCount` + `toolBreakdown` expose **wasted tool
calls**; `totalDurationMs` exposes **wall-clock cost** (a 1900s driver is a target); the
ratio of fixer dispatches to review rounds exposes **roundtrip churn**. `detected_loop`
is a heuristic (attributionSkill first, persona mix second) — sanity-check it.

## 4. OpenSpec change + vault artefacts

The loops are spec-driven. The change the loop delivered lives under `openspec/` in the
host repo (proposal / specs / `design.{frontend,backend}.md` / `tasks.*.md`), and approved
drift is swept into the spec **vault** (`$SPEC_VAULT_PATH`). When friction traces back to
the *spec* rather than the loop (a self-contradictory design, a snippet copied verbatim
with a latent bug, a task that mixed automatable and human-only acceptance criteria), the
target is often `frontend-architect`/`backend-architect` or the `spec-driven` skill — not
the fixers who faithfully executed a flawed brief. Check `tasks.*.md` for the wave/task
structure and which boxes closed.

## 5. The file map — what to target in Step 3

The factory edits **lines in these files**. Point each improvement target at the real one:

**Loop workflow (the orchestration):**
- `.claude/skills/frontend-delivery-loop/SKILL.md` + `references/` (`loop-procedure.md`,
  `waves.md`, `review-gate.md`, `visual-review.md`, `modes.md`, `feature-flags.md`)
- `.claude/skills/backend-delivery-loop/SKILL.md` + its `references/`
- `.claude/skills/fullstack-delivery-loop/SKILL.md` + `references/cross-side-waves.md`

**Personas (a role's behaviour, grounding, what-you-return contract):**
- Frontend: `.claude/agents/frontend/{cypress-expert,playwright-expert,frontend-reviewer,
  ui-ux-reviewer,frontend-engineer,ui-ux-specialist,frontend-architect}.md`
- Backend: `.claude/agents/backend/{backend-behaviour-driver,postman-expert,backend-reviewer,
  security-auditor,backend-engineer,database-engineer,websocket-engineer,backend-architect}.md`
- Quality: `.claude/agents/quality/{sr-reviewer,sa-reviewer,qa-reviewer}.md`

**Supporting skills a persona preloads** (e.g. `diagnose`, `react-performance`,
`owasp-security-review`, `playwright-best-practices`): target these when the gap is
*craft knowledge* the persona carries, not *workflow*.

Decision rule: is the fix about **when/whether/in-what-order** something happens (→ the
loop SKILL/reference), **how a role behaves or what it returns** (→ the persona), or
**domain technique** (→ a preloaded skill)? Targeting the wrong layer makes the factory's
edit non-load-bearing.

## 6. Reading list per axis

- **What worked / badly** → dispatch `toolUseResult.content` (returns), Urgent findings in
  reviewer returns, episode `status`/`notes`.
- **Friction & waste** → `totalToolUseCount`/`toolBreakdown`/`totalDurationMs` per dispatch;
  count fix→re-review roundtrips from the dispatch sequence; `AskUserQuestion` count vs how
  the user answered (rubber-stamped = over-interrupting).
- **Agent integration** → dispatch order + `SendMessage` resumes; episode `filesTouched`
  across parallel dispatches (overlap = clobber risk); `specDrift` declarations; whether a
  diagnose-only persona edited (a discipline break visible in its `filesTouched`).
