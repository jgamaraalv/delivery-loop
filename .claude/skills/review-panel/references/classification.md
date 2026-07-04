# Change classification — routing signal tables

This is the detailed reference behind Step 2 of `SKILL.md`. Routing is **additive** (one change
can light up several lanes) and **inclusive** (when a signal is borderline, include the
specialist — a false include costs one parallel review; a false exclude ships a defect unseen).
The three quality reviewers (`sr-reviewer`, `sa-reviewer`, `qa-reviewer`) always run regardless of
anything here; these tables only decide which *specialists* to add.

Classify primarily by **path + extension**. When a file is ambiguous (e.g. a bare `.ts` that
could be either layer), open its hunks and judge by **content** — what the code imports and does
matters more than where it lives.

---

## frontend → add `frontend-reviewer`

| Signal kind | Examples |
|-------------|----------|
| Component/markup extensions | `.tsx` `.jsx` `.vue` `.svelte` `.astro` |
| Client-side `.ts/.js` by location | files under `components/` `pages/` `app/` `hooks/` `views/` `screens/` `features/` `containers/` `widgets/`; a client router; a client store (Redux/Zustand/Pinia) |
| Styling | `.css` `.scss` `.sass` `.less`, CSS Modules (`*.module.css`), CSS-in-JS (`styled`, `emotion`, `vanilla-extract`), `tailwind.config.*` |
| Frontend tooling/config | `vite.config.*` `next.config.*` `postcss.config.*` `.storybook/` `*.stories.*` |
| Content signals | imports from `react` `vue` `svelte` `next/*` `@mui` `@chakra` etc.; JSX/template returns; DOM/`window`/`document` usage |

Skip only when the change is clearly non-UI (pure server/library/tooling code with no client surface).

---

## ui-ux → also add `ui-ux-reviewer`

A **visual-layer subset of frontend** — added when the change affects how the UI *renders*, not
just its logic. `ui-ux-reviewer` judges the rendered pixels (alignment, spacing, hierarchy,
responsive, a11y), so it only earns its slot when there's something visual to judge.

| Add ui-ux-reviewer when the diff touches… | Examples |
|-------------------------------------------|----------|
| Markup / layout structure | JSX/template element trees changed, new/removed components in the render output, conditional rendering of UI |
| Styling | any `.css/.scss/.less`, class-name changes, inline styles, CSS-in-JS rules, layout props (flex/grid/spacing) |
| Design system / tokens | theme files, design tokens, `.figma.ts` / Code Connect, icon sets, typography scale |
| Accessibility | `aria-*`, roles, `alt`, labels, focus management, keyboard handlers on interactive elements |

**Skip ui-ux-reviewer** when a frontend change is purely logic with no markup/style touched —
e.g. a custom hook, a data-fetching/transform function, a context value, a util — where nothing
about the rendered output changes.

---

## backend → add `backend-reviewer`

| Signal kind | Examples |
|-------------|----------|
| Server `.ts/.js` by location | files under `routes/` `controllers/` `services/` `repositories/` `models/` `api/` `server/` `handlers/` `middleware/` `usecases/` `domain/` `infra/` |
| API endpoints | `app/api/**` and `pages/api/**` (Next route handlers), Express/Fastify route defs, NestJS controllers/providers, GraphQL resolvers, tRPC routers |
| Data layer | `.sql`, migration files (`migrations/`, `*.migration.*`), `prisma/schema.prisma`, ORM entities, query builders, Knex/TypeORM/Sequelize/Drizzle usage |
| Messaging / jobs | queue workers, BullMQ processors, event handlers, cron/scheduler defs |
| Backend config/content | `nest-cli.json`, `ormconfig`, server bootstrap; imports of `express` `fastify` `@nestjs/*` `pg` `mysql` `mongoose` `ioredis`, `fs`, `http(s)` server APIs |

---

## security → add `security-auditor`

The widest net — include it on **any** of these, and when in doubt, include it. `security-auditor`
audits against the OWASP Top 10 and hunts race/TOCTOU bugs.

| Surface | Signals |
|---------|---------|
| Authentication / authorization | paths or symbols with `auth` `login` `logout` `signin` `signup` `session` `token` `jwt` `oauth` `saml` `password` `mfa` `otp`; `permission` `role` `acl` `policy` `guard` `can*`; authz middleware |
| Cryptography & secrets | `crypt` `cipher` `hash` `bcrypt` `argon` `scrypt` `hmac` `sign`/`verify`; `secret` `apiKey` `privateKey` `credential`; `.env`, secret-store reads, anything logging tokens/PII |
| Injection & untrusted input | string-built SQL/NoSQL/command, raw query interpolation, `eval`/`exec`/`child_process`, template injection, deserialization of untrusted data |
| File & request surface | file upload handling, path construction from input (path traversal), `fs` with user input, outbound requests built from user input (SSRF), open redirects |
| Access control on resources | endpoints that read/write a resource by id (IDOR/BOLA), tenant/ownership checks |
| Supply chain | `package.json` / lockfile dependency **additions or upgrades**, new postinstall scripts, new third-party SDKs |

When a change is exclusively security-relevant (e.g. an auth middleware rewrite), `security-auditor`
runs alongside the three quality reviewers and any other lane the same files trigger.

---

## Worked routing examples

- **`src/components/Modal.tsx` + `src/components/Modal.module.css`** → quality 3 + `frontend-reviewer`
  + `ui-ux-reviewer` (markup *and* styling).
- **`src/hooks/usePagination.ts`** (no markup) → quality 3 + `frontend-reviewer` (logic only — *no*
  ui-ux-reviewer).
- **`src/server/routes/orders.ts` + `migrations/0007_add_index.sql`** → quality 3 + `backend-reviewer`.
- **`src/auth/session.ts` + `package.json` (added `jsonwebtoken`)** → quality 3 + `backend-reviewer`
  + `security-auditor` (auth surface **and** a new dependency).
- **Full-stack feature** touching `app/checkout/page.tsx`, `app/api/checkout/route.ts`, and
  `src/payments/charge.ts` → quality 3 + `frontend-reviewer` + `ui-ux-reviewer` + `backend-reviewer`
  + `security-auditor` (payment/charge = security surface). All four specialists fire — that's the
  inclusive default working as intended.
