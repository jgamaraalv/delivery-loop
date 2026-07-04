# Modes — pick the behaviour driver (detail)

Step-1 detection picks **who verifies behaviour**. `backend-reviewer` (code
quality) and `security-auditor` (OWASP + race/TOCTOU) are the static gates in
**every** mode; only the behaviour driver — and how "re-verify" works — changes.
State the mode + driver up front.

| Mode            | When (first match wins)                          | Behaviour driver                       | "Re-verify" after a fix      | In-repo tests? |
| --------------- | ------------------------------------------------ | -------------------------------------- | ---------------------------- | -------------- |
| **Suite**       | a test runner installed                          | `backend-behaviour-driver`                | re-run the suite             | yes (authored) |
| **Postman**     | no runner; Postman MCP + a collection covers the service (and it's reachable) | `postman-expert` (runs the collection) | re-run the collection        | **no** (persisted in the Postman workspace) |
| **Live-API**    | no runner; the service boots locally             | `backend-behaviour-driver` (live HTTP)    | re-hit the endpoint(s) live  | **no** (runtime only) |
| **review-only** | none of the above                                | `backend-reviewer` + `security-auditor`| re-review the diff           | no             |

**Detection signals (Step 1):**

- **Test runner installed** — a `jest`/`vitest`/`mocha`/`ava`/`tap`/`node:test`
  dependency (or the stack's equivalent — `pytest`, `go test`, JUnit), a
  `vitest.config`/`jest.config`/`*.test.*` suite, or a `test`/`test:integration`
  script in `package.json`. Note whether integration tests need a DB / test
  container and how it's started.
- **Postman available** — the Postman MCP is connected (`getAuthenticatedUser`
  succeeds via `postman-expert`) **and** a collection covering the in-scope service
  exists (or an OpenAPI spec to generate one from) **and** the service is reachable
  (boots locally or a target environment URL is provided).
- **Service boots locally** — there's a `start`/`dev` script (and a reachable
  DB/container) so the app can be launched and its HTTP API exercised.

**Precedence when signals overlap (first match still wins).** More than one signal
can be true at once: a service that boots *and* ships a Postman collection matches
both Postman and Live-API. First match wins regardless — **Postman beats Live-API**
because a persisted collection re-runs as a regression gate while live HTTP is
one-shot. Name the mode you picked and the lower-precedence one you ruled out. And a
**placeholder `test` script** — the npm-init `echo "Error: no test specified" &&
exit 1`, or anything with no real runner behind it — is **not** a runner: it never
satisfies Suite, so fall through to the next live signal.

## Suite mode (the default)

`backend-behaviour-driver` is the behaviour driver and pass/fail authority; the
reviewer and the security-auditor are the static gates on top. The Step-2 loop
(`references/loop-procedure.md`) is written verbatim for this mode. **The engineers
author the suite** — each implementer (`backend-engineer` / `database-engineer` /
`websocket-engineer`) writes the unit / integration (real DB or test container) /
contract / smoke tests for its own layer, the smallest credible mix for what it
changed. The driver **runs** that suite and root-causes failures (product-bug vs
test-defect); it does **not** author tests. When in-scope behaviour has no covering
test, the driver names the gap precisely and the orchestrator routes the authoring
to the owning engineer.

## Postman mode (no runner, but a collection covers the service)

`postman-expert` is the behaviour driver and pass/fail authority. It works through
the preloaded `postman` skill's workflows via the Postman MCP: keeps the collection
in sync with the OpenAPI spec/code, authors request-level tests and example
responses (assertions on status code, response envelope, persisted state — chained
through environment variables, never hardcoded), and runs the collection against
the booted/reachable service with `runCollection`.

- **"Re-verify" = re-run the collection** after each fix and confirm the in-scope
  requests pass with no regressions across the rest of the collection.
- **Evidence:** `runCollection` returns aggregate results only — the driver drills
  into each failure with `getCollectionRequest`/`getCollectionResponse` plus the
  service's server/DB logs, and reports per failure: root cause, product-bug vs
  collection-defect, evidence path(s).
- **The suite persists, but outside the repo.** The collection is a real,
  re-runnable regression suite — stronger than Live-API's one-shot verification —
  but it lives in the Postman workspace, not in version control. Say so in the
  final report, and offer to add an in-repo runner (don't scaffold one unasked).
- `postman-expert` edits collections/environments/specs only — **never product
  code**; product bugs route to the fixers like in every mode.

## Live-API mode (no runner, but the service boots) — the driver's first-class real-test identity

This is the `backend-behaviour-driver`'s core identity, not a fallback: there's no
runner to author tests **into**, so the driver **drives the running service over
HTTP** the way the frontend's playwright-expert drives a real browser. It boots/visits
the app, exercises the in-scope endpoint(s) and flow(s) with real requests, asserts on
status code, response envelope, persisted state, and side effects, and inspects the
server/DB logs to verify behaviour **at runtime**. It does **not** author or commit any
in-repo test.

- **Pick the most deterministic live path, in this order:** **Postman `runCollection`**
  (when a collection covers the service — but if Postman is fully available this is
  Postman mode, which already won detection; in Live-API mode it means an ad-hoc
  collection) → the **`/verify` skill** (deterministic app launch + behaviour check,
  no setup) → a **curl / HTTP-client script** for request-by-request inspection.
  **State the path you chose AND the higher-preference path(s) you ruled out and why**
  (the same "say what you rejected" discipline mode detection uses) — e.g. "no Postman
  collection → `/verify` chosen over a raw curl script because it's a deterministic,
  setup-free launch". Persist any re-runnable drive harness (mock/seed/probe helpers + a
  re-run README) in the target repo so a re-verify repeats cheaply instead of being
  re-improvised.
- **The behaviour driver verifies a latency baseline every run** — from runCollection
  metrics, server timing, or your own request timing — **as a first-class run output
  alongside status/envelope/persisted-state, never deferred to the reviewer as a
  watch-item.** Reach for a dedicated **load tool** (autocannon/k6/wrk)
  **only when the change is explicitly performance-scoped** (a stated p95/p99 target or
  throughput requirement); don't balloon every run with a load pass.
- **"Re-verify" = re-hit the endpoint(s) live**, not re-run a suite. After each fix
  the driver re-walks the affected flow against the running service and confirms the
  behaviour holds.
- **Behaviour is verified but ephemeral** — there's no persisted regression suite.
  Lean on the non-suite gates (lint/typecheck/unit if any) too, every round.
- **Be honest about the gap, and offer the upgrade.** Say plainly that the
  verification was live/one-shot, not a committed gate, and offer to add a test
  runner so future runs author a persisted suite (authored by the engineers) — but
  don't scaffold one unasked.

## Review-only mode (no runner, can't boot) — last resort

No behaviour driver is available, so `backend-reviewer` + `security-auditor` are
the sole drivers: they review the in-scope diff, their findings drive the fixes, and
after each fix you **re-review** until clean. Behaviour/regression coverage is
**best-effort** — only the non-suite gates (lint/typecheck, any unit tests) plus the
static review and security audit back it. Flag the reduced coverage explicitly and
offer to add a test runner.

## Identical across all modes

The `backend-reviewer` quality gate, the `security-auditor` security gate, the two
fixers, category routing, the severity policy + tech-debt ledger, the migration &
feature-flag safety gates, and fix-forward discipline are the **same** in every
mode. Only the driver and the strength of behaviour verification differ. When the
loop procedure says `backend-behaviour-driver`, read it as "the detected behaviour
driver" (`postman-expert` in Postman mode); when it says "run the suite", read it as
"re-run the collection" in Postman mode and "re-hit the flow live" in Live-API mode.

> The Suite / Live-API behaviour driver is **`backend-behaviour-driver`** — the older
> name `backend-test-engineer` no longer exists and must never appear; and that driver
> **runs** the suite, while the **engineers author** their own layer's tests.
