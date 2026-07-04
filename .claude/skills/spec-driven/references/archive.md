# archive — RECONCILE & SHIP the change

Archive is the phase that closes the lifecycle: it folds the change's delta specs into the
shipped specs, projects the contract, and files the change away. Until archive runs, the shipped
specs under `<root>/specs/` still describe the world *before* this change — that is deliberate.
The invariant archive protects is:

> **Shipped specs describe merged code only.**

A spec that gets ahead of the code is a lie with authority — every downstream consumer (the
other repo's session, the next feature's architect, the human in Obsidian) would build on
behavior that may never ship. So archive is gated on the **merge**, not on task completion.

## Preconditions — all four, no exceptions

Check in order; stop at the **first** failure, report exactly that one precondition plainly, and
change nothing. Don't enumerate the preconditions you never reached, and don't let a later check
you happened to glance at (e.g. "the tree is clean") soften the report — the first failure in
order is *the* reason, so the refusal is deterministic and a reader knows precisely what to fix next:

1. **Status is `in-review`** — `proposal.md` frontmatter. If the change is still `in-progress`,
   tasks are open somewhere; if already `archived`, there is nothing to do.
2. **The MR(s) are merged.** A cross-repo change has one MR per side — *all* must be merged.
   Three cases, three outcomes:
   - **Remote with an associated MR** — verify (`gh pr view <id> --json state` / `glab mr view`).
     A state that is anything other than merged (open, closed-unmerged, draft) is a **hard
     failure**: refuse, naming the unmerged MR. Don't ask the user to override a verifiable
     not-merged — the tool already answered.
   - **No remote / no MR to inspect** — you cannot verify; ask the user to confirm the merge
     explicitly and proceed only on a clear yes.
   - **You cannot ask** (non-interactive run) and have no merge evidence — treat it as a failed
     precondition: refuse, change nothing, and surface the exact question you would have asked.
     Never assume the merge to keep moving.
3. **No open review round** — no `## R<n>` section in any `tasks.<side>.md` has an unchecked
   task. An open round means review feedback (or cross-side ripple) is still being worked.
4. **The vault working tree is clean** — `git status` in the vault root. A dirty tree means some
   session died mid-write; archiving on top of it could fold half-written amendments into the
   shipped specs. Ask the user to reconcile (commit or discard) first.

When a remote exists, also `git pull --rebase` before proceeding — archive must operate on the
latest truth.

## The merge — delta specs → shipped specs

For each `specs/<capability>/spec.md` in the change folder, apply its delta operations to
`<root>/specs/<capability>/spec.md` (creating the shipped file for a new capability):

- **ADDED Requirements** — append each requirement block (header through scenarios) to the
  shipped spec.
- **MODIFIED Requirements** — locate the shipped requirement by its `### Requirement:` header
  (whitespace-insensitive match) and replace the **entire block**, header through last scenario,
  with the delta's full block. The delta carries the full updated block precisely so this
  replacement loses nothing; if the delta looks partial (e.g. a requirement with no scenarios),
  stop and fix the delta first rather than merging detail away.
- **REMOVED Requirements** — delete the shipped requirement block. Keep the Reason/Migration in
  the archived change, not in the shipped spec.
- **RENAMED Requirements** — update the header `FROM:` → `TO:`, leaving the body intact (combine
  with MODIFIED when both apply).

After merging, re-read each touched shipped spec end-to-end: every requirement still has at
least one `#### Scenario:`, no duplicate requirement headers, no dangling references to removed
requirements.

## Contract sync — project, never master

If the change touched an OpenAPI file under `<root>/contracts/`, sync it to Postman now (the
postman skill / MCP: update the spec, `syncCollectionWithSpec` for the linked collection) so
mocks, contract tests, and published docs reflect the merged truth. The YAML in the vault is
master; Postman is a projection — never edit there and import back.

If Postman isn't configured in this session, say so and continue — the sync can be re-run later;
it must not block the spec merge.

## Project-doc reconciliation — keep the repo's docs honest about what shipped

