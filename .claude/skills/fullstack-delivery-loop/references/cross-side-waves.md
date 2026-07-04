# The cross-side wave model — building frontend and backend together (detail)

This is the **one piece unique to `fullstack-delivery-loop`**. Everything else the loop
does is inherited verbatim from the two single-side loops; what changes here is the
unit of work. A single-side loop forms waves from **one** task manifest
(`tasks.frontend.md` *or* `tasks.backend.md`). This loop merges **both** manifests into
one deps graph and cuts **vertical-slice waves** that own frontend **and** backend files
together — so the FE↔BE contract is exercised end-to-end inside the wave that
introduces it, not at the very end after one whole side was built against an unbuilt
other.

Read the single-side wave model first — it defines coherence, "no orphan files", the
orchestrator-held review queue, the gate lock, and Layer-1 routing, none of which
change:
[`../../frontend-delivery-loop/references/waves.md`](../../frontend-delivery-loop/references/waves.md)
· [`../../backend-delivery-loop/references/waves.md`](../../backend-delivery-loop/references/waves.md).

```mermaid
flowchart TD
    M["Merge tasks.frontend.md + tasks.backend.md manifests<br/>into ONE deps graph<br/>(FE.deps may name a BE exports_promised = the API contract)"] --> SLICE["Cut a vertical-slice wave<br/>(deps-closed; may own FE files AND BE files)"]
    SLICE --> DISP["Dispatch the wave's engineers<br/>disjoint tasks in parallel ·<br/>the BE→FE contract chain in deps order<br/>(inject the BE promised contract into the FE dispatch)"]
    DISP --> ACC["accumulate each returned diff<br/>(no static review yet)"]
    ACC --> ALLDONE{"every wave engineer returned<br/>& no edit dispatch in flight?"}
    ALLDONE -->|no| ACC
    ALLDONE -->|yes| GATE["Side-aware wave-gate (ONCE)<br/>repo-wide Bash batch per touched side +<br/>FE files → frontend-reviewer + ui-ux-reviewer<br/>BE files → backend-reviewer + security-auditor<br/>+ each touched driver re-verifies"]
    GATE --> CLEAN{"both touched sides green & clean?"}
    CLEAN -->|"findings"| BACK["route each finding to the authoring engineer<br/>(SendMessage-resume; queue for busy engineers)"]
    BACK --> GATE
    CLEAN -->|yes| MERGE([Slice is mergeable → next wave or Step 3])
```

## A. Merge the two manifests into one deps graph

