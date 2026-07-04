# Production-safety gates — migrations & feature flags (detail)

Two gates protect production from a change that passes its tests but breaks on
deploy. Apply each **only if the repo uses it**; if the repo uses neither, say so
plainly and skip — don't invent a mechanism the project doesn't have.

## Migration safety (when the change touches the schema)

A schema migration is the backend's highest-risk artifact: it runs once, against
live data, often holding a lock. Treat it as a gate whenever the change adds or edits
a migration (look for a `migrations/` dir, Prisma `schema.prisma` + `prisma migrate`,
Knex/TypeORM/Sequelize migrations, or raw SQL migration files). `database-engineer`
owns the migration; the behaviour driver proves it applies cleanly.

- **Forward-only and reversible where supported.** The migration moves the schema
  forward; provide a down/rollback where the tooling supports it. Never edit a
  migration that has already shipped — add a new one.
- **Safe on a live table.** No blocking lock on a hot table without an online
  strategy: add columns nullable (or with a fast default), backfill in batches, then
  enforce `NOT NULL`/constraints in a later step; build indexes concurrently where
  the engine allows. A migration that table-locks a large hot table in one shot is a
  blocking finding.
- **Never silently destructive.** Dropping a column/table or a narrowing type change
  needs explicit, acknowledged sign-off (`AskUserQuestion`) — and usually a
  deprecate-then-drop sequence across releases, not a single destructive step.
- **Proven to apply.** The driver runs the migration against a test database (the
  same container/seed the integration suite uses) and confirms it applies cleanly and
  the app works against the new schema — both the migrated path and, where relevant,
  the expand/contract intermediate state.
- **Shared-stack pre-flight — the test database may be shared by a parallel session.**
  That "test database" is often a single local container (one Supabase/Postgres stack
  on the dev machine), not a private one — a second session working the same tree can
  be resetting or holding connections on it at the same moment. So **before any
  `db reset` / migration apply, check for contention and serialize**: look for a
  concurrent reset (`pgrep -f "db reset"`) and for active connections
  (`pg_stat_activity`); if either is busy, wait for a clean window rather than firing
  into it. When a reset still collides — a deadlock (`40P01`), a half-applied schema,
  or spurious gate reds (RLS/grant failures that trace to a foreign in-flight
  migration) — read it as an **environmental** result to **retry in a clean window**,
  **not** a product failure to route to a fixer. A deadlock on a shared stack is noise,
  not a bug in the change.
- **Run the reset and the suite as separate steps, never chained.** Gate the suite on the
  reset's *verified exit-0*: run `db reset`, confirm it printed its success line, **then**
  run the suite as a second command. A chained `db reset && … ; test:rls` lets a failed
  reset short-circuit into a suite that runs against a broken/half-applied stack and reports
  a phantom `Result: FAIL` that reads exactly like a product regression — costing a
  false-alarm diagnosis instead of surfacing the reset failure as itself. Recover a
  crash-looped container with a `db stop`/`db start`, **not** a retry-in-place.

## Feature flags (when the project uses them)

If the repo has a feature-flag system (a flag provider/SDK, a flags config,
`isEnabled`/`getFlag`-style helpers, env-driven toggles), treat it as a gate:

- **Every new or changed behaviour in scope sits behind a flag.** With the flag
  **off**, the service must behave exactly as production does today — no change in
  responses, side effects, or data leaks out.
- Have the **behaviour driver prove both paths**: a flag-**on** run that exercises the
  new behaviour, and a flag-**off** run that asserts the current production behaviour
  is untouched (the no-leak check). The off-path run is the one teams forget and the
  one that protects production.
- If any in-scope change is **not** behind a flag, treat that as a blocking finding:
  route the gating work to `backend-engineer` (and `database-engineer` if the data
  path must branch), then re-verify both paths.

If you're unsure whether a change *should* be flagged or how destructive a migration
really is, **ask the user** rather than assuming.
