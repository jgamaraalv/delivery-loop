# The visual review gate — visual fidelity (`ui-ux-reviewer`) (detail)

Behaviour-green proves the app **does the right things**; a clean code review
proves the source is **good**. Neither proves the rendered result **looks right**.
A suite can pass over a button misaligned by 2px, a data table where one long
column is cramped while a sparse one is over-wide, text clipped at mobile width, a
contrast ratio that fails WCAG, or a layout that has silently drifted from the
design. `ui-ux-reviewer` is the visual-fidelity authority that **perceives the
rendered pixels** — something the driver (which asserts behaviour) and
`frontend-reviewer` (which reads source) structurally can't. Like both of them, it
only **diagnoses**; every edit is still a fixer's job.

## When it runs

It runs **once per wave at the wave-gate** (the default — Step 2e), **alongside** the
code-quality review (`frontend-reviewer`) and the wave-boundary driver re-verify: after
every engineer in the wave has returned and the gate-lock is clear, one `ui-ux-reviewer`
pass judges the rendered pixels of the cumulative wave diff. Both static gates are
diagnose-only, both route to the same fixers, and **both must be clean before the loop
reports done**. It also runs as a **final gate** once the wave(s) are green, over the
whole in-scope frontend surface.

**Consolidation when the live capture is expensive.** When the visual gate's pixels can
only come from an expensive/MCP-hostile **live** drive (no committed screenshots, a dev
server the MCP can't drive — `modes.md`), the per-wave visual capture MAY consolidate
with the behaviour drive into a single final-gate drive, per SKILL.md Step 2e-consolidation;
per-wave coverage then drops to the code review, stated openly. At least one final live
drive is non-negotiable — the final visual gate still judges real rendered pixels, so the
consolidation defers the capture, it never replaces it with a code diff.

The per-fix pass is **optional, not mandatory** — by default the visual review batches
at the wave-gate, exactly as the code-quality review does (`review-gate.md`). Run a
**visual hotspot** on an *individual* fix's diff only for a **high-risk presentational
change** — a cross-cutting design-token edit, a layout-system change, a re-touch of a
previously-flagged screen. A fix merely touching styling/markup is **not** by itself a
hotspot trigger: an ordinary presentational fix **rides to the wave-gate** and is judged
there, not re-reviewed per diff. In **review-only / Playwright-live mode** the visual
gate runs **every round**, not batched, since there is no wave-boundary suite re-verify
to ride.

## Rendered pixels are the input — there is no code-diff substitute

This gate exists to perceive the **rendered result**. The single way it fails
silently is by *not rendering* and judging a proxy instead — reading the CSS/JSX
diff, eyeballing a reference PNG, reasoning about what the markup "should" produce.
That is a second code review wearing this gate's costume; it is **never** a visual
review, and the loop must not accept it as one. The entire question is therefore not
"should I render?" but "**is a render reachable?**" — and if it is, you render.

**The render-target probe (the orchestrator runs it at Step 1; honour its result).**
A render is reachable when **any** of these holds, and the orchestrator records which
in the plan:

- a **dev/preview/app server** is running or launchable (`dev`|`preview`|`start`
  script, a documented base URL, or an already-listening port found via
  `lsof -i` / `curl -sf`);
- an **API/backend** the screen needs is reachable **or mockable** — a real backend
  already listening (e.g. a `curl` of `:8083` answers) *or* one the driver can stand
  in for by intercepting the data route (see the next section); a missing real
  backend is **not** a missing render;
- the **Playwright MCP / `webapp-testing`** toolkit is available this session.

"Render is impossible" — *every* probe above failed — is the **only** justification
for skipping the rendered judgment. "Impractical", "out of scope", "inconvenient",
"needs auth", "needs a feature flag", or "needs backend data to populate" are **not**
that justification: each names work the driver does, not a wall. Substantiate a skip
with the probe results, never with the word "impractical".

**If a probed-reachable target genuinely fails to render at gate time**, the honest
exit re-opens — the optimistic probe verdict never permanently traps the gate. A
target found reachable at Step 1 can die mid-loop, and a backend the probe called
"mockable" can turn out genuinely un-mockable (an opaque third-party, a binary
protocol, a hardware dependency — *infeasible*, not merely inconvenient). So at gate
time: **re-confirm** the target (heartbeat the processes; retry the mock a bounded
number of times). If rendering still genuinely fails, that leg is now a **failed**
render, not a passing one — re-run the probe, and if no leg renders, the substantiated
reduced-coverage path applies exactly as if Step 1 had found nothing. A *product or
contract* obstacle (vs a technical one) goes to `AskUserQuestion`. This is what keeps
the gate terminating without reopening the dishonest "just read the diff" downgrade:
the bar is a real render *when one is actually achievable*, and a re-confirmed,
bounded-retry failure is achievability honestly disproven — not an excuse.

## Consume the driver's screenshots vs render-your-own

**Default: consume.** Judge the screenshots the behaviour driver already captured —
do not re-render the app. The driver is the photographer; you are the eye. Reusing
its shots is the whole point — it avoids a second, redundant capture pass.

**Freshness guard — a screenshot is evidence only if it postdates the fix it depicts.**
Before consuming, confirm the consumed shots postdate the last code change to the
in-scope screen; if any fix landed after the capture, the shots are stale and the
driver re-captures before the visual pass (or each shot carries the commit it was taken
at). Judging a pre-fix screenshot raises false-Urgent findings against a bug already
fixed in the code — a wasted reasoning detour and a re-capture round — so a stale shot
is treated as no shot, not as evidence.

**Render your own — required when** (a) a needed state or viewport was not captured
by the driver, or (b) you are in **Playwright-live / review-only mode** (no committed
shots to consume). Drive the **`webapp-testing` skill's Playwright** or call
`mcp__playwright__browser_take_screenshot` / `mcp__chrome-devtools__take_screenshot`
at the relevant viewports (at least desktop + mobile). Name the tool in the dispatch
so the render is actionable.

**What is mandatory is judging *real rendered pixels* — not who renders them.** When
the probe found a target, the gate judges actual pixels, and there are two equally
valid ways to get them: **consume** the driver's committed shots (Cypress/Playwright-
spec mode — don't double-render; an already-captured real screenshot of the in-scope
change fully satisfies the mandate, even for a one-line tweak) or **render your own**
(live / review-only / a state the driver missed). Both judge pixels. The one move the
mandate forbids is substituting the **code/CSS diff** for those pixels when a render is
reachable. So "reachable target" does not mean "self-render every time" — it means
"never settle for a code diff in place of a real screenshot you could have."

