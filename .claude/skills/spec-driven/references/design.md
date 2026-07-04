# design.<side>.md — explain HOW

**Template:** `../templates/design.md` — when a design is warranted, copy it into
`design.<side>.md` (`backend` or `frontend`; always suffixed, even for single-side features —
one parse rule for every consumer). A cross-repo feature gets one design per side, with the
shared API contract living as OpenAPI YAML under `<root>/contracts/` rather than duplicated in
both designs. The template carries Context / Goals · Non-Goals / Decisions / Risks · Trade-offs;
add **Migration Plan** and **Open Questions** sections when the change needs them (see below).

## Routing — who authors each side's design

The design phase doesn't hand-author the design itself. It **detects which side(s) the change
touches, checks what already exists, and dispatches that side's architect persona** to produce
it. Run this gate before writing any `design.<side>.md`:

1. **Which side(s) does the change involve?** Read the proposal's *What Changes* / Capabilities
   and the delta specs:
   - touches only UI, or only consumes an already-shipped API with no server change → **frontend only**
   - purely API / service / data / schema with no UI surface → **backend only**
   - needs both a new/changed endpoint *and* the UI that drives it → **both sides**
2. **Does that side's design already exist?** For each involved side, look for a current
   `design.<side>.md` in the change folder.
   - **Exists** → **skip that side's architect** — don't re-author a design that's already
     there. (A design that's present but now wrong is a drift-gate amendment, not a re-run.)
   - **Missing** → dispatch that side's architect (next step).
3. **Dispatch the architect(s)** for every involved side whose design is missing — with the
   `Agent` tool (`subagent_type: <name>`), passing the change folder as scope:
   - frontend only → `frontend-architect`
   - backend only → `backend-architect`
   - both → **both** (dispatch in parallel); they coordinate through the shared OpenAPI
     contract under `<root>/contracts/` — backend owns it, frontend integrates against it —
     instead of duplicating the wire shape into each design.

   The architect's execution plan **is** `design.<side>.md`, and it **seeds**
   `tasks.<side>.md` from its build plan (one shared numbering + the task manifest — see
   [`tasks-and-apply.md`](tasks-and-apply.md)). Don't author a second competing design.
4. **The per-side conditional still applies** (below): a side small enough that no design is
   warranted skips its architect — author `tasks.<side>.md` directly and record the skip. The
   skip decision is per side, so a cross-side change can warrant an architect on one side and a
   direct task list on the other.

Design is **conditional** — create `design.md` only if any of these apply:

- Cross-cutting change (multiple services/modules) or a new architectural pattern.
- New external dependency or significant data-model changes.
- Security, performance, or migration complexity.
- Ambiguity that benefits from technical decisions being settled before coding.

If none apply, skip it — and **record the skip where the change folder can show it, not only in
chat**: add a one-line note to `proposal.md`'s Impact section (e.g. *"Design: skipped — trivial
single-side change; no cross-cutting, data-model, or migration concerns."*). In the authoring-only
path there is no status block or reviewer to capture the decision, so an unrecorded skip is
indistinguishable from a forgotten one to the next reader. Then move to tasks. (Note that when the routing gate above dispatches
an architect persona, the architect's execution plan *is* this artifact — don't author a second
competing design.) When you do write it:

Sections:

- **Context** — background, current state, constraints, stakeholders.
- **Goals / Non-Goals** — what this design achieves and what it explicitly excludes.
- **Decisions** — key technical choices with rationale (why X over Y?), including the
  alternatives considered for each decision.
- **Risks / Trade-offs** — known limitations and what could go wrong. Format: `[Risk] → Mitigation`.
- **Migration Plan** — deploy steps and rollback strategy (if applicable).
- **Open Questions** — outstanding decisions or unknowns to resolve.

Two conventions every design's consumers (fixers, reviewers, loop orchestrators) rely on:

- **Snippets are marked.** Every code snippet is labeled **`normative`** (copy exactly; an
  implementer deviating from it is spec drift to declare) or **`illustrative`** (shape only;
  implementers re-derive the details). Implementers copy normative snippets verbatim —
  including their latent bugs — so the author reviews each normative snippet to MR standard
  before shipping the design, and reviewers audit the snippet itself, not just the code's
  conformance to it. An unmarked snippet is read as illustrative.
- **Shared symbols have a pinned home.** Any type/constant the design references in two or
  more sections names the one file that owns it at first use, and repeated literal values
  (keys, margins, timeouts) are defined in one section and cited from the others — so the
  document cannot contradict itself and parallel implementers don't invent locations.

Focus on architecture and approach, not line-by-line implementation. Reference the proposal for
motivation and the specs for requirements. A good design doc explains the *why* behind the
technical decisions.
