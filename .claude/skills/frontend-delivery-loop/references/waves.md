# The wave model — bigger coherent waves + orchestrator-mediated routing (detail)

A **wave** is a batch of implementation tasks that the orchestrator dispatches
together because they form **one coherent, independently-mergeable unit of work**.
Bigger waves (more files, more tasks per wave) cut per-task overhead and let the
quality gates run once over a whole mergeable change instead of once per fix — but
only if the wave is genuinely coherent. This reference defines what "coherent" means,
how the orchestrator dispatches and routes a wave in Claude Code's **real** primitives,
and how the wave reconciles with the same-file rule, the gate lock, and the wave-gate
(`references/review-gate.md` for code quality + `references/visual-review.md` for
visual fidelity).

```mermaid
flowchart TD
    F["Form the wave<br/>(deps-closed coherent slice<br/>from the architect manifest)"] --> DISP["Dispatch the wave engineers at wave start<br/>(parallel where deps allow, in deps order otherwise)<br/>(Agent · run_in_background · files_owned allowlist)"]
    DISP --> DONE{"an engineer<br/>returns"}
    DONE -->|"high-risk diff"| HOT["optional hotspot review<br/>(this one diff only —<br/>code and/or visual)"]
    DONE -->|"normal"| ACC["accumulate the diff in loop-state<br/>(no static review yet)"]
    HOT --> ALLDONE
    ACC --> ALLDONE{"every wave engineer returned<br/>& no edit dispatch in flight?"}
    ALLDONE -->|no| DONE
    ALLDONE -->|yes| GATE["Wave-gate — gates run ONCE per wave<br/>repo-wide Bash batch +<br/>1× frontend-reviewer + 1× ui-ux-reviewer<br/>over the WHOLE wave diff +<br/>1× behaviour-driver re-verify"]
    GATE --> CLEAN{"green & clean?"}
    CLEAN -->|"findings"| BACK["route each finding to the authoring engineer<br/>(SendMessage-resume; queue findings<br/>for engineers still busy)"]
    BACK --> GATE
    CLEAN -->|yes| MERGE([Wave is mergeable → next wave or Step 3])
```

## A. What makes a wave coherent (no orphan files)

A wave is **not** an arbitrary batch of files. It is a set of manifest tasks that
together leave the repo in a state you could commit and merge **on its own** without
breaking the app. Derive it from the architect's **task manifest**
(`{id, files_owned[], exports_promised[], deps[], persona, spec_refs[]}` — see
`frontend-architect`): a wave is a **deps-closed slice** — a `deps`-respecting group
plus the leaf glue that makes it whole (the component **and** its hook **and** the
service it calls **and** its tests **and** the screen-state wiring the view needs),
not a horizontal band of "all the components" or "all the hooks".

A wave is coherent when **all** hold:

- **Every file it touches is reachable/used within the wave or a strictly-earlier
  one** — no module added that nothing imports, no export with no consumer landing in
  this wave or a later one.