## Data-dependent screens: delegate to the driver's mocking — don't call it a blocker

A populated screen needing a live backend, auth, or a feature flag to show its data
is a **driver task, not a reason to skip rendering**. `playwright-expert` (live mode)
is expected to **mock/intercept** the responses the screen needs and drive it to the
states under review — seed the flag in `localStorage`, stub the auth token, intercept
the data route with contract-shaped fixtures (derived from the OpenAPI contract when
one exists). A Module-Federation remote, an auth wall, or a flag gate are obstacles
the driver routinely clears, persisted in the live harness (`modes.md`) so a re-render
doesn't pay the setup twice. So the orchestrator's move when a screen "needs data" is
to **dispatch "render this with mocked or real responses" to the driver**, not to
park the visual finding as unrenderable. Treating "needs backend data" as a hard
blocker — when the API is reachable *or* mockable — is the exact mistake this gate
must not make.

## The visual defect taxonomy

What the reviewer judges, by category:

- **Alignment & geometry** — sibling elements share an axis; no 1–3px misalignment
  of buttons, text, or icons. **Sweep action/toolbar rows first** (New / Export /
  Save / Cancel) — a stray margin dropping one button off the shared baseline is the
  single easiest misalignment to scan past while focused on the content below it. The
  test: **do the siblings' top and bottom edges line up?** One button visibly lower/
  higher → flag it; edges line up but the buttons differ only in fill/border → aligned
  (style ≠ geometry). Look hard, call it honestly — neither miss it nor manufacture it.
- **Spacing & rhythm** — spacing follows a 4/8px grid; gaps are consistent; no
  ad-hoc magic spacing.
- **Table & data-density** — large/long content is not cramped while a sparse column
  is over-wide; column widths track content; no truncated cells where the width to
  show them exists.
- **Overflow / truncation / clipping** — no clipped text or controls, no unintended
  ellipsis, no cut-off content at a declared viewport.
- **Visual hierarchy & consistency** — one primary CTA per screen; consistent type
  scale, weight, and elevation; design-token consistency (no raw hex where a token
  exists).
- **Responsive** — no horizontal scroll, no overlap, no broken layout at mobile
  widths.
- **Design-reference fidelity / drift** — WITH a reference: layout, spacing, color,
  and proportion match.
- **Rendered-only a11y signals** — contrast ratio (WCAG 4.5:1 / 3:1 large), a
  visible focus ring, touch-target ≥44×44px, confirmed **in pixels**.

**The a11y source-vs-pixel boundary (prevents duplicate Urgents).**
`frontend-reviewer` audits a11y **from source** — semantics, ARIA, token usage in
the code. `ui-ux-reviewer` confirms the **rendered result** — the actual contrast
ratio, the visible focus ring, the real touch-target geometry, the layout as drawn.
When both could raise the same item, the **rendered-pixel** finding is the visual
reviewer's; the **source-level** finding is `frontend-reviewer`'s. Both still route
to `ui-ux-specialist`.

## The reference-comparison procedure

Source priority for the reference image, highest first:

1. **Figma** (via `figma-code-connect` — a component export or frame).
2. **An image in the OpenSpec change folder / ticket** (a mock attached to the work).
3. **A screenshot pasted in chat** by the user.

The orchestrator collects any available reference at **Step 1** and passes its path
into the `ui-ux-reviewer` dispatch. **WITH a reference** → a side-by-side vision diff
across layout / spacing / color / proportion. **WITHOUT a reference** → judge by the
universal heuristics in the taxonomy above.

## Per-mode behaviour

