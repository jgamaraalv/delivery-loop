# Modes — pick the behaviour driver (detail)

Step-1 detection picks **who verifies behaviour**. `frontend-reviewer` is the
code-quality gate in **every** mode; only the behaviour driver — and how
"re-verify" works — changes. State the mode + driver up front.

| Mode                | When (first match wins)                       | Behaviour driver                  | "Re-verify" after a fix     | In-repo specs? |
| ------------------- | --------------------------------------------- | --------------------------------- | --------------------------- | -------------- |
| **Cypress**         | Cypress installed                             | `cypress-expert`                  | re-run the Cypress suite    | yes (authored) |
| **Playwright-spec** | no Cypress; Playwright installed              | `playwright-expert`               | re-run the Playwright suite | yes (authored) |
| **Playwright-live** | no Cypress, no Playwright; Playwright MCP up  | `playwright-expert` (live via MCP)| re-drive the flow live      | **no** (runtime only) |
| **review-only**     | none of the above                             | `frontend-reviewer`               | re-review the diff          | no             |

**Detection signals (Step 1):**

- **Cypress** — a `cypress` dependency in `package.json`, a
  `cypress.config.{js,ts,mjs,cjs}`, or a `cypress/` directory.
- **Playwright installed** — a `@playwright/test`/`playwright` dependency, a
  `playwright.config.{js,ts,mjs,cjs}`, or a Playwright `e2e/`/`tests/` suite.
- **Playwright MCP up** — the Playwright MCP / `webapp-testing` toolkit is
  available this session.

**Order is the rule — installation order, not spec count, decides.** Pick the
driver by which runner is *installed* first in the order above, **not** by which
runner currently has authored specs. A runner being installed selects it even if a
later-order runner has more specs (or the first-order one has none yet): an empty
`cypress/` with the dep installed still wins over a fully-populated Playwright
suite, because authoring the missing Cypress coverage is the driver's Step-2 job.
"Which one has tests right now" is a tempting shortcut that happens to agree with
the rule in easy repos and silently diverges from it in mixed ones — don't use it.

## Cypress mode (the default)

`cypress-expert` is the behaviour driver and pass/fail authority; the reviewer is
the quality gate on top. The Step-2 loop (`references/loop-procedure.md`) is
written verbatim for this mode.

**Who authors which tests.** The **driver owns the E2E layer** — it authors/fixes/runs
the Cypress E2E suite and root-causes failures (product-bug vs test-defect). The
**fixers author the unit/component tests for their own layer**: `frontend-engineer`
writes the unit tests for the hooks/state/data logic it changed, `ui-ux-specialist`
writes the component tests (and component-level Cypress/RTL tests) for the presentation
it built — the smallest credible mix for what each touched. The driver does **not**
author those unit/component tests; when an in-scope behaviour has no covering test at
the right layer, the driver names the gap precisely (which behaviour, which layer) and
the orchestrator routes the unit/component authoring to the owning engineer (an **E2E**
gap the driver fills itself), then re-runs. The same split holds in Playwright-spec
mode with `playwright-expert` as the E2E driver.

**Core Web Vitals baseline (opt-in).** When the change is explicitly
performance-scoped, the driver captures a CWV baseline (LCP/INP/CLS) as a first-class
run output via the `core-web-vitals` skill — a standardized Lighthouse/trace audit
through the browser MCP reported against the budget, not an improvised `PerformanceObserver`
proxy. It is the frontend analog of the backend latency baseline. Like a backend load
pass it is **opt-in**, not run on every routine cycle (`references/loop-procedure.md` § 2a).

## Playwright-spec mode (no Cypress, Playwright installed)

Identical to Cypress mode with `playwright-expert` as the driver — it **validates
and writes new Playwright specs and runs them**, plays the exact cypress-expert
role in Step 2 (authors coverage, catches regressions, classifies product-bug vs
test-defect, re-runs to confirm). Wherever the loop procedure says `cypress-expert`,
substitute `playwright-expert`.

## Playwright-live mode (no Cypress, no Playwright — but the Playwright MCP is up)

There's no runner to author specs **into**, so `playwright-expert` instead drives
a **live browser through the Playwright MCP** (its `webapp-testing` skill): it
boots/visits the running app, exercises the in-scope flow, inspects the
accessibility snapshot, and verifies behaviour **at runtime**. It does **not**
author or commit any in-repo spec.

The same live-drive capability is **how data-dependent screens get rendered for the
visual gate**. A screen that needs a live backend, auth, or a feature flag to
populate is not a render blocker: the driver **mocks/intercepts** the data (seed the
flag in `localStorage`, stub auth, intercept the route with contract-shaped fixtures
from the harness below), drives the screen to the in-scope states, and captures them
for `ui-ux-reviewer`. "The populated screen needs backend data" is a driver task, not
a reason for the visual gate to fall back to a code diff — and when a real backend is
already reachable (probe it; an API on e.g. `:8083` answers a `curl`), use it
directly. Rendering is downgraded only when the orchestrator's Step-1 render-target
probe found nothing reachable or mockable at all.

- **"Re-verify" = re-drive the flow live**, not re-run a suite. After each fix the
  driver re-walks the affected flow in the live browser and confirms the
  behaviour holds.
- **The verification is ephemeral; the harness must not be** — there's no persisted
  regression suite, so lean on the non-E2E gates (lint/typecheck/unit) too, every
  round, and have the driver persist its drive harness (below) so a re-drive never
  pays the full setup again.
