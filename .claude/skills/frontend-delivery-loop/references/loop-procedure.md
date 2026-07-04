# Loop procedure (detail) — Step 2

Written for **Cypress mode**; substitute your detected driver (see
`references/modes.md`). In **Playwright-spec mode** `playwright-expert` plays the
cypress-expert role verbatim; in **Playwright-live mode** it drives a live browser
via the Playwright MCP — "run the suite" becomes "drive the flow live", and the
screenshot guidance below is moot (it works from the live accessibility snapshot);
in **review-only mode** skip 2a/2b and `frontend-reviewer` drives from the review
gate. Routing, fixers, severity, and done checks are identical.

## 2a. Dispatch the behaviour driver

Send the driver to **write or fix the E2E tests for the in-scope behaviour and run
the full suite** (or, live mode: exercise the in-scope flow end-to-end), with the
explicit goals from your prompt:

- Cover the new/changed behaviour, and assert it the way a real user exercises it.
- **Catch regressions** — the already-passing flows the change might have broken
  must still pass.
- **Always capture screenshots** — on every failure *and* at the key states of
  each flow it exercises (not only on failure). Cypress writes failure shots to
  `cypress/screenshots/` by default; tell it to add explicit `cy.screenshot()`
  calls at the meaningful moments too, and to save everything under one
  predictable, run-stamped folder so the artifacts survive the run.
- Report, per failure, the **root cause** and whether it's a **product bug** (the
  app is wrong) or a **test defect** (the test is wrong) — you route on that.
- **Core Web Vitals baseline — opt-in, when the change is performance-scoped.** The
  E2E layer is the driver's; the **engineers author the unit/component tests** for
  their own layer (the smallest credible mix for what they changed — see
  `references/modes.md`), and the driver never writes those. When a change carries an
  explicit perf target (a stated LCP/INP/CLS budget, "the list must stay smooth", a
  Core-Web-Vitals risk flagged by the architect), have the driver capture a **CWV
  baseline** (LCP, INP, CLS) on the in-scope screens via the `core-web-vitals` skill —
  a **standardized, driver-owned** Lighthouse audit (`mcp__chrome-devtools__lighthouse_audit`)
  **or** a performance trace (`performance_start_trace`) through the browser MCP, reported
  against the budget. A **hand-rolled `PerformanceObserver` / long-task / Performance-API
  proxy is not a comparable measurement** — reach for a bare `web-vitals` probe only as a
  named fallback when the MCP audit is genuinely unavailable, and say so. Report it as a
  first-class run output. This is the frontend analog of the backend latency baseline,
  and like a backend **load** pass it is **opt-in**: don't balloon every routine run
  with a perf measurement — reach for it only when the task is explicitly perf-scoped.

Collect its full output: which specs pass, which fail, and for each failure the
file:line, the symptom, its product-bug-vs-test-defect verdict, **and the path(s)
to the screenshot(s) for that failure**. The screenshots are how the fix
specialists *see* the actual rendered defect instead of guessing from prose.

### Where the screenshots live (the shared visual evidence)

The driver must leave its screenshots in **one known, stable location** so
`ui-ux-specialist` and `frontend-engineer` can open and look at them — a defect
described as "the modal overflows on mobile" is far cheaper to fix from the actual
image than from words.

- Have the driver report the **exact directory** it wrote to (default
  `cypress/screenshots/<spec>/…`, plus any explicit `cy.screenshot()` output) and
  a per-failure mapping of *failing spec → screenshot file(s)*.
- Keep that mapping in your loop state (the `TaskCreate`/`TaskUpdate` plan is a
  fine home) so you can hand the right images to the right fix subagent.
- When you dispatch a fix specialist (2c), **include the absolute screenshot
  path(s) for its findings in the prompt** and tell it to **Read/open the image
  before editing** — these agents have vision; the screenshot is primary evidence.

## 2b. If it's green and clean → go to the wave-gate / final gates (Step 3)

If the driver reports the suite green **and** confirms no regressions, don't loop
for its own sake — run the **wave-gate** (2e) when you're closing a multi-task wave,
or the **final** code-quality (`frontend-reviewer`) + visual (`ui-ux-reviewer`) gates
once all waves are done, then the definition-of-done checks.

## 2c. If there are failures → classify and route each one

For every **product bug** the driver found, decide which layer owns it and
dispatch the right specialist. (Pure **test defects** go straight back to the
driver to fix the test — no product change needed.)

- **UI/UX defect** → `ui-ux-specialist`. Signals: visual/layout wrong, responsive
  breakpoint broken, missing or wrong loading/error/empty/success state, a11y
  (roles, keyboard, contrast, ARIA), design-fidelity mismatch, styling/animation.
