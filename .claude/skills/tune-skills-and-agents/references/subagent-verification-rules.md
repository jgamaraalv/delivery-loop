# Fixing the silent-skip: verification & provenance rules for subagents

Read this when a subagent answers from stale training, won't read its references, or could
confidently state a wrong fact that only a cold reference (or live code) gets right. This is the
**silent-skip failure** and it is the most dangerous context-layout bug, because it's invisible:
the agent never looks, so it never knows it was wrong, and neither do you.

## Why it happens

A subagent decides "do I need to look this up?" from its own confidence — which is miscalibrated.
It *feels* it knows fast-moving library facts and project conventions even when its training is
stale or it has never seen the project. So a critical fact buried in a cold reference gets skipped
and the agent answers from a confident, wrong prior.

Measured behavior: on neutral prompts, subagents read cold references **reluctantly**. They reach
for them when the fact is clearly **project-specific** or **version-sensitive** (a ground truth
they know they lack) or when they **sense they can't recall a precise value** — but *not* for
library trivia they feel they already know.

## The three-layer fix (apply to an agent's `rules:`)

Layered because each catches a different slice; together they shrink the failure to near zero.
Generalize the wording to the agent's domain (library/framework/tool/schema/code).

### Layer 1 — objective verify-trigger (replaces vague "read refs when needed")

Vague triggers ("read a reference only when the task needs it") under-fire, because "needs it" is
the very judgment that's miscalibrated. Replace with an **objective** trigger:

> Each preloaded skill is a thin SKILL.md that indexes deeper material under its references/. The
> SKILL.md index is in your context; the references are NOT. Read the matching reference when the
> task touches its topic AND your answer would rest on a detail you can't safely recall — anything
> version-sensitive (library/framework/tool/API shape or behavior), project-specific (conventions,
> contracts, schema, file layout), or where common practice and current best practice may diverge.
> For general judgment you already hold, don't over-fetch.

The "don't over-fetch" tail is load-bearing: it preserves the agent's correct instinct *not* to
read references for general patterns it genuinely knows (verified: a "useState vs useReducer"
probe stayed at 0 reads after this rule — no regression).

### Layer 2 — calibration ("confidence is not evidence")

Attacks the root cause (false confidence) directly:

> Confidence is not evidence. Your training is a stale prior for fast-moving libraries and tools,
> and knows nothing project-specific. When a specific claim is version- or convention-sensitive,
> verify it against the skill reference, context7, or live code/schema before stating it as fact
> or acting on it — a cheap grep of the relevant reference (one call) beats a confident wrong
> answer.

The "cheap grep (one call)" framing matters: it lowers the friction that makes the agent skip
verification ("a full read is expensive" → "a grep is one call").

### Layer 3 — provenance forcing (the cheapest, most robust)

This is the highest-leverage rule. It does **not** force a read, but it forces the agent to
**expose** when it's guessing — turning a silent confident-wrong into a visibly-flagged estimate:

> Source your specifics. When you state a concrete number, an API/signature, a version-specific
> behavior, or a project convention, say where it came from — the skill reference, context7, or
> live code/schema. If the honest source is "my training/estimate," say so explicitly AND treat
> that as the signal to verify before relying on it. Never present an estimate as a measured fact.

### Layer 4 (optional) — hot ⚠ flag for must-be-exact facts

Layers 1–3 still won't force a read for a fact the agent *feels* confident about but is actually
imprecise about. For the rare fact that is critical, ref-only, and confidence-prone, put the
**trigger** in hot context: flag the reference in the SKILL.md index as authoritative —
`references/x.md ⚠ verify here — don't answer from memory` — and add a rule "when the index marks
a reference ⚠, read it before acting in its area." Only the hot flag guarantees the read. Apply
sparingly, to genuinely critical facts.

## What the layers actually buy (measured)

- **Layer 3 (provenance) is robust** — fired on every test. Even when the agent didn't read, it
  flagged "this is a training estimate, not verified" and named the doc it could open. The silent
  skip stopped being silent.
- **Layer 1 (verify-trigger) is partial** — reliably fired for project-specific and
  version-sensitive facts (agent read live code/schema and got them exactly right), but *not* for
  library trivia it felt it knew. That residue is caught by Layer 3's flagging.
- **No over-fetch regression** — general-knowledge probes stayed at 0 reads. The rules are scoped
  to the dangerous class (version/convention/divergent), not "read everything."

## How to roll out across many agents

If agents share a templated `rules:` block, replace the old "read a reference…" line in each by
matching the **start** of the line (the wording tail often varies across agents) and substituting
the three rules at the same indentation. Then verify: every agent has all three rules, the old
line is gone, and nothing is duplicated. Validate on at least one agent per domain (e.g. a
frontend and a backend agent) with the A/B harness before declaring success.

## Always validate, then clean up

Prove the rule changed behavior with a same-prompt A/B (rule-off vs rule-on) per
`ab-test-harness.md`, then scrub the test memory per `memory-hygiene.md`.
