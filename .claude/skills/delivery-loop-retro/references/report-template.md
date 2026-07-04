# Report template (annotated) + worked example

Copy this structure. Headers are fixed (a maintainer and the factory scan for them);
the prose under each is yours. The bar to match is
`docs/retro-frontend-delivery-loop-2026-06-05.md` — concrete, mechanism-level, costed.

---

## The template

```markdown
# Delivery-Loop Retro — <loop> · <change-slug>

**Repo:** <name / path>  ·  **Branch:** <branch>  ·  **Date:** <YYYY-MM-DD>
**Result:** <SHIP-READY · 0 final findings · N/N tests | STALLED @ <where & why>>
**Session:** `<full session id>`
**Loop shape:** <one line: waves · dispatches · review rounds · drift gates>

---

## 1. Metrics

| Metric | Value |
|---|---|
| Subagent dispatches | <n> (<breakdown by persona>) |
| Subagent tokens (summed) | ≈<n> |
| Implementation waves | <n> (<max parallelism>) |
| Review rounds | <n> (code / visual / security as applies) |
| Real Urgent findings | <n> (<one-word classes>) |
| Suggestions processed | <n> → <n fixed> / <n tech-debt> |
| `AskUserQuestion` rounds | <n> (<m decisions; how many were rubber-stamped>) |
| `SendMessage` resumes | <n> |
| Longest / costliest dispatch | <persona> — <tokens> / <duration> / <tool calls> |
| Wall-clock window | <start> → <end> |

## 2. What worked (and why)

### 2.1 <Crisp title of the strength>
<What happened, with the dispatch/episode that shows it, AND the mechanism that made
it work — because the factory must not erode it. e.g. "the architect's numbered design
let every fixer dispatch stay one paragraph + section pointers; no fixer re-discovered
architecture (dispatches #3–#7 each <... tokens, no exploration phase)."> 

## 3. What went badly

### 3.1 <Crisp title of the defect / miss>
<The failure, the dispatch/finding that proves it, the cost. A defect that escaped a
gate, a wrong verdict, a fixer that decided scope it shouldn't have, a regression a
later round caught. Name the mechanism — "a CSS cleanup silently removed the a11y live
region the JSX wrapper existed to provide".> 

## 4. Friction & waste

> The core section. Each item = an incident, its cost, and the responsible
> skill/agent line. This is what becomes Step-3 targets.

### 4.1 <Crisp title>
- **What:** <the wasteful behaviour — roundtrip / re-discovery / redundant dispatch /
  over-interrupt / blocked-on-promised-artifact>
- **Cost:** <tokens · tool calls · wall-clock · # roundtrips — from the collector>
- **Root cause:** <which instruction (or its absence) caused it>
- **Owner:** `<file>` → <section / line>

## 5. Agent integration

<How the team composed. Diagnose-vs-fix discipline; handoffs and SendMessage resumes;
parallel-wave file ownership (clobbers / near-misses, from episode filesTouched);
routing correctness; context lost across a dispatch boundary. Both the parts that
clicked and the parts that ground — each with the dispatch/episode that shows it.>

## 6. Improvement targets for skill-evolution-factory

| # | Symptom (observed, with cost) | Target file | Section + quoted instruction (line# secondary) | Proposed change (falsifiable, as a delta vs the quote) | Evidence |
|---|---|---|---|---|---|
| 1 | <…> | `.claude/...` | <heading> — "<short verbatim quote of the current line>" (~L<n>) | <…> | <dispatch # / episode> |

> Fill the "Section + quoted instruction" cell only after **opening the file**. If you
> can't quote the current instruction, you haven't located the target — and you may be
> about to propose adding something that already exists. Quote first, then propose the
> delta against it.

### Target detail (one block per row, for the non-obvious ones)
**T1 — <title>.** <2-4 sentences: the class of problem (not the single instance), the
hypothesis the edit encodes, and why this file/line is the load-bearing one. Enough for
the factory to write variants and for a maintainer to agree it's worth measuring.>

## 7. Appendix — evidence

### 7.1 Trace index
<paste collect_trace.py output verbatim — session id, transcript path, full roster>

### 7.2 Notable returns / episodes / Urgent findings
<the handful of subagent returns or episode notes your narrative turned on, quoted or
tightly summarized with their paths>
```

---

## Worked micro-example (abbreviated — shows the texture expected)

```markdown
# Delivery-Loop Retro — frontend-delivery-loop · gated-nav-and-config-hub

**Repo:** jurandir  ·  **Branch:** main  ·  **Date:** 2026-06-18
**Result:** SHIP-READY · 0 final findings · 2 waves green
**Session:** `3e3febb7-7dec-4188-a72d-65fab39577e6`
**Loop shape:** 2 waves · 24 dispatches · 3 FE-review rounds · 1 drift gate

## 4. Friction & waste

### 4.1 The driver re-learned the MCP sandbox at 247 tool calls
- **What:** playwright-expert (dispatch #18) spent its run probing sandbox limits
  (no `URL`/`Buffer`/`atob`/`setTimeout`, FS at repo root) by trial and error before it
  could drive — the same discovery dispatch #9 had already paid for once.
- **Cost:** 247 tool calls · ~29 min · 220k tokens — the costliest dispatch of the run,
  ~10% of all subagent tokens.
- **Root cause:** the live-drive grounding never states the known sandbox constraints, so
  every driver re-derives them, every run.
- **Owner:** `.claude/agents/frontend/playwright-expert.md` → the "live drive" block.

## 6. Improvement targets for skill-evolution-factory

| # | Symptom (observed, with cost) | Target file | Section / load-bearing line | Proposed change (falsifiable) | Evidence |
|---|---|---|---|---|---|
| 1 | Driver burned 247 tool calls re-discovering sandbox limits (#18) | `.claude/agents/frontend/playwright-expert.md` | live-drive grounding block | State the sandbox limits inline (no `URL`/`Buffer`/`atob`/`setTimeout`; FS at repo root) so the driver drives instead of probing | dispatch #9 & #18; episode `…behaviour…txt` |

**T1 — Pre-state the MCP sandbox limits to the driver.** The class is "an expensive
capability the persona must rediscover every run because its constraints aren't written
down." Encoding the four known limits inline is falsifiable: a variant with them should
cut the driver's exploratory tool calls sharply with no loss of verdict quality. The
persona file is load-bearing because the limits are role knowledge, not loop workflow.
```

Note how even the abbreviated example never says "the driver was slow" — it says *247
tool calls, 29 minutes, because the limits aren't written down, fix them in this file.*
That's the difference between a report the factory can evolve against and one it can't.
