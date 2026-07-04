# Workflow: API Documentation

Analyze, improve, and publish API documentation from OpenAPI specs and Postman collections.

## Step 1: Find the Source

Check for API definitions in order:

**Local specs:** Search for `**/openapi.{json,yaml,yml}`, `**/swagger.{json,yaml,yml}`

**Postman specs:** `getAllSpecs` with workspace ID, then `getSpecDefinition` for full spec

**Postman collections:** `getCollections` then `getCollection` for full detail

## Step 2: Analyze Completeness

```
Documentation Coverage: 60%
  Endpoints with descriptions:     8/15
  Parameters with descriptions:    22/45
  Endpoints with examples:         3/15
  Error responses documented:      2/15
  Authentication documented:       Yes
  Rate limits documented:          No
```

## Step 3: Generate or Improve

**Sparse spec:** Generate documentation for each endpoint (summaries, parameter tables, request/response schemas, examples, error docs, auth requirements).

**Partial spec:** Fill gaps (add missing descriptions inferred from naming/schemas, generate realistic examples, add error responses, document auth and rate limits).

## Step 4: Apply Changes

Ask the user which output:
1. **Update the spec file** - Write improved docs back into OpenAPI spec
2. **Update in Postman** - `updateCollectionRequest` to add descriptions and examples
3. **Publish public docs** - `publishDocumentation` with collection ID, returns public URL. `unpublishDocumentation` to take down.
4. **Generate markdown** - Create `docs/api-reference.md` for the project

## Step 5: Sync

If both spec and collection exist, keep in sync:
- `syncCollectionWithSpec` to update collection from spec (async, OpenAPI 3.0 only)
- `syncSpecWithCollection` to update spec from collection changes
