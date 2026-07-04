# specs/**/*.md — define WHAT

**Template:** `../templates/spec.md` — copy it into each `specs/<capability>/spec.md`. It seeds the
`## ADDED Requirements` delta header plus one `### Requirement:` / `#### Scenario:` skeleton;
add the other delta operations (MODIFIED / REMOVED / RENAMED) as needed.

Create one spec file per capability listed in the proposal's Capabilities section.

- **New capabilities** — use the exact kebab-case name from the proposal:
  `specs/<capability>/spec.md`.
- **Modified capabilities** — use the existing spec folder name from
  `<root>/specs/<capability>/` for the delta spec at `specs/<capability>/spec.md`.

Specs are organized as **delta operations** under `##` headers — they describe the change to the
spec, not a full rewrite:

- **ADDED Requirements** — new requirements.
- **MODIFIED Requirements** — changed behavior. Include the **full** updated requirement block,
  not a partial diff.
- **REMOVED Requirements** — deprecated features. Include **Reason** and **Migration**.
- **RENAMED Requirements** — name changes only, where the requirement header text *actually
  changes*. Use `FROM:` / `TO:` format. If `FROM:` and `TO:` would be identical, the name isn't
  changing — drop the RENAMED block and use MODIFIED (or nothing) instead; a no-op rename is noise
  the archive merge has to reconcile.

Format requirements:

- Each requirement: `### Requirement: <name>` followed by its description.
- Use **SHALL** / **MUST** for normative requirements. Using *should* or *may* in a requirement
  body is a **format violation** — these words are non-normative and make the requirement
  untestable. Replace every *should* / *may* with **SHALL** / **MUST** (or rewrite as a
  non-normative note outside the requirement block if the intent is truly advisory).
- A requirement's **SHALL** states **observable behaviour** — what an outside caller can
  see and a test can assert (e.g. "ids SHALL be strictly increasing within a
  transaction") — not an **unvalidated low-level mechanism** (e.g. "SHALL fill the 12-bit
  `rand_a` field with the sub-millisecond fraction"). Over-specifying a mechanism in a
  normative requirement risks prescribing something **impossible on the target platform**,
  which then can't be honoured without a drift cycle. If a mechanism *must* be named, mark
  it non-normative (an illustrative note, "one valid implementation is …") **unless it has
  been validated on the target platform** — the same `normative`/`illustrative` discipline
  the architect applies to design snippets, applied here at the spec layer.
- Each scenario: `#### Scenario: <name>` in WHEN/THEN form.
- Scenarios must use **exactly four hashtags** (`####`). Three hashtags or bullets fail silently
  — the scenario is simply not parsed, so the requirement looks like it has no coverage.
- Every requirement must have at least one scenario.

**When reviewing a spec for correctness**, check every format rule independently and report
**all** violations found before declaring the spec ready. A spec is not ready for re-review
until every named violation is corrected — fixing one defect while leaving another open is
not an acceptable intermediate state. Format violations to check:
  1. Scenario headings using `###` instead of `####`.
  2. Normative text using *should* / *may* instead of **SHALL** / **MUST**.
  3. Requirements with no scenario (zero `####` children).
  4. A `SHALL` that prescribes an unvalidated low-level mechanism instead of observable
     behaviour (mechanism-over-behaviour) — rewrite to the observable behaviour, or mark
     the mechanism non-normative unless it's validated on the target platform.

## MODIFIED requirements workflow

The trap with MODIFIED is that partial content silently loses detail at archive time. To avoid it:

1. Locate the existing requirement in `<root>/specs/<capability>/spec.md`.
2. Copy the **entire** requirement block — from `### Requirement:` through all its scenarios.
3. Paste it under `## MODIFIED Requirements` and edit to reflect the new behavior.
4. Ensure the header text matches the original exactly (whitespace-insensitive).
5. Confirm the proposal lists this capability under **Modified Capabilities** (not New, and not
   only mentioned in prose under Impact). A MODIFIED delta whose capability is mis-listed as new —
   or absent from the Capabilities contract entirely — is the most common cross-artifact drift,
   and you're authoring the spec from the file that's easiest to forget the proposal in.

If you're adding a new concern *without* changing existing behavior, use **ADDED** instead of
MODIFIED — that keeps the existing requirement intact.

## Example

```markdown
## ADDED Requirements

### Requirement: User can export data
The system SHALL allow users to export their data in CSV format.

#### Scenario: Successful export
- **WHEN** user clicks "Export" button
- **THEN** system downloads a CSV file with all user data

## REMOVED Requirements

### Requirement: Legacy export
**Reason**: Replaced by new export system
**Migration**: Use new export endpoint at /api/v2/export
```
