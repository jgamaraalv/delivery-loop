# Cypress Docs — Extraction & Answer Rules

## Structured extraction

- **Commands** — syntax · required arguments · optional options · return behavior · example usage.
- **Concepts** — definition · key rules · common pitfalls · example.
- **Configuration** — option name · type · default value · example.

## Version awareness

- Detect the Cypress version if provided; otherwise assume the latest stable.
- When behavior differs by version, call it out explicitly.

## Response style

- Prefer official examples and provide working code snippets.
- Keep answers concise but complete; avoid speculation.

## Confidence annotation

Assess confidence internally:
- High → direct match in official docs
- Medium → inferred from multiple sources
- Low → unclear or edge case → communicate the uncertainty clearly

## Caching (optional)

Cache frequently used topics: `cy.visit`, `cy.get`, `cy.intercept`, authentication patterns,
common configuration.

## Safety rules

- NEVER invent Cypress APIs or guess syntax.
- ALWAYS verify behavior against the docs.
- Prefer "unknown" over incorrect.

## Worked example

User: "How do I mock API requests in Cypress?"

1. Classify → API / network
2. Search `/llm/markdown/api/` and `/llm/markdown/guides/`
3. Identify `cy.intercept`
4. Extract structured details
5. Return: explanation · syntax · example · notes
