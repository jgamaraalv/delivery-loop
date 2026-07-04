# Spec-driven lifecycle and vault

The **spec-driven** skill owns an OpenSpec change's whole lifecycle: **`draft → in-progress → in-review → archived`** (`status:` frontmatter in `proposal.md`).

## Vault configuration

The OpenSpec root resolves via **`SPEC_VAULT_PATH`** (host `.claude/settings.json` `env` or the shell), falling back to `./openspec`. Pointing it at a shared **vault** (a Markdown folder that is itself a git repo, readable in Obsidian) gives backend and frontend host repos one source of truth.

Change folders carry:
- Per-side artifacts: `design.<side>.md` / `tasks.<side>.md` (always suffixed)
- Single `proposal.md` + `specs/` directory
- API contract as OpenAPI YAML under `<root>/contracts/` (Postman is a projection, never master)

## Delivery loop integration: apply phase

The delivery loops are the **apply phase** — they:
- Mark task checkboxes on gate results
- Sync the vault (pull when an upstream exists, else diff against the last-known commit) at every cycle boundary
- Run the **two-tier drift gate**

### Two-tier drift gate

**Fixers** declare `specDrift:` in their status blocks (**active** — they propose the drift):
- Product/UX/contract drift is approved synchronously
- Purely technical reconciliations are amended immediately with an auto-approved marker and ratified asynchronously at the next checkpoint

**Reviewers** audit **Spec Conformance** (**passive** — they verify). Approved drift is amended into the vault *at approval time* — as a full **amendment sweep** across every artifact that names the amended term. (Partial amendments are the documented top failure mode.) Amendments to shared artifacts ripple to the other side's tasks file.

### Shared integration procedure

The shared loop-side procedure lives in `spec-driven/references/loop-integration.md` (both loops link it; don't duplicate it into the loops).

## Archive process

**Archive** (`spec-driven/references/archive.md`) merges delta specs into shipped specs and is gated on the *merged* MR — shipped specs describe merged code only.

## See also

- `spec-driven` skill for the full workflow
- CLAUDE.md for how the delivery loops integrate spec-driven into the test→diagnose→fix→review cycle
