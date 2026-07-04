# Hot vs cold: the tiering decision

Read this when triaging what belongs in an always-loaded file (CLAUDE.md, an agent `.md` body,
a preloaded SKILL.md) versus a cold reference, or when a hot file has grown too long.

## The cost model

- **Hot** content is injected into context on **every** turn / invocation. Its token cost is paid
  N times across a session. A 500-line CLAUDE.md is a 500-line tax on every single turn.
- **Cold** content costs nothing until something Reads/Greps it. It can be arbitrarily large.

So the optimization target is: **minimize hot, and make cold reachable on demand.** This is
ordinary progressive disclosure, but the *cost asymmetry* is the thing to keep front of mind.

## The triage question, per chunk

For every section/paragraph/rule in a hot file, ask three things:

1. **Frequency** — needed almost every turn, or occasionally?
2. **Criticality** — load-bearing (must never be skipped: an invariant, a safety rule, a contract)
   or optional depth (examples, rationale, edge cases)?
3. **Stability** — a durable rule, or descriptive prose that drifts and duplicates a deeper doc?

Decision:

| frequency | criticality | → where |
| --- | --- | --- |
| every-time | any | **HOT** (keep) |
| occasional | optional depth | **COLD** (move to reference, leave a pointer) |
| occasional | **load-bearing / must-apply** | **HOT** — or keep cold *but* guard with a verify/provenance rule (see `subagent-verification-rules.md`). Never bury a must-apply rule cold and unguarded. |
| any | descriptive prose duplicating a deeper doc | **COLD** — trim to a one-line pointer |

## The trim is the real win

In practice, the biggest, most reliable token saving is **moving mid-depth descriptive prose out
of the hot file into a cold reference, leaving a short pointer.** This is independent of any index
machinery — you do not need anchors or a grep index for the trim to pay off. The pointer can be as
plain as: `> Topic X moved to <doc>; read it when you need the detail.`

Worked example from practice: a CLAUDE.md `## Architecture` section carried four dense
subsections (multi-tenancy, API pipeline, design system, client data) that duplicated a blueprint
doc + ADRs. Trimming them to pointers cut ~30 lines of per-turn context with zero loss — the
detail still lived in the cold blueprint, reachable when needed. The trim was the win; an
accompanying grep index turned out to be ceremony (see `file-indexes.md`).

## What must stay hot

- The master invariants (e.g. "authorization lives in the DB / RLS is the boundary").
- Commands the agent runs constantly.
- Must-apply rules whose omission causes silent harm.
- A *thin* pointer/index to the cold material (a table of contents earns its place when the file
  is large and the agent needs to know what *exists*; it does not earn its place as a retrieval
  accelerator — see `file-indexes.md`).

## Hot content can't be "indexed" for retrieval

A grep index inside a hot file is meaningless: the whole file is already in context, so there is
nothing to fetch. If you find yourself wanting to "make a hot file greppable," the real move is to
**make it smaller** (push detail cold), not to annotate it.

## Sanity check after a trim

- Did total hot lines drop meaningfully? (the point)
- Is every trimmed topic still reachable cold via a pointer the agent will actually follow?
- Did any *must-apply* rule get pushed cold without a guard? If so, either pull it back hot or add
  a verify/provenance rule.
