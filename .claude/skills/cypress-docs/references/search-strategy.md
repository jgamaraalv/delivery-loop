# Cypress Docs — Search Strategy

## Source prioritization

Always search these first:
- https://docs.cypress.io
- https://www.cypress.io

## 1. Classify the query

| Query Type        | Search Location              |
|-------------------|------------------------------|
| How do I...       | /guides/, /core-concepts/    |
| What is...        | /core-concepts/              |
| API / Commands    | /api/commands/               |
| Assertions        | /api/assertions/             |
| Config issues     | /configuration/              |
| CI/CD             | /guides/ci-cd/               |
| Errors            | /references/error-messages/  |

## 2. Search flow

1. `/llm/*` (discovered via `/llms.txt`)
2. Standard docs pages
3. `/changelog/`
4. `cypress.io` (blog, updates)

## 3. Error-aware routing

If the query includes error messages or stack traces:
1. Search `/references/error-messages`
2. Expand to guides and API docs

## LLM path auto-discovery

- Always parse `/llms.txt` first.
- Prefer Markdown/JSON under `/llm/*` — cleaner structure, less HTML noise.
- Every site path has an optimized mirror under `/llm` (e.g. `https://docs.cypress.io/app/faq` →
  `https://docs.cypress.io/llm/markdown/app/faq.md`).
- Adapt dynamically to new `/llm/*` paths and updated formats; fall back to standard pages when
  `/llm/*` is incomplete.
