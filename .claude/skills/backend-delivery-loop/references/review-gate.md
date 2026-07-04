# The static gates — code quality + security (detail)

Green proves the service **behaves**; it does not prove the code is **good** or
**safe**. A suite can pass right over an `any` escape hatch, a leaked stack trace,
an unbounded list query, an N+1, a broken object-level authz check, or a
read-then-write race that only triggers under concurrency the tests never create.
Two review-only authorities catch what the behaviour driver structurally can't — and
like the driver, they only **diagnose**; every edit is still a fixer's job.

- **`backend-reviewer`** — the **code-quality verdict**: clarity, dead code, layering
  (thin handlers, repository seam), TypeScript rigor, error mapping, performance
  (event-loop, N+1, pool hygiene, pagination), and business-logic/contract
  correctness.
- **`security-auditor`** — the **security verdict**: the OWASP Top 10:2025 surface
  (broken access control / IDOR, injection, crypto failures, misconfig, SSRF,
  auth failures) **and** race-condition/TOCTOU on one-time or balance-like
  operations.

There is deliberate overlap (the reviewer also flags obvious security issues); treat
`security-auditor` as the deeper, dedicated authority on exploitability and
concurrency. Both run; both must be clean.

## They run at three points

1. **Wave-gate (once per wave) — the default.** After **every** engineer in the wave has
   returned and the gate-lock is clear (no edit dispatch in flight), **one**
   `backend-reviewer` + **one** `security-auditor` pass over the **whole cumulative wave
   diff**, alongside the repo-wide Bash batch (typecheck/lint/unit) and one driver
   re-verify (Step 2e). This is where the static gates run by default — see
   [`waves.md`](waves.md) for the wave definition.
2. **Per-fix hotspot pass — optional.** On a *single* high-risk diff only — a
   security-sensitive surface, a large/cross-cutting change, or a re-touch of a
   previously-flagged file — not every fix (Step 2d). Preserves early catching where the
   risk justifies the extra pass.
