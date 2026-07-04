# loop-integration — how a delivery loop drives a change through the lifecycle

This reference is shared by `frontend-delivery-loop` and `backend-delivery-loop` (each links here
from its "spec lifecycle" section) so the lifecycle rules exist in exactly one place. "The vault"
below is the resolved OpenSpec root (`SPEC_VAULT_PATH`, falling back to `./openspec`); "your side"
is `frontend` or `backend` per the loop; "the other side" is the opposite one.

## Detect, attach, or create (loop Step 1)

Every loop run is anchored to an OpenSpec change — the spec is the contract the loop delivers
against, so the loop never runs without one. There is always a spec to create, read, or edit;
the only question is which of the three you're doing. Resolve the vault root first
(`SPEC_VAULT_PATH`, falling back to `./openspec`), then establish the change one of three ways,
in order:

1. **Named** — the user gives a change slug or folder: use it.
2. **Detected** — no slug named, so scan `<root>/changes/*/` for an open change (`proposal.md`
   `status:` is `draft`, `in-progress`, or `in-review`) whose proposal/specs match the scope —
   the files, flows, or capability the user named. One clear match → attach to it (this is the
   "scope maps to one" case, now done by actually looking rather than waiting to be told).
   Several plausible matches → `AskUserQuestion` to let the user pick rather than guessing.
3. **Created** — nothing open matches, so the work is new: author the change *before* touching
   code. Run the full `spec-driven` flow — proposal → specs → design.<side> → tasks.<side> (see
   [`../SKILL.md`](../SKILL.md) and its phase references), pulling intent from the user with
   `AskUserQuestion` wherever the scope is underspecified. Commit the new change folder and set
   `status: in-progress` before entering the loop. Don't shortcut to the fixers on an empty
   stub — the proposal and specs are what keep every later dispatch thin and every review
   anchored to an intended behaviour.

This is not optional: a loop run with no change has no source of truth to deliver against, and
the drift gate, task tracking, and closing protocol below all assume one exists. The cost is
proportional — a one-line fix gets a small change folder, not a ceremony — but it is never
skipped, because an undocumented fix is exactly the drift this lifecycle exists to prevent.

### Once a change is established

1. Sync the vault **offline-first** before reading anything: when an upstream exists
   (`git rev-parse --abbrev-ref @{u}` succeeds), `git pull --rebase`; when it doesn't (a
   local-only vault — the normal solo setup), skip the pull — it would fail every time. Either
   way record the vault's current `HEAD` as the session's **last-known vault commit**:
   cycle-boundary syncs diff against it. (A change you just created in step 3 above is already at
   `HEAD` — record it the same way.)
2. Read the change folder: `proposal.md` (note `status:`), `specs/`, `design.<side>.md`,
   `tasks.<side>.md`. These are the scope's source of truth — the spec defines intended
   behaviour, the design defines the approach, the tasks define the work units.
3. If the status is `draft`, the change isn't ready to execute — finish authoring it (the same
   `spec-driven` flow) before running the loop. If `in-review` or `archived`, only re-entry work
   (review rounds, ripple) is legitimate. Set `in-progress` when you begin executing.
4. **If your side's artifacts are missing** (`design.<side>.md` / `tasks.<side>.md` — the normal
   state when the other side authored the change and yours hasn't started, or when you just
   created a cross-side change from your side): author them through the `spec-driven`
   **design phase** before entering the loop — that phase runs the **architect-routing gate**
   ([`design.md`](design.md)): it checks whether your side's design already exists and, when it
   doesn't, **dispatches your side's architect persona** (`frontend-architect` /
   `backend-architect`) with the change folder to author `design.<side>.md` and seed
   `tasks.<side>.md` from its build plan. The loop never dispatches the architect itself; it
   delegates to that gate, then commits the vault and proceeds. The seed and the build plan
   share **one numbering** (the same `X.Y` ids), and the build plan carries the **task manifest**
   (`id`, `files_owned`, `exports_promised`, `deps`, `persona`, `spec_refs` — schema in
   [`tasks-and-apply.md`](tasks-and-apply.md)): read it at attach, use each task's
   `files_owned` as the dispatch's explicit file allowlist (the no-same-file-parallel rule),
   and use `deps`/`exports_promised` to sequence dependent tasks or inject the promised
   symbol's contract into a dispatch that must run in parallel with its upstream. Never author the design yourself and never
   skip straight to fixers without it — the architect's plan is what keeps every later
   dispatch thin. (A side small enough that no design is warranted — the conditional rule —
   still needs `tasks.<side>.md`; the design phase authors that directly and records why the
   design was skipped.)