Folding the delta specs back updates the *spec* truth; it does not touch the **project docs** the
change just made stale. A merged change can move architecture, add or drop a technology, rename a
script or command, change an operational step, or resolve/open tech debt — and the docs that
describe those things don't update themselves. Run this sweep as part of archive, **after** the
spec merge and contract sync and **before** filing, so the doc edits land in the same archive
commit.

1. **Derive what actually shipped** from the change folder + the merged diff: the proposal's
   *What Changes* / Impact, the design's **Decisions** / **Migration Plan** / new dependencies,
   the approved-drift amendments, the tasks completed, and any new/renamed/removed scripts,
   commands, env vars, or config. That set of facts is what the docs must now agree with.
2. **Find the docs that describe those facts** — discover, don't assume a fixed list
   (`git ls-files` / glob the host repo, and the vault where relevant). Common targets and what
   makes each stale:
   - **`CLAUDE.md` / `README` / contributor guides** — a changed stack, command, script,
     directory layout, or convention (the "Commands" and "Repository layout" sections rot first).
   - **ADRs** (`docs/adr/`, `decisions/`) — a Decision in the design that is an architectural
     choice. **Never rewrite a past ADR**: add a new one, or mark the superseded one
     `Superseded by ADR-NNNN`.
   - **Architecture blueprints / C4 diagrams** (`Project_Architecture_Blueprint.md`,
     `docs/architecture/`, embedded mermaid) — a new/removed service, module boundary, data flow,
     or pattern.
   - **Runbooks / operational docs** (`runbooks/`, `docs/ops/`, deploy guides) — a new endpoint,
     job, migration, feature flag, env var, or rollback step the operator must know.
   - **Tech-debt ledgers** — close the debt this change resolved, and file any new debt the
     delivery loop deferred (the loop hands its tech-debt ledger back in its report — fold it into
     the repo's ledger here, don't leave it only in chat).
   - **Config / data files** — `package.json` scripts, `.env.example`, `*.json` manifests, and any
     committed example a new script/env var/field must now mirror.
   - **CHANGELOG** — written as a pointer in bookkeeping below; confirm it names the user-facing
     capability, not just the slug.
3. **Reconcile by confidence, never silently:**
   - **Mechanically stale** (a renamed script still named in `CLAUDE.md`, a resolved tech-debt
     entry, a missing `.env.example` key) → **fix it now** and let it ride the archive commit.
   - **Substantive or judgment** (an ADR supersession, a blueprint rewrite, a runbook rework) →
     **propose it** with `AskUserQuestion` when interactive; otherwise list it in the archive
     summary as a named follow-up (file + reason). Don't bake an architectural narrative the human
     hasn't blessed.
   - **Cross-repo** — a doc you can't write from this session (the other side's `CLAUDE.md` /
     runbook) → hand it to that repo's next session in the archive summary, exactly as the
     CHANGELOG hash is handed off.
4. **This sweep never blocks the spec merge.** Stale docs are a reconciliation, not a
   precondition — archive's hard gate stays *merged code only*. If the doc set is large or
   uncertain, complete the spec merge, apply the mechanical fixes, and itemize the rest as a
   follow-up rather than stalling the archive.

## Bookkeeping and filing

1. Set `status: archived` in `proposal.md` frontmatter.
2. Move the change folder to `<root>/changes/archive/<slug>/` (preserving everything: the
   per-side designs and tasks are the honest historical record of how it was actually built).
3. Refresh the host repo's CHANGELOG entry for the slug with the final vault commit hash, so the
   repo's pointer is permanent. You can only write the CHANGELOG of the repo the session runs in
   — if the other side's entry needs the final hash, note it in the archive summary for that
   repo's next session.
4. Commit the vault (`chore(spec): archive <slug>`) and push when a remote exists.

## Failure modes to refuse

- Asked to archive "just the backend half": refuse — archive is per change, not per side. The
  gate exists precisely so partial truth never ships.
- Asked to skip the dirty-tree check or merge "what's safe": refuse and explain which
  precondition fails. A skipped gate here silently corrupts the source of truth, which is the
  one unrecoverable failure in this workflow.
- Delta references a shipped requirement that doesn't exist (MODIFIED/REMOVED miss): stop and
  surface it — the delta and shipped spec have drifted, and guessing the intended target would
  bake the drift in.
