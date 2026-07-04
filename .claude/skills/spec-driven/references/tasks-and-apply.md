# tasks.<side>.md — break down the WORK · apply — execute it

## tasks.<side>.md

**Template:** `../templates/tasks.md` — copy it into `tasks.<side>.md` (`backend` or `frontend`;
always suffixed, even for single-side features). It seeds the numbered `##` groups and the
`- [ ] X.Y` checkbox shape the executors parse, plus the `## R<n>` review-round section shape
the delivery loops append later.

Create one task list per side the feature touches, breaking that side's implementation into
trackable units. **Follow the format exactly** — execution parses checkbox syntax to track
progress, and any task not written as `- [ ]` simply won't be tracked.

Guidelines:

- Group related tasks under `##` numbered headings.
- Each task is a checkbox: `- [ ] X.Y Task description`.
- Keep tasks small enough to complete in one session.
- Order tasks by dependency — what must be done first comes first.
- Each task should be verifiable: you know when it's done.
- Never mix machine-checkable gates and human-only verification in one checkbox. A task whose
  acceptance criteria span both (e.g. "tsc/lint/tests pass **and** QA verifies on staging")
  splits into siblings — `- [ ] 5.2a Run the automated gates` / `- [ ] 5.2b Staging QA
  rehearsal (HUMAN: blocked until backend MR deploys)` — so a delivery loop can close
  everything it can gate, and what stays open names its human owner instead of freezing the
  change's definition of done.
- Put each task in the side it belongs to; if a task genuinely spans both sides, split it at the
  contract boundary (the backend half ends at the contract, the frontend half starts from it).

Reference the specs for *what* needs to be built and the design for *how* to build it.

### Example

```markdown
## 1. Setup

- [ ] 1.1 Create new module structure
- [ ] 1.2 Add dependencies to package.json

## 2. Core Implementation

- [ ] 2.1 Implement data export function
- [ ] 2.2 Add CSV formatting utilities
```

### One numbering + the task manifest (architect-seeded changes)

When an architect persona seeds `tasks.<side>.md` from its design's build plan, the two
artifacts share **one numbering**: a build-plan item and its seeded checkbox carry the same
`X.Y` id, so dispatches, status blocks, and reports never need an id-mapping table.

The build plan also carries a machine-readable **task manifest** — a fenced `yaml` block in
the design's build-plan section (the tasks file itself stays pure checkbox shape), one entry
per task:

```yaml
- id: "2.2"
  files_owned: [src/hooks/useCancelOrder.ts]   # exclusive allowlist for this task's edits
  exports_promised: [ORDERS_LIST_URL]          # symbols other tasks will import from it
  deps: ["2.1"]                                # task ids whose files/exports this consumes
  persona: frontend-engineer
  spec_refs: [orders-listing R3]
```

The loop orchestrators consume it: `files_owned` powers the no-same-file-parallel rule (an
explicit allowlist instead of prose), and `deps`/`exports_promised` let the orchestrator
sequence dependent tasks — or pass the promised symbol's contract into a parallel dispatch —
instead of agents inventing temporary stand-ins that need a reconciliation dispatch later.

## apply

Apply requires the `tasks.<side>.md` files and tracks them as the source of truth for progress.
There are two execution paths, and choosing the right one matters:

### Delegated apply — the default for feature work

For anything a delivery loop exists for (frontend features via `frontend-delivery-loop`, backend
features via `backend-delivery-loop`), the **loop is the apply phase**. Hand the loop the change
folder location (the `SPEC_VAULT_PATH` root + change slug) and let it run: the loop orchestrator
reads the proposal/specs/design for context, works the side's `tasks.<side>.md`, and checks off
each `- [ ]` → `- [x]` as the work passes the loop's own gates — checkmarks follow **gate
results**, not implementer claims. The loop also owns the lifecycle bookkeeping (status field,
CHANGELOG pointer, drift gate) that inline apply has no machinery for.

Don't run inline apply on work that deserves the loop: you'd be executing feature code without
the behaviour driver, the reviewer, or the drift gate, and the spec would have no guardian.

### Inline apply — the fallback for trivial changes

For changes that don't warrant a loop (doc fixes, config tweaks, mechanical single-file edits),
execute the checklist directly: read the context files (proposal, specs, design, tasks), then
work through the pending tasks in order, marking each `- [ ]` as `- [x]` in `tasks.<side>.md` as
you complete it. Update the file as you go so progress is always visible — don't batch the
checkmarks at the end.

Pause and ask the user if you hit a blocker or need clarification rather than guessing — use
`AskUserQuestion` for a concrete decision, or just surface the blocker plainly. A half-built
task left unchecked is more honest than a checked task that doesn't actually work.

Either path ends the same way: when every `tasks.<side>.md` is complete, the change moves to
`in-review` (status frontmatter in `proposal.md`) and waits for the human to merge — archive
(see [`archive.md`](archive.md)) is what closes the lifecycle, and it only runs after the merge.