5. Pass the spec context into every dispatch that needs it: fixers get the relevant requirement
   and plan section; reviewers get the change folder location so their **Spec Conformance**
   category activates.

## Sync at every cycle boundary

Before each driver run and before dispatching fixers, sync the vault: when an upstream exists,
`git pull --rebase`; on a local-only vault, instead diff `HEAD` against the last-known vault
commit **and** check `git status` for uncommitted edits — that pair detects mid-flight human
edits without a remote. Then diff the change folder, and update the last-known commit to the new
`HEAD` (also after every commit you make). The human may have edited specs in Obsidian
mid-flight — that is a **command, not an accident**: the spec is the authority, including when
it just changed.

- Summarize any relevant diff to the user.
- Adjust pending dispatches to the amended truth.
- If an amendment invalidates a task already checked, **reopen the checkbox** and say so.

## Track tasks — checkmarks follow gates

You (the orchestrator) own `tasks.<side>.md`: mark `- [ ]` → `- [x]` when the corresponding work
passes the loop's gates — never on a fixer's claim alone, and never batched at the end. Commit
the vault on each update. The tasks file is the live record the archive phase later audits.

Checkboxes marked `(HUMAN: …)` are **not yours to tick** — the human checks them when the named
condition is met. Your definition of done counts every non-`(HUMAN)` box; open `(HUMAN)` boxes
are reported with a dated note and their owner, and left honestly open — never faked closed,
and never allowed to wedge the loop.

## The drift gate

Two detection channels feed one gate:

- **Active** — a fixer's status block carries `specDrift:` (it knowingly needed to deviate).
- **Passive** — the reviewer's Spec Conformance findings (divergence nobody declared).

The invariant is **spec drift never passes silently** — but *silently* means undetected or
unrecorded, not "without a synchronous question". Classify each detected deviation into one of
two tiers before routing it:

- **Product drift** — the deviation has a product/UX/contract dimension: it changes anything a
  user, an API consumer, or the other side could observe. Observable behaviour, interaction or
  visual states, copy/labels, wire format or contract fields, error semantics, a11y-observable
  semantics, performance budgets — and **any amendment to a shared artifact** (`specs/` or the
  contract under `<root>/contracts/`), which is product-tier by definition because it ripples
  cross-side.
- **Technical reconciliation** — no observable dimension at all, **and** the deviation is one
  of: (a) an **internally inconsistent spec** — two sections of the design disagree and one
  reading must be picked (e.g. §9 says `"200px 0px"`, §4.2 says `"200px"`); (b) a **symbol
  home** — where a type/constant/helper lives, with no API change; (c) a **platform-forced
  detail** — the spec's letter is unimplementable as written and the platform documents exactly
  one correct reading (HTML validity, a library's documented behaviour such as Radix, a
  framework constraint).

**When in doubt, it's product drift.** A wrong synchronous question costs the user one click; a
wrong auto-amendment spends their trust.

Then route by tier:

- **Product drift** → raise `AskUserQuestion` synchronously: present what the spec says, what
  the code does/needs, and why.
  - **Approved** → it's an amendment. Update the affected artifacts in the vault **now** — delta
    spec, `design.<side>.md`, the OpenAPI contract under `<root>/contracts/` as applicable —
    marking each amended spot `*(amended YYYY-MM-DD, approved drift: <summary>)*`, commit
    (`docs(spec): approved drift — <summary>`), and push when a remote exists. Never defer the
    write to archive: the other side's next pull must see the corrected truth.
  - **Rejected** → it's a defect. Route the fix to the appropriate fixer; the spec stands.
- **Technical reconciliation** → **amend-and-report**: amend the vault immediately (same sweep
  mechanics below, no question), marking each amended spot
  `*(amended YYYY-MM-DD, auto-approved technical reconciliation: <summary>)*`, commit
  (`docs(spec): technical reconciliation — <summary>`), and append one line — what diverged,
  which reading you picked, why it is technical-tier — to a running **reconciliation ledger**
  in your plan.

### Async ratification of the reconciliation ledger

Present the ledger for ratification at the **next natural checkpoint** — whichever comes first:
the next `AskUserQuestion` you raise for any other reason (append the batch to it), the next
cycle-boundary report, or the closing protocol. Present it compactly (one line per
reconciliation plus its marker text) and ask only "ratify all / un-ratify which?". A vetoed
reconciliation becomes **rejected drift**: revert its vault commit (the vault is git) and route
the code-side fix to the appropriate fixer. Never report "no unresolved drift" — and never set
`status: in-review` — while unratified reconciliations exist.

### The amendment sweep