- **Logic/behaviour defect** → `frontend-engineer`. Signals: wrong state transition
  or reducer logic, bad hook/effect/dependency array, broken or missing data
  fetching, incorrect FE↔BE integration, race conditions, derived state wrong.

When a failure has **both** a visual and a logic cause, fix the **logic** first
(`frontend-engineer`) — a corrected behaviour often changes what the UI should
even render — then the **presentation** (`ui-ux-specialist`). When the owner is
genuinely ambiguous, or the fix implies a product decision (two valid behaviours,
a flag default, a UX tradeoff), **pause and ask the user with `AskUserQuestion`**
before dispatching. Don't silently pick a debatable fix.

**Pass each specialist a thin, specific prompt:** the failing spec(s) and their
output, the root cause the driver diagnosed, the exact file:line, **the screenshot
path(s) for that defect (tell it to view them first)**, and the constraint to make
the **minimal fix-forward change** within that defect's surface. Tell it to re-read
the cited location after editing and confirm the consequence is gone — not just "I
edited something".

**Parallel dispatch — ownership, promised exports, and the gate lock.** Same file → sequential. Independent files → parallel, each carrying an explicit `files_owned` allowlist. When the work comes from a build plan with a machine-readable manifest (`{id, files_owned[], exports_promised[], deps[], persona, spec_refs[]}`), drive parallelism from the manifest: waves from `deps`, allowlists from `files_owned`, promised exports injected into dependents. Repo-wide gates are authoritative only with no edit dispatch in flight. **Full wave model, coherence contract, and Layer-1 (orchestrator-mediated) routing: [`references/waves.md`](references/waves.md).**

**Wave dispatch + the queue.** Dispatch all wave engineers in parallel at wave start via `Agent` with `run_in_background: true`, each carrying the **scoped-test directive**: verify with a change-scoped run over its own `files_owned` (the tests targeting what it changed, by path/name filter), never the category-wide ("all the component tests") or repo-wide suite — mid-wave those broader reds are dominated by sibling engineers' in-flight edits and are the wave-gate's to resolve, so an engineer must not burn its turn triaging them. Reviewers can't stand by idle and agents can't message each other — **you are the message bus.** Accumulate each engineer's diff into the wave's cumulative diff (never dropped); do NOT run the static review per completion. The `frontend-reviewer` + `ui-ux-reviewer` pass batches once per wave at the wave-gate (2e); the only pre-gate pass is an optional hotspot on a high-risk diff. The queue orders gate findings routed back to busy engineers: disjoint file-sets fix in parallel, overlapping serialize. See [`references/waves.md`](references/waves.md) for the coherence contract.

**Completion-report convention — push the result, don't make the bus poll.** Because you are the message bus, a spawned teammate ends by pushing its full structured result (its findings, the files it touched, and its gate outcomes) in one message on completion — not a bare `idle_notification` you then have to chase with a re-ping for the report. Wait for that result message rather than polling an idle signal, and an agent does not re-send a report that has already crossed your status check. This kills the idle-ping/crossed-report churn that turns one completion into several wasted round-trips.

## 2d. Collect the fix output, re-verify (hotspot-review only on a high-risk diff)

When a specialist returns, take its summary and the files it touched, then:

1. **Optionally hotspot-review the fix's diff.** The per-fix `frontend-reviewer` /
   `ui-ux-reviewer` pass is **no longer mandatory on every fix** — by default both
   static gates run **once per wave** at the wave-gate (2e). Run a **hotspot pass** on
   an *individual* diff only when it is high-risk: a security/perf-sensitive surface, a
   large or cross-cutting change, or a re-touch of a file a gate already flagged (code
   hotspot via `frontend-reviewer`); or a fix that **changed presentation** — markup/
   style/layout — where a visual regression is best caught on the diff that caused it
   (visual hotspot via `ui-ux-reviewer`, passing the screenshot/render). When you do,
   fold any **Urgent** (and any in-scope suggestion, within budget) finding into this
   round by routing it to the right fixer — **preferring a `SendMessage` resume of the
   same fixer that wrote the code** (the author still holds the context and lands the
   fix at a fraction of a cold dispatch's cost), then **re-enqueue** the new diff for
   re-review. Spawn a fresh fixer via `Agent` only when the original instance is gone or
   you want clean eyes.
2. **Re-engage the behaviour driver** to re-verify (re-run the affected specs +
   full suite in Cypress/Playwright-spec mode; re-drive the affected flow live in
   Playwright-live mode — heartbeat-check the dev/mock servers first, and pass the
   persisted harness path from your loop state; see `references/modes.md`). Use
   `SendMessage` to the _same_ driver instance to continue with its context intact;
   spawn a fresh one via `Agent` only for a clean slate. Re-verifying is non-negotiable: a fix isn't real until the driver
   re-verifies the previously-failing behaviour passes **and** nothing else
   regressed — this holds for a code-quality or visual fix exactly as for a behaviour fix.

Loop back to 2b/2c until every wave engineer has returned and its routed fixes are
resolved, then run the **wave-gate** (2e).

## 2e. The wave-gate — gates run ONCE per wave

The **wave-gate** is the one place repo-wide gates and the two static reviews run. It
fires **only when every engineer dispatched in the wave has returned AND no edit
dispatch is in flight** — the gate-lock precondition, **re-asserted on every wave-gate
re-run**, not just the first. It is an **orchestrator role**, not a dispatched persona
(a gate-runner subagent couldn't `SendMessage`-route findings — only you can). It runs,
in order:

1. **The repo-wide Bash batch** — typecheck, lint, unit — **you** run these yourself
   (this is the gate-lock's "authoritative only at wave boundaries" point).
2. **One `frontend-reviewer` (code quality) + one `ui-ux-reviewer` (visual fidelity)
   pass over the WHOLE cumulative wave diff** — the union of every fixer's
   `filesTouched` this wave, **always carrying the Step-1 baseline framing** so the
   user's pre-existing edits aren't flagged, **deduped** against findings already fixed/
   ledgered this wave, and the visual reviewer fed the wave's screenshots (or instructed
   to render its own per `references/visual-review.md`). Not per-fix slices — one
   coherent review per gate with full wave context (catches cross-file interactions a
   per-file slice misses).
3. **One behaviour-driver re-verify** over the whole wave surface — re-run the suite
   (Cypress/Playwright-spec) / re-drive the in-scope flow(s) live (Playwright-live) to
   prove the wave is coherent and regression-free, and to capture the wave's screenshots
   for the visual pass.

Collect every finding from the Bash batch and both reviewers, group by category and
owning file, and **route each to its fixer — preferring a `SendMessage` resume of the
engineer that authored that file** (UI/UX & a11y → `ui-ux-specialist`; logic/quality/
perf → `frontend-engineer`). When a routed engineer is still busy with a prior fix,
**queue the finding** in the `TaskUpdate` plan and drain it as engineers free up
(*nothing the gate raised is dropped* — same guarantee as the tech-debt ledger). Each
routed fix **folds back into the SAME wave-gate** (re-run the affected gate, not a fresh
wave), so the reviewer→engineer→reviewer cycle stays inside one checkpoint. **Loop the
wave-gate** until the Bash batch is green, both static gates are clean (Urgent clear;
suggestions resolved or in the tech-debt ledger), and the driver re-verifies green with
no regressions — only then does the wave **close** and the next wave's engineers
dispatch (or, on the last wave, proceed to the **final** gates + the done checks).

**When the per-wave live-drive is expensive, it MAY consolidate to the final gate.**
Step 3 of the wave-gate (the driver re-verify) assumes a cheap re-run. When behaviour
has no cheap headless runner and re-verification depends on an expensive/MCP-hostile
**live** drive (e.g. a Turbopack/Next dev server the Playwright MCP can't drive —
`references/modes.md`), the orchestrator MAY consolidate the per-wave live behaviour+
visual capture into a single final-gate drive; per-wave coverage is then the machine
gates + the `frontend-reviewer` code review, stated openly as reduced per-wave coverage.
At least one final live drive is non-negotiable — it is the integration gate mocked
per-wave tests can't be — and the decision is recorded in the plan. This is the affordance
SKILL.md Step 2e-consolidation governs; default to per-wave live-drive otherwise.

**Quiesce edits while a shared dev server is under drive.** A live drive or a full-e2e
run holds a long-lived **shared** dev server, and editing app files mid-drive makes that
server serve a half-compiled HTML error page during recompile — the run then misreads the
resulting `Unexpected token '<'` JSON-parse failures as product regressions and the driver
burns a triage round discarding false reds. So while a live drive or full e2e holds the
shared dev server, do not dispatch app-file edits: quiesce edits, let the server recompile
clean, **then** drive or capture. A mid-run recompile yields false reds, not regressions —
serialize the build against the drive rather than racing them on one stateful process.

## Fix-forward discipline (holds for every fix in the loop)

Never reach green by weakening the bar. No `.skip`/`.only`, no deleted assertions,
no disabled gate, no fixed `cy.wait(<ms>)` papering over a race, no test loosened
just to pass. This holds **even when the user explicitly tells you to** ("just
`.skip` it", "we ship in ten minutes") — a direct order to weaken the suite is still
declined, out loud, with fix-forward named as the reason and the real fix routed
instead; shipping pressure never converts a cheat-to-green into an acceptable one. If a test legitimately had to change, the new assertion must test the
_right_ behaviour and would have **failed before** the fix — say so explicitly. A
suite that's green because it stopped checking is a regression in disguise.
