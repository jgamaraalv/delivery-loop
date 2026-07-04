# proposal.md — establish WHY

**Template:** `../templates/proposal.md` — copy it into `proposal.md` and fill each section.

Create the proposal that establishes why this change is needed. Keep it concise (1–2 pages) and
focus on the *why*, not the *how* — implementation details belong in `design.md`.

Sections:

- **Why** — 1–2 sentences on the problem or opportunity. What problem does this solve? Why now?
- **What Changes** — a bullet list of changes. Be specific about new capabilities, modifications,
  or removals. Mark breaking changes with **BREAKING**.
- **Capabilities** — identify which specs will be created or modified:
  - **New Capabilities** — capabilities being introduced. Each becomes a new
    `specs/<name>/spec.md`. Use kebab-case names (e.g. `user-auth`, `data-export`).
  - **Modified Capabilities** — existing capabilities whose *requirements* are changing. Include
    only if spec-level behavior changes (not just implementation details). Each needs a delta
    spec file. Check `<root>/specs/` for existing spec names. Leave empty if no requirement
    changes.
- **Impact** — affected code, APIs, dependencies, or systems. When the single-side vs cross-side
  classification *hinges on an assumption* (e.g. "all dashboard data is already client-side, so no
  export endpoint is needed"), state it on **its own line beginning with `Assumption:`** — not
  folded into another bullet and not only in an HTML comment. That assumption decides whether
  `design.<side>.md` / `tasks.<side>.md` exist for the other side, so it must be visible (and easy
  to grep) for a reader who only opens the proposal.

The **Capabilities** section is the load-bearing part: it is the contract between the proposal
and the specs phase, and every capability listed here will need a corresponding spec file.
Research existing specs (`<root>/specs/`) before filling it in, so you reuse real folder names
for modified capabilities and don't invent overlapping new ones.