A partial amendment is worse than none: it leaves artifacts that contradict each other, and
every contradiction resurfaces later as a finding someone has to triage. Live runs show this is
the orchestrator's most common failure, so treat every amendment as a sweep, not an edit:

1. **Read before writing.** Open the actual artifact and amend what's there — never assume a
   version number, a section shape, or surviving prose from memory.
2. **Grep the amended term across the whole change** — delta specs, `design.<side>.md`, both
   `tasks.<side>.md` (including seeded header comments), the contract, and any worked-example
   or "copy this exactly" snippet. Every occurrence either gets the amendment or gets the dated
   marker (`*(amended YYYY-MM-DD, approved drift: <summary>)*`, or the
   `auto-approved technical reconciliation` variant for technical-tier amendments); an
   annotation that leaves the old text standing as-if-current is a trap for the next reader.
3. **Respect artifact structure.** Never splice an amendment line inside a code fence, a mermaid
   block, or a table row it doesn't belong to — re-read the surrounding block after writing and
   confirm it still parses/renders (a corrupted diagram is drift too).
4. **Re-read the amended sentences end-to-end.** Mechanical replaces leave orphaned clauses
   ("…is treated as absent — no filter applied *with 400 INVALID_PRICE*"); if the sentence no
   longer reads as written-by-one-author, rewrite it.

Fixers and drivers are told to flag stale vault spots in their status blocks — treat every such
flag as a sweep you missed: fix it in the vault and commit before the next dispatch.

## Cross-side ripple

When an approved amendment touches a **shared artifact** (`specs/` or the contract) and the
other side's tasks are complete (or the change is `in-review`):

1. Append to the other side's `tasks.<other-side>.md`:
   `## R<n>. Ripple: <one-line amendment summary> (triage pending)` with one open task
   (`- [ ] R<n>.1 Triage the amendment's impact on this side`).
2. Flip the change status back to `in-progress`.
3. Commit. Don't presume the other side's exact fix scope — its own orchestrator refines the
   section when it next runs. The reopened task automatically re-blocks the archive gate.

When *triaging* a ripple on the consuming side, consider the **anti-corruption seam cut first**:
absorb a wire-shape amendment in the one module that already owns the transport (the API
service/mapping layer), keeping internal types and everything downstream unchanged. In practice
this turns a contract-wide change into a two-file diff (the seam + the test fixture that mirrors
the contract) — assert against rendered/behavioral output rather than wire fields and most of
the suite never notices the wire changed.

## Closing protocol (loop Step 3, after the definition of done)

1. Verify every non-`(HUMAN)` task in your side's `tasks.<side>.md` is checked **and the
   reconciliation ledger is empty** — every auto-approved technical reconciliation ratified or
   reverted (see the drift gate). List any open `(HUMAN)` tasks with their owner/blocker in the
   report (they gate the change's `in-review`, not the loop's own done). Commit any final state.
2. Write/refresh the **host repo's** `CHANGELOG.md` entry for the slug: capabilities touched,
   your side's approved drift (one line each), the vault change-folder link, and the **vault
   commit hash** at this moment (the immutable pointer). Thin pointer only — never restate
   requirements.
3. If the other side's tasks file exists and has open tasks → report "change stays
   `in-progress`; archive pending the other side". If everything is complete → set
   `status: in-review` and tell the user: the change archives **after the MR(s) merge** — offer
   `/spec-driven` archive then (see [`archive.md`](archive.md)). Never archive on your own
   initiative; the merge is a human act you must not assume.

## MR-review re-entry

When the user brings review feedback ("handle the review on MR #42"):

1. Fetch the comments (`gh pr view --comments` / `glab mr note list`; otherwise ask the user to
   paste them).
2. Triage every point into exactly one route:
   - **(a) cosmetic / code-quality** — no observable behaviour or contract change → straight to
     the fixers; the spec is untouched.
   - **(b) behaviour or contract change** — this is drift **pre-approved by the human reviewer**:
     amend the vault first (same mechanics as the drift gate's approved path), then dispatch the
     fix. *Assumption to revisit:* this treats the MR reviewer as having product authority — true
     for a solo dev; if reviewer and spec owner ever split, route (b) must become an explicit
     `AskUserQuestion` gate instead.
   - **(c) technical disagreement** — you'd argue the reviewer is wrong → `AskUserQuestion`
     before touching anything.
3. Record the round as `## R<n>. Review round — MR #<id>` in `tasks.<side>.md` (one checkbox per
   point, including route-(a) ones), flip status to `in-progress`, and run the normal loop over
   those tasks — same gates, same drift rules, same closing protocol.
