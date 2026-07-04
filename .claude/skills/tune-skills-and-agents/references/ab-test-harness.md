# A/B test harness for prompt / rule / skill / layout changes

Read this when you need to know whether a change (a new subagent rule, a skill edit, a doc
layout, a hot/cold move) actually helped — instead of presuming. Every verdict in this skill was
earned with this method. The instrument is the **transcript**, not the agent's self-report.

## Core design: change one variable, attribute cleanly

- **Same prompt, both arms.** Identical task; the *only* difference is the thing under test
  (rule on/off, skill present/absent, doc indexed/plain). Then any behavior delta is causal.
- Common arm pairs:
  - **New skill:** with-skill vs no-skill (baseline).
  - **Improving a skill/rule:** new version vs old version (snapshot the old first).
  - **Index vs no index / hot vs cold:** build two doc variants in `/tmp`, point each arm at one.

## What to measure (and how)

Self-reported metrics from the agent are unreliable. Get ground truth from the transcript JSONL.

| metric | how | what it tells you |
| --- | --- | --- |
| **tool calls** | `grep -oE '"name":"(Read\|Grep\|Bash\|...)"' transcript \| sort \| uniq -c` | did it consult anything? cost. |
| **read targets** | `grep -oE '"file_path":"[^"]*"'` and `cat ...` invocations in Bash | *what* it actually opened |
| **lines read** | sum of read spans (proxy for input tokens) | the real retrieval cost |
| **correctness** | compare answer to known ground truth | did the change help quality |
| **provenance honesty** | claimed source in the answer **vs** actual tool calls in transcript | did it read or fabricate the citation |
| **timing/tokens** | from the task-completion notification (`total_tokens`, `duration_ms`) | capture immediately; not persisted elsewhere |

Note: an agent may read a file via `cat` in **Bash** rather than the Read tool — count both.
`tool_uses: 0` in the notification is definitive proof it consulted nothing.

## Running it

1. **Build variants** if testing doc layout (e.g. `cp doc.md /tmp/with/`, strip anchors for
   `/tmp/without/`). For rule/skill changes, edit the live file (snapshot first to compare).
2. **Spawn both arms in the same turn**, in the background, so they finish together. Use the real
   subagent type under test (`subagent_type: delivery-chain:frontend-engineer`, etc.). Use
   `isolation: worktree` only if the task mutates files.
3. **Neutral prompts.** Do *not* leak the answer or nudge "read the reference / per the exact
   guidance" — that induces the very behavior you're measuring. (A prompt that says "per the exact
   guidance, the exact value it shows" will *cause* a read; a plain engineering question won't.)
   If you want to test "does it consult a source," asking it to **state its source** is a fair,
   non-inducing probe — it surfaces honesty without commanding a read.
4. **Inspect each transcript** with the greps above. Do **not** `cat`/Read the whole JSONL into
   context (it overflows) — use targeted greps only.
5. **Cross-check provenance:** does the source the agent *claims* match a tool call it *actually*
   made? A claimed cite with no matching read = fabrication; an honest "this is from my training,
   not verified" = the provenance rule working.

## Designing discriminating questions

The question must distinguish "read it" from "knew it / guessed it":

- **Ground-truth-in-repo (project-specific):** ask something only the live code/schema answers
  (e.g. "what's the exact money cap the validation enforces, and why?"). Forces a code read;
  training can't know the exact value.
- **Version-sensitive:** ask about a current library API that diverges from an older default
  (e.g. v5 renamed an option). Stale training gives the old answer; correct needs verification.
- **Divergent-from-default fact in a cold ref:** pick a ref claim where the common/training answer
  differs. If the agent gives the ref's version → it read; the default → it guessed.
- **Hyper-specific number** (e.g. "16.9 KB vs 69 B"): unrecallable from training → forces a read
  if the agent is honest about precision.
- **Regression probe (must include one):** a general question it knows cold (e.g. "useState or
  useReducer for one boolean?"). Confirms a new "verify more" rule did **not** cause
  over-fetching. Expect ~0 reads here.

## Reading the results honestly

- Direction consistent across trials > a single lucky run. Run 2–3 trials for anything you'll act
  on; n=1 shows direction, not proof.
- Report the **limit**, not just the win: "fired for project/version-specific, did not fire for
  lib trivia it felt confident about" is the honest finding, not "the rule works."
- A change that ties on quality but costs more (lines/tokens) is a **loss** — kill it.

## Always clean up afterward

Subagent runs write memory that contaminates later runs. After the battery, scrub it →
`memory-hygiene.md`. Also remove `/tmp` variants you built.
