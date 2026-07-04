# Workflow: Discover APIs

Answer natural language questions about available APIs across Postman workspaces. Find endpoints, check response shapes, understand what's available.

## Step 1: Search

1. If workspace ID is known, call `getWorkspace(workspaceId)` directly. Otherwise ask the user.
2. Call `getCollections` with `workspace` parameter. Use `name` filter to narrow.
3. If sparse, broaden:
   - `searchPostmanElements` as fallback (public network only, not private workspaces)
   - Note: `getTaggedEntities` and `getCollectionTags` may return 404/403 on non-Enterprise plans. Do not rely on these for discovery.

## Step 2: Drill Into Results

For each relevant hit:
1. `getCollection` for overview (default returns lightweight map with `itemRefs`, not full payloads)
2. Scan endpoint names from the map to identify relevant folders/requests
3. `getCollectionRequest` for specific relevant endpoints (targeted, not bulk)
4. `getCollectionResponse` for specific response data
5. `getSpecDefinition` if linked spec exists

## Step 3: Present

**Found:**
```
Yes, you can get a user's email via the API.

  Endpoint: GET /users/{id}
  Collection: "User Management API"
  Auth: Bearer token required

  Response includes:
    { "id": "usr_123", "email": "jane@example.com", "name": "Jane Smith" }

  Want me to generate a client for this API?
```

**Not found:** Show closest matches and explain why they don't match.

**Multiple results:** List collections with endpoint counts, ask which to explore.