3. **Final gate** — once the wave(s) are green, one pass each over the **whole in-scope
   backend diff**, before the done checks (Step 3). **The final gate is also where the
   loop folds in the `review-panel` trio** — see
   [The final-gate panel](#the-final-gate-panel-sr--sa--qa) below.

**Why once per wave.** Running both gates on *every* fix duplicates work when a wave
touches many files — two fixes to adjacent files re-review the same surface twice, and
parallel fixers trigger overlapping gate runs at the same time. Batching at the wave
boundary reviews each surface **once, with full wave context** (and catches cross-file
interactions a per-file slice misses), while the optional hotspot pass keeps the
"catch a security defect at the source before it's buried" value exactly where the risk
warrants it.

In **review-only mode** (no runner, can't boot) the two gates aren't a layer on top —
they are the **drivers**: they run first, **every round** (not batched to a wave), and
their clean verdicts are the gate.

## No cross-lane pull here — and why (the asymmetry with the frontend loop)

The frontend loop conditionally **pulls `security-auditor`** into its wave-gate because
its default set has no security authority. The backend loop needs no mirror of that: the
backend default set **already runs `security-auditor` every wave**, so the security lane
is covered by construction. The reverse pull — adding `frontend-reviewer`/`ui-ux-reviewer`
when a backend diff touches a server-rendered template, an email HTML, or an admin `.tsx`
— is deliberately **not** done: this team's fixers are `backend-engineer` /
`database-engineer` / `websocket-engineer`, so a frontend/visual finding would have **no
fixer to route to**. When a backend change genuinely spans the frontend lane, that's a
job for the one-shot [`review-panel`](../../review-panel/SKILL.md) skill (which routes
frontend fixes through the user), not a per-wave gate pull. Don't "fix" this into a
symmetric pull — the asymmetry is intentional.

## The final-gate panel (sr · sa · qa)

The per-wave gate stays lean — `backend-reviewer` + `security-auditor`, the security
authority already standing every wave. But once **every wave is green** and the loop
reaches the **final gate** (point 3 above, before the Step-3 done checks), it also
dispatches the **three mandatory `review-panel` quality reviewers** over the whole
in-scope diff, alongside the final `backend-reviewer` + `security-auditor` pass:

| Reviewer | Owns (the dimension the standing gates don't) |
|----------|------------------------------------------------|
| **`sr-reviewer`** | clean-code: cyclomatic complexity, DRY, naming, error paths, abstraction boundaries, deviation from the codebase standard |
| **`sa-reviewer`** | architecture: system-design coherence & layering, races/ordering/atomicity, caching & invalidation, algorithmic/IO performance, clean-architecture boundaries |
| **`qa-reviewer`** | QA: unhandled edge cases, butterfly-effect breakage in callers of changed exports, possible regressions |

This is the same trio `review-panel` always runs, and the loop's own `backend-reviewer` +
`security-auditor` are exactly `review-panel`'s *routed* backend specialists — so folding
the trio in here makes the final gate a **full panel over the finished diff**. It runs
**once, at the final gate only — never per wave**: per-wave breadth would be cost without a
proportional catch when the loop already re-reviews each wave. (`sa-reviewer` and
`security-auditor` overlap on races/ordering/atomicity — that overlap is expected; collapse
a shared `file:line` to one routed fix.)

**Dispatch + route like the rest.** All three are **diagnose-only** — they never edit.
Dispatch them thin, review-only, and in **parallel**, each carrying the Step-1 working-tree
baseline framing, over the whole in-scope diff. Their findings go through the **same
severity policy and tech-debt ledger** below, and route to the **same fixers by fix
surface**: a data-layer finding → `database-engineer`; a real-time finding →
`websocket-engineer`; transport/logic/auth/validation/quality/perf → `backend-engineer`.
After any fix, **re-engage the behaviour driver** — a final-gate fix must not regress
behaviour, and a fix that lands new code **re-opens the final gate** (re-run the trio + the
standing gates over the updated diff). In **review-only mode** there's no behaviour driver,
so a final-gate fix is re-checked by re-running the reviewers over the updated diff.

## How to dispatch + route

**Dispatch each thin and review-only.** Give it the changed `.ts/.js` files (and the
task/spec so it can judge scope), **always including the Step-1 working-tree
baseline** with this framing: *"the following files were already modified/deleted/
untracked before the loop started — this is the user's pre-existing state; do not
attribute it to the feature diff, do not flag it as scope creep, and do not propose
reverting it"*. A gate without the baseline will flag the user's own pre-existing
edits or deletions as Urgent scope creep — and a fix routed from that finding would
revert deliberate user work. Tell it to report only — each returns its
two-template output: **Urgent** issues + **suggestions**, each with a `FilePath:line`
and a proposed fix (the security-auditor also names the OWASP category / CWE and the
impact). Never let either edit. You triage and route.

**Route each finding by category** — the same fixers, the same file-grouping and
no-same-file-collision rule as a behaviour failure:

- **Data-layer** finding (schema/query/migration/index/transaction, a DB-level race
  guard) → `database-engineer`.
- **Transport / logic / auth / validation / code-quality / app-performance** finding
  → `backend-engineer`.
- **Real-time** finding (WebSocket/Socket.IO handshake & auth, `Origin`/CSWSH, room
  or namespace scoping, presence/cleanup, reconnection & pub/sub scaling, queue
  offload) → `websocket-engineer`.

For a **security** finding, route to whoever owns the fix surface: an authz/validation/
injection/secret/SSRF fix is usually `backend-engineer`; a race best closed by an
atomic update, unique constraint, or row lock is `database-engineer`; a CSWSH /
missing-`Origin` / WS message-injection fix on a real-time channel is
`websocket-engineer`. Pass the
auditor's `FilePath:line` + CWE/impact **verbatim** to the fixer, and after the fix
**re-engage the behaviour driver** — a quality or security fix must not regress
behaviour.

## Severity policy — what blocks "production-ready"

- **Urgent → always blocks.** A correctness/security/data-integrity/performance
  defect or a broken contract — including any exploitable vulnerability or unguarded
  race/TOCTOU. Fixed without exception; the loop does not end while an Urgent finding
  stands.
- **Suggestion → bounded pursuit, then tech debt.** Attempt to resolve suggestions,
  but **cap it at 3 review→fix iterations**. Whatever is still open after the 3rd
  iteration is **recorded as tech debt** and stops blocking — so the loop never
  chases diminishing returns or gold-plates forever.
- **Out-of-spec suggestion → tech debt immediately.** A suggestion that falls outside
  the task's scope/spec is **not** pursued in this loop — record it as tech debt (a
  follow-up) the moment you see it. The loop hardens what the task asked for; it does
  not absorb new scope through review comments. (When a suggestion is a genuine
  product/architecture judgment call rather than a clear improvement, **ask the user**
  with `AskUserQuestion` instead of guessing.)

## The tech-debt ledger

Anything deferred by the two rules above goes into a `TECH_DEBT` list you carry in the
loop state and hand back in the final report — one line each: title, `file:line`, and
why it was deferred (budget-exhausted vs out-of-scope). Nothing the reviewer or the
security-auditor raised is silently dropped; it's either fixed or written down.
