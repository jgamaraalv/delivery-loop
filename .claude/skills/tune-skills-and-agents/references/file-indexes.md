# File indexes, anchors, and grep tokens: when they're worth it

Read this when someone proposes adding a grep index, HTML-comment anchors (`<!-- tag -->`), a
token vocabulary, or a table of contents to a doc "so the agent can find things." The short
answer is usually **don't** — and this file explains why, with the measured evidence, plus the
narrow cases where it does pay.

## What a grep index is

A two-layer navigation aid: a compact index (1 line per topic → pointer) lives in a hot file
(e.g. CLAUDE.md), and matching unique anchors (`<!-- arch:rbac -->`) are sprinkled on the section
headers of a cold doc. The idea: the agent greps a stable token, lands on the index line and the
deep section in one hop, and never loads the whole cold doc.

It's a plausible, appealing idea. It mostly doesn't beat the baseline.

## The measured verdict

Two A/B tests (retrieval over a ~600-line blueprint; retrieval over a skill's own reference
files) compared **with-index** vs **plain doc**:

- **Tool calls:** tie.
- **Lines read (input-token proxy):** plain doc *won* — the indexed arm read **more** (the index
  file itself + bigger anchored files), ~10× more in one case.
- **Correctness:** tie.

Why the index lost:

1. **Markdown headers are already grep anchors.** The agent greps `## 7.` or a content keyword
   (`scope`, `cursor`) directly and reads a sliver. The custom token adds nothing a header didn't
   already provide.
2. **Small docs don't need an index.** A single keyword grep on a few-hundred-line doc lands the
   answer immediately. The index's indirection is pure overhead at that size.
3. **A separate index *file* costs a read.** If the index isn't already in hot context, the agent
   pays a tool call to read it, then greps, then reads the section — a three-hop where the
   baseline did one.

## The index cost test (apply before adding one)

Add an index/anchors only if **all** of these hold; otherwise skip it:

- [ ] The cold doc is **large** (rule of thumb: >~1000 lines, or many sibling files) — large
      enough that "grep a keyword and read a sliver" is unreliable.
- [ ] The lookup keyword is **ambiguous** in the prose (a plain grep returns noisy multi-hits),
      so a *unique* sigil (`arch:rbac`, never appears in prose) genuinely disambiguates.
- [ ] The index line lives in **already-hot** context (e.g. CLAUDE.md), so consulting it costs
      zero tool calls — never as a separate cold file the agent must open first.
- [ ] You will **measure** it against the plain-grep baseline rather than assume it helps.

If you can't check all four, the markdown headers already do the job. Save the tokens.

## If you do add one

- Use a **unique sigil** that never appears in prose (`arch:`, `stack:`) so one grep = exact hit.
- Put the **same token** in the hot index line and the cold anchor → `grep "arch:x" *.md` returns
  both the pointer and the deep section in one shot.
- Anchors as HTML comments are render-invisible, grep-visible.
- Run an **orphan check**: every index token must resolve to an anchor (and ideally vice-versa).
  A tiny script that diffs the token sets catches drift.

## What to do instead, almost always

Just **trim the hot file** (`hot-vs-cold.md`). Moving prose cold and leaving a one-line pointer
captures the real token win without the index machinery. The agent finds the cold detail via
ordinary header/keyword grep when it needs it.