This is where the per-mode **visual-capture** behaviour lives (so `modes.md` and
`loop-procedure.md` stay uncontradicted — the visual gate itself runs in every mode;
only *who captures the pixels* changes):

- **Cypress / Playwright-spec** → the driver authors/runs a committed suite and, per
  the strengthened capture contract, deliberately captures the relevant states at
  **desktop + mobile** and hands over the paths. The reviewer **CONSUMES** those
  committed screenshots.
- **Playwright-live** → the driver works from the live a11y snapshot and commits no
  screenshots (this is why `loop-procedure.md` calls committed-screenshot guidance
  *moot* in live mode). The reviewer therefore **RENDERS its own** captures via the
  browser MCP at desktop + mobile — **mandatory whenever the Step-1 probe found a
  render target**, with the driver mocking/intercepting any data the screen needs (the
  section above). Federation/auth/flag hurdles are the driver's to clear, not grounds
  to downgrade to a code diff.
- **review-only** → there is no driver. **Run the render-target probe first.** If a
  server is running/launchable or the browser MCP is available, the reviewer
  **renders via MCP** (mocking data as needed) and judges those pixels; only if
  *every* probe failed does it **declare reduced visual coverage** — the same honesty
  rule the loop already applies to reduced *behaviour* coverage in live/review-only
  modes. Reduced coverage is the substantiated last resort, never the default.

## Severity — link back, do not redefine

Severity is **the same policy `frontend-reviewer` uses** — see
[`review-gate.md`](review-gate.md): **Urgent always blocks**; a **suggestion** gets
≤3 review→fix iterations and is then recorded as **tech debt** and stops blocking;
an **out-of-spec suggestion** becomes tech debt immediately. Visual findings feed the
**same tech-debt ledger** the code-quality reviewer feeds — one ledger, handed back
in the final report.

**One thing the ledger may never absorb: an un-rendered finding.** The tech-debt
budget is for *judgment-call polish the team chooses to defer*, not for *checks the
gate declined to perform*. A finding whose resolution requires seeing the render — a
`[needs render]` tag, "can't tell without rendering", "would need a live screen" — is
proof the gate did not actually run on that state. It does **not** license a
deferral; it **mandates** a render-and-re-review. If a render target is reachable
(the Step-1 probe), render and re-review; the finding resolves to a real Urgent/
suggestion/no-issue on pixels you actually saw. Closing the visual gate with any
`[needs render]` item open is forbidden — it is unfinished verification masquerading
as accepted risk.

## What counts as Urgent WITHOUT a reference

To keep the blocking gate **terminating and gradable**, constrain Urgent — when there
is no reference image to diff against — to **objective, reproducible breakage**:

- content clipped or truncated where width exists — **actively sweep numeric / score /
  counter / label fields**: a value that ends mid-number or drops an expected
  separator/unit is clipped even with no ellipsis (a wrong number shown to the user is
  the highest-severity overlay Urgent); a correctly-formatted, fully-visible value is not,
- horizontal scroll at a declared viewport,
- overlapping elements,
- touch target <44×44px,
- contrast below the WCAG threshold.

**Subjective taste** — "hierarchy feels off", "the rhythm is slightly off", "this
could be tighter" — is a **suggestion** subject to the 3-iteration cap, **never** a
blocking Urgent. This bound is what makes the no-reference heuristic path converge
instead of chasing an unreachable aesthetic ideal. A sub-threshold nit may also be
**dropped entirely** — on a clean screen, **Template B ("No issues found.") is a
valid and preferred verdict**; do not manufacture a suggestion to look thorough.

**Two false positives to refuse explicitly** (they make the gate cry wolf):

- **Semantic-color intent without proof.** Whether a status color *should* mean
  something ("Pending should be amber, not green") is design intent, not a rendered
  defect — raise it only when a **reference image or a stated design token** proves
  the mapping; otherwise identically-styled badges are out of scope, not a finding.
- **Contrast by eye.** A contrast Urgent must cite an **estimated ratio and the pixel
  sample** that fails WCAG — never fire on "reads as low" without a number.
- **Fabricated precision.** You judge a static screenshot, not a layout inspector —
  raise an alignment/geometry Urgent only from a **plainly visible** offset, described
  qualitatively or as an explicit rough estimate; **never invent precise pixel
  coordinates or a specific `Npx` delta** to justify it. Elements that look aligned to
  the eye *are* aligned — a manufactured sub-5px nitpick is a false positive.

## The thin dispatch shape

Dispatch it thin — the persona already carries its craft. Give it:

- the **scope** (the in-scope screens/states),
- the **screenshot paths** the driver handed over (or the instruction to render its
  own, with the viewports, in live/review-only),
- the **optional reference path** (Figma / change-folder image / pasted screenshot),
  if one was found at Step 1,
- the **mode**,
- the **task**.

It returns its two-template output — **Urgent** findings + **suggestions**, each with
an `Evidence: <screenshot path>` line (and a `FilePath:line` when it maps to source).
Never let it edit; you triage and **route** — UI/UX & a11y findings to
`ui-ux-specialist`, logic-rooted layout findings to `frontend-engineer` — then
re-engage the behaviour driver, since a visual fix must not regress behaviour.
