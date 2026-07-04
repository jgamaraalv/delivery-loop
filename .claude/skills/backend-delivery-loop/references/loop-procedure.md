# Loop procedure (detail) — Step 2

Written for **Suite mode**; substitute your detected driver (see
`references/modes.md`). In **Live-API mode** `backend-behaviour-driver` drives the
running service over HTTP — "run the suite" becomes "hit the endpoint(s) live", and
the evidence is the captured request/response + server/DB logs rather than a test
report; in **review-only mode** skip 2a/2b and `backend-reviewer` +
`security-auditor` drive from the static gates. Routing, fixers, severity, and done
checks are identical.

## 2a. Dispatch the behaviour driver

Send the driver to **run the engineer-authored suite for the in-scope behaviour**
(Suite mode) or **drive the in-scope endpoint(s) end-to-end over real HTTP**
(Live-API mode) — it does **not** author the suite (the engineers wrote it). With the
explicit goals from your prompt:

- Confirm the new/changed behaviour is covered at the smallest credible layer — unit
  for pure logic, integration (real DB / test container) for the data-access and
  transaction paths, contract for the API/event shape consumers depend on, smoke for
  the wire-up. The driver does **not** author this coverage: when an in-scope behaviour
  has no covering test, it names the gap precisely (which behaviour, which layer) and
  the orchestrator routes the authoring to the owning engineer (`backend-engineer` /
  `database-engineer` / `websocket-engineer`), then re-runs.
- Assert on **status code, response envelope, persisted state, and side effects** —
  the way a real client and the database actually observe the change, not internals.
- **Catch regressions** — the already-passing flows the change might have broken
  must still pass.
- **Always capture evidence** — for every failure, the failing **request and
  response** (method, path, body, status, returned envelope) and the relevant
  **server/DB logs or stack trace**, saved under one predictable, run-stamped
  location so the artifacts survive the run.
- Report, per failure, the **root cause** and whether it's a **product bug** (the
  service is wrong) or a **test defect** (the test is wrong) — you route on that.

Collect its full output: which tests pass, which fail, and for each failure the
file:line, the symptom, its product-bug-vs-test-defect verdict, **and the path(s) to
the captured request/response + logs for that failure**. That evidence is how the
fix specialists *see* the actual defect instead of guessing from prose.

### Where the evidence lives (the shared diagnostic record)

The driver must leave its evidence in **one known, stable location** so the fixers
(`backend-engineer`, `database-engineer`, `websocket-engineer`) can open it — a defect
described as "the transfer double-charges under concurrency" is far cheaper to fix
from the actual duplicated ledger rows + the two interleaved request logs than from
words.

