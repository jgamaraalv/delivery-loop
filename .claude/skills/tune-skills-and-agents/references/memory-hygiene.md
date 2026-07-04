# Memory hygiene: don't let test runs contaminate later work

Read this after running subagent tests (the A/B harness, or any dispatch you don't want
remembered). Subagents persist memory at the end of a run; if you leave test artifacts behind,
they get re-injected into future runs as `relevant_knowledge` / `prior_experience` and quietly
bias results — especially repeat A/B tests, where leftover memory of the "right answer" defeats
the whole point.

## Where memory lives

For a subagent type `delivery-chain:<name>`:

- `.claude/agent-memory/delivery-chain:<name>/episodic/*.txt` — raw run episodes, named
  `<timestamp>_<taskId>_<name>_NNN.txt`.
- `.claude/agent-memory/delivery-chain:<name>/long/*.fact.json` — curated `(subject, predicate)`
  facts distilled from episodes.
- `.claude/agent-memory/delivery-chain:<name>/contextual/indice.json` — a semantic index keyed by
  file path, with embeddings **and** the note text. **This is the sneaky one** — deleting the
  episodic/lesson files but leaving their entries here means the text still re-injects.
- `.claude/reflection_store/lessons/*.json` — distilled lessons, named with the same
  `<timestamp>_<taskId>_<agent>_NNN.json` convention.

## The taskId is your handle

Each run's `status` block carries a `taskId` (e.g. `matchall-polyfill-size/frontend-engineer`).
That slug appears in the episodic filename, the lesson filename, and the index entry keys. Delete
**by exact taskId** so you only remove *your* test runs and never touch legitimate prior memory.

## Procedure

1. **Identify your test taskIds** — from the `status` blocks the runs returned, or by listing
   today's episodic files and matching the topics you tested.

2. **Inspect before deleting** (deletion is irreversible). List the matches; confirm they're
   yours, not pre-existing legit memory that merely shares a keyword. A broad keyword grep will
   catch legitimate files (e.g. a real prior task about the same topic) — that's why you match on
   the precise taskId, not the topic word.

3. **Delete episodic + lessons** for each test taskId:
   ```bash
   M=".claude/agent-memory/delivery-chain:<name>"; R=".claude/reflection_store/lessons"
   IDS="taskid-one|taskid-two|taskid-three"
   find "$M/episodic" -type f | grep -E "$IDS" | xargs rm -f
   find "$R" -type f | grep -E "$IDS" | grep "<name>" | xargs rm -f
   ```

4. **Scrub the index** (the step people forget). Remove entries whose key contains a test taskId:
   ```python
   import json, re
   p = ".claude/agent-memory/delivery-chain:<name>/contextual/indice.json"
   ids = re.compile(r'taskid-one|taskid-two|taskid-three')
   d = json.load(open(p)); e = d.get("entries", {}); before = len(e)
   for k in [k for k in e if ids.search(k)]: del e[k]
   json.dump(d, open(p, "w")); print(f"index: {before} -> {len(e)}")
   ```

5. **Check `long/*.fact.json`** — usually clean (curation lags), but grep for your test taskIds /
   distinctive test values to be sure; delete any tainted fact.

6. **Verify**: grep both dirs for your exact taskIds → should be empty; confirm the index is still
   valid JSON; confirm legitimate pre-existing memory (different taskId) survived untouched.

## Tips

- **Back up the index** before the surgery (`cp indice.json /tmp/indice.bak.json`) in case the
  edit corrupts it; discard the backup after you've verified.
- Only the **agent types you actually dispatched** are contaminated — don't touch others.
- If you're about to re-run the same A/B in a fresh session, do this cleanup **first** — leftover
  memory from the prior run is the classic source of "it passed but I'm not sure why."
