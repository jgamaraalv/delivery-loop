# Workflow: Create Mock Servers

Spin up a Postman mock server from a collection or spec. Get a working mock URL for frontend development, integration testing, or demos.

## Step 1: Find the Source

If workspace ID is known, call `getWorkspace(workspaceId)` directly. Otherwise ask the user.

**From existing collection:** `getCollections` with workspace ID -> select target collection

**From local spec:** Import first:
1. `createSpec` with workspace, name, type, files
2. `generateCollection`. **Async (HTTP 202).** Poll `getGeneratedCollectionSpecs` or `getSpecCollections` for completion.

## Step 2: Check for Examples

Mock servers serve example responses. Call `getCollection` and check if requests have saved responses.

If missing, generate realistic examples:
1. `getCollectionRequest` for each request's schema
2. Generate realistic example response from the schema
3. `createCollectionResponse` to save the example

## Step 3: Check for Existing Mocks

Call `getMocks` to check if one already exists for this collection. If found, present its URL. Only create new if none exists or explicitly requested.

## Step 4: Create Mock Server

Call `createMock` with:
- Workspace ID
- Collection UID in `ownerId-collectionId` format (from `getCollection` response's `uid` field)
- Environment ID (if applicable)
- Name: `<api-name> Mock`
- Private: false (or true if preferred)

## Step 5: Present

```
Mock server created: "Pet Store API Mock"
  URL: https://<mock-id>.mock.pstmn.io
  Status: Active

  Try it:
    curl https://<mock-id>.mock.pstmn.io/pets
    curl https://<mock-id>.mock.pstmn.io/pets/1
    curl -X POST https://<mock-id>.mock.pstmn.io/pets -d '{"name":"Buddy"}'

  The mock serves example responses from your collection.
  Update examples in Postman to change mock behavior.
```

## Step 6: Integration

```
Quick integration:
  # Add to your project .env
  API_BASE_URL=https://<mock-id>.mock.pstmn.io

  # Or in your frontend config
  const API_URL = process.env.API_BASE_URL || 'https://<mock-id>.mock.pstmn.io';
```

## Step 7: Publish (optional)

If the user wants public access:
- `publishMock` for unauthenticated access (demos, hackathons, public docs)
- `unpublishMock` to make private again
