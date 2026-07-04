# The review gate — code quality (`frontend-reviewer`) (detail)

Green proves the app **behaves**; it does not prove the code is **good**. A suite
can pass right over decorative memoization, main-thread-blocking work, an `any`
escape hatch, dead code, an a11y gap the tests don't assert, or silent scope
creep. `frontend-reviewer` is the quality authority that catches what the
behaviour driver structurally can't — and like the driver, it only **diagnoses**;
every edit is still a fixer's job.

## It runs at three points

1. **Wave-gate (once per wave) — the default.** After **every** engineer in the wave
   has returned and the gate-lock is clear (no edit dispatch in flight), **one**
   `frontend-reviewer` pass over the **whole cumulative wave diff**, alongside the
   repo-wide Bash batch (typecheck/lint/unit), **one** `ui-ux-reviewer` visual pass, and
   one driver re-verify (Step 2e). This is where the code-quality gate runs by default —
   see [`waves.md`](waves.md) for the wave definition.
2. **Per-fix hotspot pass — optional.** On a *single* high-risk diff only — a
   security/perf-sensitive surface, a large/cross-cutting change, or a re-touch of a
   previously-flagged file — not every fix (Step 2d). Preserves early catching where the
   risk justifies the extra pass.
3. **Final gate** — once the wave(s) are green, one pass over the **whole in-scope
   frontend diff**, before the done checks (Step 3). **The final gate is also where the
   loop folds in the `review-panel` trio** — see
   [The final-gate panel](#the-final-gate-panel-sr--sa--qa) below.

**Why once per wave.** Running the gate on *every* fix duplicates work when a wave
touches many files — two fixes to adjacent files re-review the same surface twice, and
parallel fixers trigger overlapping gate runs at the same time. Batching at the wave
boundary reviews each surface **once, with full wave context** (and catches cross-file
interactions a per-file slice misses), while the optional hotspot pass keeps the
"catch a quality defect at the source before it's buried" value exactly where the risk
warrants it.

In **review-only mode** (no runner, no Playwright MCP) the reviewer isn't a layer
on top — it's the **driver**: it runs first, **every round** (not batched to a wave),
and its clean verdict is the gate.

## The default set, and the cross-lane security pull

The wave-gate's standing reviewers are `frontend-reviewer` (code) and `ui-ux-reviewer`
(visual); they run every wave. But frontend code regularly reaches past its own lane:
an XSS sink (`dangerouslySetInnerHTML`, `innerHTML`), a `postMessage` handler with no
origin check, a token/secret read or store on the client, an open redirect, or a
`package.json` dependency addition (supply-chain surface). Neither standing reviewer is
a security authority — so a defect on that surface would ship unseen, because the
frontend default set has **no `security-auditor` in it**.

So **pull `security-auditor` into the wave-gate for that wave** when the cumulative
wave-diff crosses the security lane. The trigger is the security signal table in
[`../../review-panel/references/classification.md`](../../review-panel/references/classification.md)
— the one place those signals live, shared with the `review-panel` skill, so don't
restate them here. The pull is **inclusive**: a false include costs one parallel review,
a false exclude ships a vulnerability, so when a signal is borderline, include it.

The pulled auditor is **diagnose-only like the rest** — it reports Urgent/suggestion
findings with a CWE/category, impact, and a `FilePath:line`, governed by the same
severity policy and tech-debt ledger below. Its findings route to the fixers **already on
the team**: a client-side authz/redirect/token/secret/`postMessage` fix is
`frontend-engineer`; a markup-level sink (`dangerouslySetInnerHTML`) cleanup can be
`ui-ux-specialist`. After the fix, re-engage the behaviour driver — a security fix must
not regress behaviour.

**Only `security-auditor` is pulled into the wave-gate — not a full panel.** The frontend
team's fixers own the logic and presentation layers, so a security finding always has a
home here. A *pure backend* finding wouldn't (no backend fixer on this team), so the loop
does **not** pull `backend-reviewer`; and it does **not** fold the general
`sr`/`sa`/`qa-reviewer` panel into **every wave** — that breadth would be cost without a
proportional catch when the loop already re-reviews each wave. The panel belongs over a
**finished** diff, so the loop runs it **once, at the final gate** (next section) — the
same trio the one-shot `review-panel` skill would run over that diff.

## The final-gate panel (sr · sa · qa)

The per-wave gate stays lean — `frontend-reviewer` (code) and `ui-ux-reviewer` (visual),
plus a pulled `security-auditor` when the lane lights up. But once **every wave is green**
and the loop reaches the **final gate** (point 3 above, before the Step-3 done checks), it
also dispatches the **three mandatory `review-panel` quality reviewers** over the whole
in-scope diff, alongside the final `frontend-reviewer` + `ui-ux-reviewer` pass:

| Reviewer | Owns (the dimension the domain reviewers don't) |
|----------|--------------------------------------------------|
| **`sr-reviewer`** | clean-code: cyclomatic complexity, DRY, naming, error paths, abstraction boundaries, deviation from the codebase standard |
| **`sa-reviewer`** | architecture: system-design coherence & layering, races/ordering/atomicity, caching & invalidation, algorithmic/IO performance, clean-architecture boundaries |
| **`qa-reviewer`** | QA: unhandled edge cases, butterfly-effect breakage in callers of changed exports, possible regressions |

This is the same trio `review-panel` always runs, and the loop's own
`frontend-reviewer`/`ui-ux-reviewer` are exactly `review-panel`'s *routed* frontend
specialists — so folding the trio in here makes the final gate a **full panel over the
finished diff**. It runs **once, at the final gate only — never per wave** (per-wave
breadth is the cost-without-catch the section above rules out).

**Dispatch + route like the rest.** All three are **diagnose-only** — they never edit.
Dispatch them thin, review-only, and in **parallel**, each carrying the Step-1
working-tree baseline framing, over the whole in-scope diff. Their findings go through the
**same severity policy and tech-debt ledger** below, and route to the **same fixers by fix
surface**: a complexity/architecture/regression finding in the logic layer →
`frontend-engineer`; one in markup/styling/states → `ui-ux-specialist`. Overlap with the
domain reviewers is expected — when two reviewers flag the same `file:line`, collapse it to
one routed fix. After any fix, **re-engage the behaviour driver** — a final-gate fix must
not regress behaviour, and a fix that lands new code **re-opens the final gate** (re-run
the trio + domain reviewers over the updated diff). In **review-only mode** there is no
behaviour driver to re-verify against, so a final-gate fix is re-checked by re-running the
reviewers over the updated diff.

## How to dispatch + route

**Dispatch it thin and review-only.** Give it the changed `.tsx/.ts/.js` files
(and the task/spec so it can judge scope), **always including the Step-1
working-tree baseline** with this framing: *"the following files were already
modified/deleted/untracked before the loop started — this is the user's
pre-existing state; do not attribute it to the feature diff, do not flag it as
scope creep, and do not propose reverting it"* (the same applies to the loop's own
`e2e-harness/` directory in Playwright-live mode — loop tooling, not feature code).
A reviewer without the baseline will flag the user's own pre-existing edits or
deletions as Urgent scope creep — and a fix routed from that finding would revert
deliberate user work. Tell it to report only — it returns
its two-template output: **Urgent** issues + **suggestions**, each with a
`FilePath:line` and a proposed fix. Never let it edit. You triage and route.

**Route each finding by category** — the same fixers, the same file-grouping and
no-same-file-collision rule as a behaviour failure:

- **UI/UX & accessibility** finding → `ui-ux-specialist`.
- **Code quality / performance / business logic** finding → `frontend-engineer`.
- **Security** finding (from the pulled `security-auditor` — XSS sink, unchecked
  `postMessage`, client token/secret handling, open redirect, risky dependency) → the
  fixer that owns the surface: usually `frontend-engineer`, or `ui-ux-specialist` when
  the fix is a markup-level sink cleanup. Pass the auditor's `FilePath:line` + CWE/impact
  **verbatim** to the fixer.

Pass the reviewer's `FilePath:line` + snippet **verbatim** to the fixer —
preferring a `SendMessage` resume of the agent that authored that code over a
fresh dispatch (the author re-onboards in seconds) — and after the fix
**re-engage the behaviour driver** — a quality fix must not regress behaviour.

## Severity policy — what blocks "production-ready"

- **Urgent → always blocks.** A correctness/security/performance defect or a broken
  contract. Fixed without exception; the loop does not end while an Urgent finding
  stands.
- **Suggestion → bounded pursuit, then tech debt.** Attempt to resolve suggestions,
  but **cap it at 3 review→fix iterations**. Whatever is still open after the 3rd
  iteration is **recorded as tech debt** and stops blocking — so the loop never
  chases diminishing returns or gold-plates forever.
- **Out-of-spec suggestion → tech debt immediately.** A suggestion that falls
  outside the task's scope/spec is **not** pursued in this loop — record it as tech
  debt (a follow-up) the moment you see it. The loop hardens what the task asked
  for; it does not absorb new scope through review comments. (When a suggestion is a
  genuine product/UX judgment call rather than a clear improvement, **ask the user**
  with `AskUserQuestion` instead of guessing.)

## The tech-debt ledger

Anything deferred by the two rules above goes into a `TECH_DEBT` list you carry in
the loop state and hand back in the final report — one line each: title,
`file:line`, and why it was deferred (budget-exhausted vs out-of-scope). Nothing
the reviewer raised is silently dropped; it's either fixed or written down.
