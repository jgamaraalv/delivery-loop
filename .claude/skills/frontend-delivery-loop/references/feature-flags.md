# Feature flags (when the project uses them) (detail)

This was a first-class requirement in the originating workflow, so treat it as a
gate **whenever the repo has a feature-flag system** (look for a flag provider/SDK,
a flags config, `useFlag`/`isEnabled`-style helpers, env-driven toggles). If you
find one:

- **Every new or changed behaviour in scope must sit behind a flag.** With the flag
  **off**, the app must behave exactly as production does today for users who don't
  have it enabled — no visual, behavioural, or data change leaks out.
- Have the **behaviour driver prove both paths with a committed, named assertion for
  each**: a flag-**on** test that exercises the new behaviour, and a distinct
  flag-**off** test that **positively asserts the new code path did not fire** (e.g.
  typing triggers no search / no network call) — not merely that some pre-existing
  test still passes. "The old test is still green" is not a no-leak proof; the
  no-leak proof is a new assertion that would fail if the new behaviour leaked with
  the flag off. The off-path is the one teams forget and the one that protects
  production, so **done is not reached until the driver re-runs and reports the
  flag-off no-leak assertion green by name.**
- If any in-scope change is **not** behind a flag, treat that as a blocking finding:
  route the gating work to `frontend-engineer` (and `ui-ux-specialist` if the UI
  needs to branch), then re-verify both paths.

If the repo has **no** flag system, say so plainly and skip this gate — don't invent
a flagging mechanism the project doesn't have. If you're unsure whether a change
_should_ be flagged, ask the user rather than assuming.