- **Every `exports_promised` in the wave is consumed** in the same wave or a strictly
  later wave (the consumer's `deps` names the producer) — never a symbol minted and
  orphaned.
- **It is deps-closed** — no task in the wave depends on a task that hasn't run yet.
- **The repo is green at the wave boundary** — typecheck, lint, the unit gates, and
  the behaviour gate pass over the whole wave (this is what the wave-gate proves).

**Orphan smells** that say a wave is *incoherent* (split or grow it): an exported
hook/component with no importer in scope; a route/screen with no view or no data hook;
a service method called by nothing; a design token defined in the wave but owned (per
the architect's home-pinning) by a file outside it; a state machine with no component
driving it.

When a proposed wave is large or its coherence is ambiguous, **`AskUserQuestion`** to
confirm the grouping before dispatching — bigger than today, but every wave still
proves mergeable at its boundary, so "no orphan files" is **enforced, not hoped for**.

## B. Dispatch at wave start — and why reviewers can't stand by

At wave start the orchestrator **dispatches all wave engineers in parallel**, each via
the `Agent` tool with `run_in_background: true`, each carrying: its `files_owned`
allowlist verbatim ("touch ONLY these files"), any **promised upstream contracts**
injected (the exact exported name + owning file + signature, so it imports rather than
duplicates), the Step-1 **baseline**, the **spec refs**, the **commit policy**, and the
**scoped-test directive** — verify with a **change-scoped** run over the units in your
`files_owned` (the test files targeting what you changed, by path/name filter), never the
category-wide ("all the component tests") or repo-wide suite; an out-of-scope red is
dominated by sibling engineers' in-flight edits and is the **wave-gate's** to resolve,
not yours. Because each engineer owns a disjoint `files_owned` set, wave engineers never
collide (the same-file rule is satisfied by construction).

**Record each background engineer's agent ID at dispatch (and again when it returns).**
When a background subagent completes it returns an **agent ID**, and that ID is the `to`
field you hand `SendMessage` to resume *that exact instance* at the wave-gate — so the
engineer that wrote the code lands the fix with its **own prior context intact** (the
wave it executed, every earlier tool call and result) rather than a fresh agent re-reading
the diff cold. Hold the wave's `{taskId → agentId, files_owned}` map in your loop-state;
it is what makes "route the finding back to the author" a resume, not a re-spawn.

**Reviewers are NOT pre-spawned to wait.** This is a hard limit of Claude Code's stable
primitives, and the design respects it rather than pretending otherwise:

> A subagent runs to completion and **returns** — it cannot sit idle "on standby"
> awaiting work, and one subagent **cannot `SendMessage` another** subagent. Only the
> orchestrator (the inline main thread) dispatches agents and resumes a stopped one by
> its agent ID. There is **no engineer→reviewer direct channel** — even with agent teams
> enabled, the `SendMessage` channel belongs to the orchestrator alone.

So **the orchestrator is the message bus.** What "stands by" is not an idle agent — it
is the **wave context the orchestrator holds in its loop-state** (the manifest, the
baseline, the spec refs, the reference image), which it injects into the wave-gate and
any fix dispatch. As each engineer returns, the orchestrator **accumulates its diff**
into the wave's cumulative diff — it does **not** run the static review per completion.
Both static gates (`frontend-reviewer` for code + `ui-ux-reviewer` for the rendered
pixels) run **once per wave at the wave-gate** (§ below), after every engineer has
returned. The **only** pre-wave-gate static pass is an **optional hotspot** on a
*single* high-risk diff — a security/perf-sensitive change, a large/cross-cutting one,
a re-touch of a flagged file (code hotspot via `frontend-reviewer`), or a fix that
changed presentation (visual hotspot via `ui-ux-reviewer`) — never a per-completion
review of every diff (that is the per-fix cadence the wave model exists to remove).

## C. The queue — accumulating diffs, then routing wave-gate findings to busy engineers

Wave engineers finish at different times, and the wave-gate's findings must reach the
engineers that own them. The orchestrator keeps an **ordered queue** in its
`TaskCreate`/`TaskUpdate` loop-state — the only place a queue can live, since standby
subagents aren't a primitive — serving two jobs:

- **Accumulating completed diffs (pre-wave-gate).** When an engineer returns, its diff
  is recorded into the wave's cumulative diff (never dropped — *nothing leaves the wave
  un-reviewed*, asserted in the done checks). **No static review fires per completion**;
  the wave-gate reviews the cumulative diff **once**, after every engineer is in. The
  lone exception is an optional **hotspot** pass on a single high-risk diff.
- **Routing wave-gate findings back (during the wave-gate loop).** When the wave-gate
  raises findings — from either reviewer — each routes to the **same engineer** that
  authored the file, via **`SendMessage`-resume of that agent ID** (the author still
  holds the context — why a line exists, which temporary to remove — and lands the fix
  far cheaper than a cold re-dispatch). If that engineer is still **busy** with a prior
  routed fix, the finding **waits in the queue** and drains when the engineer frees:
  **disjoint fixes run in parallel, fixes that share a file serialize** (the same-file
  rule extends to review→fix; FIFO within an overlap class). Each fixed diff **folds
  back into the wave-gate** for re-review until clean. Spawn a fresh fixer via `Agent`
  only if the original instance is gone or you want clean eyes.

This is the faithful, stable realization of "engineer finishes → wave-gate reviews →
findings go back to the authoring engineer", with the orchestrator standing in for the
direct channel the user pictured — and the static review batched **once per wave**, not
run per fix.

## D. Reconciling with the existing rules

- **Same-file rule** — wave engineers' `files_owned` are disjoint by construction, so
  they never edit one file concurrently; the review→fix step inherits the same
  allowlist, so a routed fix touches only its own files. Fixes that share a file
  serialize (§C).
- **Final-gate fix rounds inherit ownership too** — the exclusive-`files_owned`
  contract is not only for *planned* waves. The ad-hoc fixes the final gate surfaces
  (live-drive integration fixes, a late edit/delete sub-wave, visual U-fixes)
  routinely touch the **same** files as each other. Treat any post-review fix round
  that touches shared files as a mini-wave with explicit `files_owned` + deps order
  (or serialize it) — never ad-hoc parallel dispatches you must hand-deconflict after
  the fact. Without that allowlist, two final-gate fixers clobber one another's lines
  on a shared view and the orchestrator catches the collision by hand, not by model.
- **Gate lock** — repo-wide gates (typecheck, lint, unit) are authoritative **only when
  no edit dispatch is in flight**. They do **not** run mid-wave while a background
  engineer (or a routed fix) is still editing. They run **at the wave boundary** — which
  is exactly the **wave-gate** (§ below). This is symmetric for the engineers: a wave
  engineer verifies with a **change-scoped** test run (only the tests covering the units
  it owns), never the category-wide or repo-wide suite — mid-wave those broader runs are
  dominated by sibling engineers' in-flight edits, so their reds carry no signal about
  any one engineer's change and belong to the wave-gate, not to that engineer's turn.
- **Re-verify** — the behaviour driver re-verifies per fix as today **and** runs once at
  the wave boundary over the **whole wave surface**, to prove the wave is coherent and
  regression-free before it is declared mergeable. The visual gate's screenshot capture
  rides the same wave-boundary re-verify (`references/visual-review.md`).

## The wave boundary is the single place repo-wide gates run

The **wave boundary** — every wave engineer returned, all diffs accumulated, no edit
dispatch in flight — is the one seam where the repo-wide gates and the once-per-wave
static review fire (the wave-gate then loops on its own routed fixes until clean). That
seam is the **wave-gate** (`references/review-gate.md` + `references/visual-review.md`):
the repo-wide Bash batch + one `frontend-reviewer` + one `ui-ux-reviewer` pass over the
cumulative wave diff + one behaviour-driver re-verify. R2 (this wave model) and the
wave-gate compose here: the wave model says *when* the boundary is reached; the
wave-gate says *what runs* there.

## E. Routing model — Layer 1 (orchestrator-mediated)

Routing is always **Layer 1**: orchestrator-mediated dispatch, the review queue, and
`SendMessage`-resume routing. Everything above — every persona dispatched with the
`Agent` tool, every message routed **through you, the orchestrator (the message bus)**.

**The `SendMessage`-resume path requires `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`** —
`SendMessage` is only available when agent teams are enabled, and a resumed subagent then
picks up with its **full prior context** rather than a cold start. **When the flag is off,
fall back to a cold `Agent` re-dispatch that carries the same wave context from your
loop-state** (the cumulative diff, the finding, the `files_owned` allowlist, the agent's
prior summary) — slower and without the in-agent memory, but context continuity survives
either way, so the loop never silently stalls on a missing `SendMessage` tool. Token cost
stays proportional to actual work (no idle agents burning context).

## F. Sizing — bigger, but proven

Bigger waves are the goal, but size is bounded by **coherence**, not by "as many files
as possible". Derive wave size from the manifest deps graph (a deps-closed coherent
slice), confirm large/ambiguous groupings with `AskUserQuestion`, and let the
wave-boundary driver re-verify + the wave-gate prove mergeability before the next wave
grows. A one-task wave is legal — the wave-gate simply collapses to a single-fix gate
with no batching savings; that's acceptable, not a regression.

Conversely, a **strict linear deps chain** (1.1→1.2→1.3→1.4) is still **ONE** coherent
wave, dispatched in deps order — do **not** split it into N single-task waves each with
its own wave-gate; that re-introduces the per-fix gating this model exists to remove.
Sequence-within-one-wave, gate once. Parallelism is a bonus where `deps` allow it, not a
requirement: a wave whose tasks form a chain runs its engineers sequentially and is no
less a wave for it.
</content>
</invoke>