- Have the driver report the **exact directory/files** it wrote (captured
  request/response payloads, the relevant log slice, the failing query + plan when
  it's a data defect) and a per-failure mapping of *failing test → evidence file(s)*.
- Keep that mapping in your loop state (the `TaskCreate`/`TaskUpdate` plan is a
  fine home) so you can hand the right evidence to the right fix subagent.
- When you dispatch a fix specialist (2c), **include the absolute evidence path(s)
  for its findings in the prompt** and tell it to **read them before editing** — the
  request/response, the logs, and the query plan are primary evidence.

## 2b. If it's green and clean → go to the static gates, then the done checks (Step 3)

If the driver reports the suite green **and** confirms no regressions, don't loop for
its own sake — run the final review + security gates (see
`references/review-gate.md`), then the definition-of-done checks.

## 2c. If there are failures → classify and route each one

For every **product bug** the driver found, decide which layer owns it and dispatch
the right specialist. (Pure **test defects** go straight back to the driver to fix
the test — no product change needed.)

- **Data-layer defect** → `database-engineer`. Signals: a schema/migration problem, a
  missing or wrong index, an N+1 access pattern, a wrong transaction boundary or
  isolation level, a lost-update / write-skew / double-spend fixable with an atomic
  DB write or proper locking, a slow query.
- **Transport/logic/auth defect** → `backend-engineer`. Signals: wrong status code or
  response shape, missing/incorrect validation, a missing or broken authz check,
  wrong business-logic branch, leaked error details, broken FE↔BE or downstream
  integration, an event-loop-blocking computation on the request path.
- **Real-time defect** → `websocket-engineer`. Signals: a broken WebSocket/Socket.IO
  handshake or handshake-auth, a missing `Origin` check or other WS-specific
  vulnerability (CSWSH, message injection), wrong room/namespace scoping, presence or
  connection cleanup that leaks on disconnect, reconnection/sticky-session or pub/sub
  scaling bugs across instances, an event-loop block on the socket path, or
  background-job/queue wiring (BullMQ) that should move work off the connection.

When a failure has causes in **both** layers (e.g. a race condition), fix the layer
that **owns the invariant** first — an atomic DB update or unique constraint
(`database-engineer`) is the stronger guarantee and **owns the fix whenever the
invariant is closed by an atomic/conditional `UPDATE … WHERE`, a unique constraint,
or a row lock — route those to `database-engineer`, not `backend-engineer`.** Only a
request-dedup / idempotency-key layer that lives entirely in app code (carrying no
DB-level guarantee) belongs to `backend-engineer`. When the owner is genuinely
ambiguous, or the fix implies a product/architecture decision (two valid behaviours,
an at-least-once vs exactly-once tradeoff — e.g. on a one-time operation like
coupon-redeem or payment capture, whether the *second* concurrent request gets a
`409 already-redeemed` or an idempotent `200` replay of the first result — a
consistency/latency tradeoff), **pause and ask the user with `AskUserQuestion`**
before dispatching. Don't silently pick a debatable fix.

The inverse also holds, and it is the more common mistake: **a regression the loop's own
in-scope change introduced is driven green without asking** — that is the "no regressions"
mandate, not a user fork. Reserve `AskUserQuestion` for genuine product or behaviour
decisions (two valid behaviours, a real tradeoff); never interrupt to confirm you should
fix what your own change broke, and never rubber-stamp a scope you already own (a 23-file
regression set your change caused is yours to make green, not a fork to escalate).

**Pass each specialist a thin, specific prompt:** the failing test(s) and their
output, the root cause the driver diagnosed, the exact file:line, **the evidence
path(s) for that defect (tell it to read them first)**, and the constraint to make
the **minimal fix-forward change** within that defect's surface. Tell it to re-read
the cited location after editing and confirm the consequence is gone — not just "I
edited something".

**Parallel dispatch — ownership, promised exports, and the gate lock.** If two
fixes touch the same file, run them sequentially, not as parallel subagents —
concurrent edits to one file clobber each other. Independent files can be fixed in
parallel in one turn, each dispatch carrying an explicit file allowlist ("touch
ONLY these files"). When the work comes from an architect build plan whose tasks
carry a machine-readable manifest
(`{id, files_owned[], exports_promised[], deps[], persona, spec_refs[]}`), drive
parallelism from the manifest instead of improvising:

- **Waves from `deps`** — a task enters a wave only when everything in its `deps`
  is complete and gate-verified.
- **Allowlists from `files_owned`** — each dispatch's "touch ONLY these" is the
  task's `files_owned`, verbatim; overlapping ownership forces sequencing.
- **Promised exports** — if task B needs a symbol in task A's `exports_promised`
  and both would run in the same wave, either sequence B after A, or **inject the
  promised contract into B's prompt** (the exact exported name, its owning file,
  and its signature) with the instruction to import from that path as if it already
  existed — never to mint a temporary local duplicate that needs a later
  reconciliation dispatch.
- **Gate lock** — repo-wide gates (typecheck, lint, unit) are authoritative only
  when **no edit dispatch is in flight**. Run them at wave boundaries; never ask an
  agent to root-cause a red repo-wide gate while another agent's unfinished edits
  could explain it, and never let an agent burn a turn proving someone else's
  in-flight breakage isn't its own. For the same reason, give each engineer the
  **scoped-test directive**: verify with a **change-scoped** run over its own
  `files_owned` (the tests targeting what it changed, by path/name filter), never the
  category-wide ("all the route tests") or repo-wide suite — those broader reds are the
  wave-gate's to resolve, not the engineer's. **Stateful-DB gates are orchestrator-exclusive
  and serialized:** a pgTAP/RLS/integration verify needs a shared, mutating `db reset`, so
  only the orchestrator ever runs it — fixers verify only the no-DB units
  (typecheck/unit/lint/`deno check`) on their `files_owned` and flag the stateful gate,
  never resetting the shared stack to self-verify (concurrent resets deadlock the container
  on `40P01` and contaminate both runs). This makes the
  [`migrations-and-flags.md`](migrations-and-flags.md) shared-stack pre-flight a no-op for
  fixers: when only one actor ever resets, there is no contention to detect.

**Wave dispatch + the review queue.** When the wave is a coherent multi-task slice
(the default for an architect-planned build — full contract in
[`references/waves.md`](waves.md)), dispatch **all wave engineers in parallel at wave
start** via `Agent` with `run_in_background: true`, each carrying its `files_owned`
allowlist + injected promised contracts + baseline + spec refs + commit policy. Then
hold the CC-semantics reality in mind: **reviewers cannot stand by idle** — a subagent
runs to completion and returns, and one subagent cannot `SendMessage` another; only you
(the orchestrator) dispatch and resume by agent ID. **You are the message bus.** Keep an
ordered **review queue** in your `TaskCreate`/`TaskUpdate` loop-state: when an engineer
returns, its diff becomes a queued review-job (never dropped); **disjoint file-sets
review in parallel, overlapping file-sets serialize** (FIFO within an overlap class);
when a reviewer slot frees, pull the next eligible job; dispatch `backend-reviewer` +
`security-auditor` on each engineer's diff the moment it returns. See
[`references/waves.md`](waves.md) for the coherence contract (no orphan files) and the
Layer-1 (orchestrator-mediated) routing model.

## 2d. Fold the fix back into the wave

When a specialist returns, take its summary and the files it touched, then:

1. **Optionally hotspot-review the fix's diff.** The per-fix `backend-reviewer` +
   `security-auditor` pass is **no longer mandatory on every fix** — by default the
   static gates run **once per wave** at the wave-gate (2e). Run a **hotspot pass** on
   an *individual* diff only when it is high-risk: a security-sensitive surface (authz/
   auth/crypto/secrets/SSRF/input-trust), a large or cross-cutting change, or a re-touch
   of a file a gate already flagged. When you do, fold any **Urgent** (and any in-scope
   suggestion, within budget) finding into this round by routing it to the right fixer —
   **preferring a `SendMessage` resume of the same fixer that wrote the code** (the
   author still holds the context and lands the fix at a fraction of a cold dispatch's
   cost), then **re-enqueue** the new diff for re-review. Spawn a fresh fixer via `Agent`
   only when the original instance is gone or you want clean eyes.
2. **Re-engage the behaviour driver** to re-verify (re-run the affected tests + full
   suite in Suite mode; re-hit the affected endpoint(s) live in Live-API mode). Use
   `SendMessage` to the _same_ driver instance to continue with its context intact;
   spawn a fresh one via `Agent` only for a clean slate. Re-verifying is
   non-negotiable: a fix isn't real until the driver re-verifies the previously-
   failing behaviour passes **and** nothing else regressed — this holds for a
   code-quality or security fix exactly as for a behaviour fix.

Loop back to 2b/2c until every wave engineer has returned and its routed fixes are
resolved, then run the **wave-gate** (2e).

## 2e. The wave-gate — gates run ONCE per wave

The **wave-gate** is the one place repo-wide gates and the static review run. It fires
**only when every engineer dispatched in the wave has returned AND no edit dispatch is
in flight** — the gate-lock precondition, **re-asserted on every wave-gate re-run**, not
just the first. It is an **orchestrator role**, not a dispatched persona (a gate-runner
subagent couldn't `SendMessage`-route findings — only you can). It runs, in order:

1. **The repo-wide Bash batch** — typecheck, lint, unit — **you** run these yourself
   (this is the gate-lock's "authoritative only at wave boundaries" point).
2. **One `backend-reviewer` + one `security-auditor` pass over the WHOLE cumulative wave
   diff** — the union of every fixer's `filesTouched` this wave, **always carrying the
   Step-1 baseline framing** so the user's pre-existing edits aren't flagged, and
   **deduped** against findings already fixed/ledgered this wave. Not per-fix slices —
   one coherent review with full wave context (catches cross-file interactions a
   per-file slice misses).
3. **One `backend-behaviour-driver` re-verify** over the whole wave surface — re-run the
   suite (Suite) / re-hit the in-scope endpoints (Live-API) to prove the wave is
   coherent and regression-free.

Collect every finding from the Bash batch and both gates, group by category and owning
file, and **route each to its fixer — preferring a `SendMessage` resume of the engineer
that authored that file**. When a routed engineer is still busy with a prior fix, **queue
the finding** in the `TaskUpdate` plan and drain it as engineers free up (*nothing the
gate raised is dropped* — same guarantee as the tech-debt ledger). Each routed fix
**folds back into the SAME wave-gate** (re-run the affected gate, not a fresh wave), so
the reviewer→engineer→reviewer cycle stays inside one checkpoint. **Loop the wave-gate**
until the Bash batch is green, both static gates are clean (Urgent clear; suggestions
resolved or in the tech-debt ledger), and the driver re-verifies green with no
regressions — only then does the wave **close** and the next wave's engineers dispatch
(or, on the last wave, proceed to the **final** gates + the done checks).

## Fix-forward discipline (holds for every fix in the loop)

Never reach green by weakening the bar. No `.skip`/`.only`, no deleted assertions, no
disabled gate, no fixed `sleep`/`setTimeout` papering over a race, no test loosened
just to pass, no migration made "safe" by silently dropping a constraint. If a test
legitimately had to change, the new assertion must test the _right_ behaviour and
would have **failed before** the fix — say so explicitly. A suite that's green
because it stopped checking is a regression in disguise.