Each side's architect seeded its `tasks.<side>.md` with a machine-readable task
manifest — `{id, files_owned[], exports_promised[], deps[], persona, spec_refs[]}` (the
schema lives in `spec-driven`'s `tasks-and-apply.md`). The two manifests already share
**one product truth** (the same `proposal.md` + `specs/` + the OpenAPI contract under
`<root>/contracts/`), so they are not two unrelated graphs — they are two halves of one
graph joined at the **contract seam**:

- A **backend** task `exports_promised` the endpoint/handler/contract field.
- A **frontend** task `deps` on that — its data hook or API-service module consumes the
  contract the backend task promises.

Build the combined graph by taking both manifests' nodes and adding these **cross-side
edges**: a frontend task that integrates against an endpoint depends on the backend task
that promises it (read it off the shared OpenAPI contract — backend owns the wire shape,
frontend integrates against it). Where the frontend only consumes an **already-shipped**
API with no backend change in scope, there is no cross-side edge — that slice is
frontend-only and runs as an ordinary single-side wave.

Keep the **per-side `id` namespaces distinct** in your plan (e.g. `BE-1.2`, `FE-3.1`)
so a task's owning side — and therefore its owning `tasks.<side>.md`, its fixer pool,
its gates, and its repo — is never ambiguous. The merge is a *view* you hold in
loop-state; you do **not** rewrite either `tasks.<side>.md` into a combined file (each
side's file stays the authority the archive phase audits).

## B. Cut a vertical-slice wave

A **cross-side wave** is a deps-closed coherent slice of the **merged** graph that you
could commit and merge on its own without breaking either app. The single-side
coherence rules all still hold (every file reachable/used within the wave or earlier;
every `exports_promised` consumed in this wave or a later one; deps-closed; repo green
at the boundary) — the wave just spans both sides.

The canonical cross-side wave is a **vertical slice**: the backend endpoint **and** its
service **and** the migration it needs **and** the frontend data hook **and** the
component that renders it **and** both sides' tests — everything for one user-observable
capability, built together. Cut slices this way, not as horizontal bands:

- **Good (vertical):** "Create-invoice" = `POST /invoices` + its service + the
  `invoices` migration + the `useCreateInvoice` hook + the `<InvoiceForm>` + both sides'
  tests. The contract is exercised end-to-end at this wave's boundary.
- **Bad (horizontal):** "all the backend endpoints" as wave 1, "all the frontend
  screens" as wave 2 — that is the build-one-side-then-the-other pattern this loop
  exists to replace, and it defers every contract mismatch to the end.

**Orphan smells specific to the seam** (split or grow the wave): a backend endpoint with
no frontend consumer landing in this wave or a later one; a frontend hook integrating
against an endpoint whose backend task isn't in this wave or an earlier one (it would
integrate against an unbuilt contract); a contract field added on one side with no
counterpart on the other.

When a proposed slice is large or its coherence is ambiguous, **`AskUserQuestion`** to
confirm the grouping before dispatching.

## C. Sequence the contract seam *inside* one wave

The seam is a `deps` edge like any other — so the rule is the existing one: **a strict
linear deps chain is ONE wave, dispatched in deps order, gated once.** A
backend→frontend contract chain is exactly that chain across the seam. Two ways to run
it, both inside the single wave:

1. **Sequential across the seam** — dispatch the backend task(s), let the endpoint land
   and the backend driver confirm it answers, then dispatch the frontend task with the
   real contract. Simplest; correct when the frontend genuinely can't start until the
   shape is real.
2. **Parallel with the promised contract injected** — dispatch both at wave start, and
   inject the backend task's `exports_promised` (the exact route + request/response
   shape from the OpenAPI contract) into the frontend dispatch so it **imports/integrates
   against the promised contract** rather than waiting. The frontend can build its hook
   and component against the contract while the backend implements behind it; the
   wave-gate's driver re-verify proves they actually meet. Prefer this when the contract
   is settled in the spec (it usually is — that's what `contracts/` is for).

Either way it is **one wave with one wave-gate** — never a backend wave followed by a
separate frontend wave. Splitting the seam into two waves re-introduces the per-side
sequencing and the late contract-integration this loop removes, and is a defect.

Disjoint tasks within the wave (a backend task and a frontend task that don't share a
contract edge, or two independent vertical slices grouped into one wave) dispatch in
**parallel** at wave start, each with its disjoint `files_owned` allowlist — exactly as
in the single-side model. Same-file safety is by construction (disjoint allowlists);
across sides the allowlists are disjoint a fortiori (different directories, often
different repos).

Each engineer — FE or BE — also carries the single-side **scoped-test directive**
unchanged (see each side's `waves.md` §B): verify with a **change-scoped** run over its
own `files_owned`, never the category-wide or repo-wide suite. A cross-side wave makes
this sharper, not looser — both sides are being edited at once, so an FE engineer that
ran "all the component tests" (or a BE engineer that ran "all the route tests") would
hit reds from the *other* in-flight tasks on its own side and waste its turn triaging
them. Proving each touched side's broad suites green is the **side-aware wave-gate's**
job (§D), gate-locked to fire only once no edit dispatch is in flight.

### Worked dispatch order for one cross-side slice

For an "export invoice" slice whose merged chain is `BE-1.1 migration → BE-1.2 service
→ BE-1.3 route(+test) → FE-2.1 hook → FE-2.2 button(+e2e)` (FE-2.1 `deps` BE-1.3, the
API contract), the orchestrator runs **one** wave:

1. Dispatch `database-engineer` on BE-1.1, then `backend-engineer` on BE-1.2→BE-1.3 in
   deps order (BE-1.1→1.2→1.3 is a chain; sequence it).
2. Dispatch `frontend-engineer` on FE-2.1 **either** after BE-1.3 lands **or** in
   parallel with the BE chain with BE-1.3's promised contract (the OpenAPI
   request/response shape) injected, so it integrates against the contract instead of
   waiting. Then `ui-ux-specialist` on FE-2.2 (`deps` FE-2.1).
3. When every engineer has returned, run the **one** side-aware wave-gate (§D): both
   drivers re-verify, FE reviewers over the FE files, BE reviewers over the BE files.

That is one wave, one gate — not a backend wave followed by a frontend wave. A second,
*independent* slice (say "archive invoice", sharing no files or contract with export)
is its own vertical slice: group it as a second disjoint slice in the same wave when
both stay small and coherent, or run it as the next wave — but never interleave its
files into export's slice, and never split *either* slice across two side-keyed waves.

## D. The side-aware wave-gate

The wave boundary — every wave engineer returned, all diffs accumulated, no edit
dispatch in flight — is the one seam where the repo-wide gates and the once-per-wave
static review fire. The gate is the union of both single-side wave-gates, **scoped to
the side(s) the wave actually touched**:

- **Repo-wide Bash batch** (typecheck/lint/unit) on **each touched side**, with its own
  commands. In a split-repo setup, run each side's batch in its own repo.
- **Static review, side-partitioned over the cumulative wave diff:**
  - frontend files (`.tsx/.ts/.js` under the FE tree) → **one** `frontend-reviewer`
    (code) + **one** `ui-ux-reviewer` (rendered pixels);
  - backend files (`.ts/.js` under the BE tree) → **one** `backend-reviewer` (code) +
    **one** `security-auditor` (OWASP + race/TOCTOU);
  - a cross-side wave runs **all four**, each given **only its side's portion** of the
    diff (don't hand the backend diff to `ui-ux-reviewer` or the frontend diff to
    `security-auditor` — wasted tokens and noise). A frontend security lane (XSS sink,
    unchecked `postMessage`, token/secret, open redirect, dep addition) still pulls
    `security-auditor` onto the frontend portion too, per the classification tables.
- **Re-verify once per touched driver** over the whole wave surface for that side: the
  frontend driver (re-run suite / re-drive live, capturing the wave's screenshots for
  the visual pass) **and** the backend driver (re-run suite / re-run collection / re-hit
  the live API). A cross-side wave is only mergeable when **both** touched drivers are
  green and **neither** side regressed — this is where the contract is proven to hold
  end-to-end.

Route each finding to its owning fixer via `SendMessage`-resume (the author holds the
context); findings for a still-busy engineer wait in the `TaskUpdate` queue and drain
when it frees — disjoint fixes parallel, shared-file fixes serialize. Fold each fixed
diff back into the **same** wave-gate and loop until both touched sides are green +
clean. The wave-gate is an **orchestrator step, not a new agent**.

The final gate (once **all** waves are green) is the union final pass: a final
`frontend-reviewer` + `ui-ux-reviewer` + `backend-reviewer` + `security-auditor` over
the whole in-scope diff **plus** the three mandatory `review-panel` quality reviewers
(`sr-reviewer`, `sa-reviewer`, `qa-reviewer`) — final-gate only, never per wave.

## E. Reconciling with the contract / drift gate

Because both sides are **live in one loop-state**, a contract change discovered
mid-wave is handled in-session rather than via the cross-session ripple note. When the
backend driver or a reviewer surfaces that the implemented contract must differ from the
spec (or a frontend integration reveals the shape is wrong), it is **drift** — run the
two-tier gate from
[`../../spec-driven/references/loop-integration.md`](../../spec-driven/references/loop-integration.md):
a contract change is **product-tier** (it ripples cross-side by definition), so
`AskUserQuestion`; on approval, amend the shared `specs/` + the OpenAPI contract, run
the full **amendment sweep across both sides' artifacts**, commit, then route the fix to
**both** sides within the **same** wave (re-open the affected `tasks.<side>.md` boxes,
re-verify both drivers). You don't flip a side to `in-progress` and wait for another
session — you fix both halves of the seam now. Fall back to the formal ripple note only
when a side is genuinely outside this run's scope.

## F. Sizing — vertical and proven

The single-side sizing rule holds (size is bounded by coherence, not file count; confirm
large/ambiguous groupings with `AskUserQuestion`). The cross-side emphasis is about
**where the slice line falls**, and it cuts two ways:

- **Never split one capability by side.** A one-slice wave whose backend and frontend
  tasks form a strict chain runs its engineers in deps order across the seam and is
  gated once — splitting it into a backend wave and a frontend wave is the anti-pattern
  this model exists to remove.
- **Keep the wave's *total* surface small enough that the two-driver re-verify can prove
  it.** Don't bundle many unrelated capabilities into one wave — a gate failure across
  six slices is expensive to localize. The default is a wave per vertical slice.

Those two pulls meet at a practical middle: **independent slices may share one wave when
each stays small and coherent** (e.g. a frontend-only toggle and a backend-only cleanup
job that touch nothing in common — dispatch them as disjoint slices in one wave, gated
once per side). The judgment is "is this wave still localizable if the gate fails?", not
"one slice maximum". What is *never* allowed is the side-split: even a large change with
five capabilities is five (or fewer) vertical slices, never a backend half and a
frontend half.
