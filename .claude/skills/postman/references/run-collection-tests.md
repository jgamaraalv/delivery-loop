# Workflow: Run Collection Tests

Execute Postman collection tests, analyze results, diagnose failures, and suggest fixes.

## Step 1: Find the Collection

1. If workspace ID is known, call `getWorkspace(workspaceId)` directly. Otherwise ask the user.
2. Call `getCollections` with `workspace` parameter. Use `name` filter if specified.

## Step 2: Run Tests

Call `runCollection` with the collection UID in `OWNER_ID-UUID` format (from `getCollection` response's `uid` field).

If environment variables are needed:
1. Call `getEnvironments` to list available environments
2. Ask which to use or detect from naming convention
3. Pass the environment ID to `runCollection`

## Step 3: Parse Results

**Note:** `runCollection` returns aggregate results only (total requests, passed/failed counts, duration). It does NOT include per-request detail. Present what's available:

```
Test Results: Pet Store API
  Requests:  15 executed
  Failed:    3
  Assertions: 24 total, 21 passed
  Duration:  12.4s
```

If tests failed and per-request detail is needed, examine the collection's test scripts and request definitions with `getCollectionRequest` to help diagnose. The user may also need to check the Postman app or a monitor run for detailed failure logs.

## Step 4: Diagnose Failures

For each failure:
1. `getCollectionRequest` for full request definition
2. `getCollectionResponse` for expected responses
3. Check if API source code is in the current project
4. Explain expected vs actual
5. If code is local, find the handler and suggest the fix

## Step 5: Fix and Re-run

After fixing: offer to re-run and show before/after comparison.

## Step 6: Update Collection (if needed)

If the tests themselves need updating:
- `updateCollectionRequest` to fix request bodies, headers, or test scripts
- `updateCollectionResponse` to update expected responses