- **Be honest about the gap, and offer the upgrade.** Say plainly that the
  verification was live/one-shot, not a committed gate, and offer to add a
  Playwright setup so future runs author a persisted suite — but don't scaffold
  one unasked. The persisted harness below is the ready raw material when the
  user says yes.

### Persist the live harness (don't let it evaporate as scratch)

Everything the driver builds to make the drive possible — a contract-conformant
mock server (derived from the OpenAPI contract when one exists), its fixtures,
any permission/auth stubs, and probe helpers (frame-timing, wire-decoding) — is
expensive to create and must **outlive the dispatch**. Instruct the driver to:

- **Write the harness to a versionable directory, not MCP scratch**:
  `e2e-harness/<change-slug>/` at the target repo root (preferred), or the
  change folder in the vault when attached to an OpenSpec change. Never leave it
  only in `.playwright-mcp/` or a temp dir — that evaporates with the session.
- **Include a `README.md` with exact re-run steps**: what to start and in which
  order (dev server, mock server), ports, env vars/flags, and how each probe
  helper is invoked — so a later round (or a later session) re-drives from the
  README instead of rebuilding from zero.
- **Reuse it on every re-drive.** The first drive pays the setup; every re-drive
  starts from the harness. The driver reports the harness directory in its status
  block (`filesTouched[]`); carry that path in your loop state and into every
  re-drive dispatch.
- **Tell the reviewer the harness directory is loop tooling**, not feature code —
  it must not be flagged as scope creep or reviewed as part of the feature diff
  (it is also outside the Step-1 baseline: created by the loop, owned by the loop).
- **Committing it is a separate call.** The harness sits in the working tree;
  whether it's committed follows the target repo's commit policy — offer it,
  never commit it unasked.

### Known Playwright-MCP sandbox limitations (don't rediscover these)

Put these in the driver's dispatch prompt up front — they were learned the
expensive way, and trial-and-error rediscovery is the single biggest token cost
of a live round:

- **The in-browser evaluation sandbox** (`browser_run_code_unsafe` /
  `browser_evaluate`-style code) **has no `URL`, no `Buffer`, no `atob`/`btoa`,
  and no `setTimeout`.** Use plain-JS replacements: hand-rolled string/query
  parsing instead of `new URL(…)`, a manual base64 decoder instead of
  `atob`/`Buffer`, and `requestAnimationFrame` loops or the MCP's own
  `browser_wait_for` instead of timers.
- **File access is restricted to the target repo root.** Write every artifact
  the drive needs (fixtures, scratch, the harness itself) under the repo — never
  `/tmp`, never the home directory.
- **Auth cookies don't fit in a tool argument.** A large session cookie cannot be
  set from a single tool argument — passing a multi-kilobyte (>~2KB) cookie to
  `document.cookie` via `browser_evaluate` truncates it silently, so the session
  never authenticates and the drive renders the logged-out app. Authenticate the
  live drive with a standalone Playwright `storageState` script in the harness
  (mint the session out-of-band, load it as the browser's storage state) — never
  in-browser cookie injection for anything larger than a trivial value.
- **The MCP navigator hangs against a Turbopack / Next *dev* server.**
  `browser_navigate` and the snapshot/click calls time out against `next dev` —
  the dev server's open document stream never fires the `load` event, so the
  driver blocks until timeout and then misreads the dead navigation as a product
  regression. So a live MCP render is never driven against a Turbopack dev server:
  drive against a **production build** instead (`next build && next start`) or the
  installed test runner. The same trap applies to any HMR/dev server whose
  response stream stays open; once hit, record the prod-build workaround in the
  harness README so the next round starts from a prod build rather than paying the
  full rediscovery again.
- **The list grows.** When the driver hits a limitation not listed here, it must
  record it in the harness `README.md` and in its status-block `notes` (so agent
  memory persists it) — and it's worth amending this section.

### Heartbeat the long-lived processes before every re-drive

A dev server or mock server that was alive in round 1 may be dead by round 2.
Before each re-drive, the driver must **probe every long-lived process the
drive depends on** (e.g. `curl -sf` the dev-server port and the mock server's
endpoint) and **restart any dead one from the harness README** — instead of
discovering the corpse via a failed first navigation and misreading it as a
product regression. Record each long-lived process's launch command in the
harness README when it's first started. A resurrection is reported in the status
block, never silently absorbed.

## Review-only mode (no runner, no Playwright MCP) — last resort

No behaviour driver is available, so `frontend-reviewer` is the sole driver: it
reviews the in-scope diff, its findings drive the fixes, and after each fix you
**re-review** until clean. The reviewer's clean verdict — **not your own reading of
a `vitest`/unit run** — is the pass/fail authority here; the unit gates are
supporting evidence, and you still never declare green from your own inspection (the
two-authorities rule holds in every mode). Behaviour/regression coverage is
**best-effort** — only the non-E2E gates (lint/typecheck/unit) plus the static
review back it. You must flag the reduced coverage explicitly **and** record a
standing offer to add Cypress or Playwright — that offer is part of the definition
of done in this mode (offer it, never scaffold one unasked).

## Identical across all modes

The `frontend-reviewer` quality gate, the two fixers, category routing, the
severity policy + tech-debt ledger, the feature-flag gate, and fix-forward
discipline are the **same** in every mode. Only the driver and the strength of
behaviour verification differ. When the loop procedure says `cypress-expert`,
read it as "the detected behaviour driver"; when it says "run the suite", read it
as "re-drive the flow live" in Playwright-live mode.
