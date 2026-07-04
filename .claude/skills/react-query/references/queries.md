# Query Patterns

Reading server state. Every query needs a stable key, a fetcher, and explicit
loading/error handling. Use the `enabled` option whenever the query depends on a
value that may not be ready yet.

## Basic Query Hook

Wrap each query in a typed, feature-specific hook so components stay declarative:

```typescript
import { useQuery } from "react-query";
import { fetchUser, User } from "@/services/api/users";

export function useUser(userId: string) {
  return useQuery<User, Error>(["user", userId], () => fetchUser(userId), {
    enabled: !!userId,
    staleTime: 1000 * 60 * 10, // 10 minutes
  });
}
```

## Query with Error Handling

Services should throw user-friendly errors that React Query can catch and the UI can display directly:

```typescript
// services/api/users.ts
export async function fetchUser(userId: string): Promise<User> {
  const response = await fetch(`/api/users/${userId}`);

  if (!response.ok) {
    // Throw user-friendly error message
    throw new Error('Unable to load user profile. Please try again.');
  }

  return response.json();
}

// Component usage
function UserProfile({ userId }: { userId: string }) {
  const { data: user, isLoading, error } = useUser(userId);

  if (isLoading) return <LoadingSpinner />;
  if (error) return <ErrorMessage message={error.message} />;

  return <ProfileCard user={user} />;
}
```

## Dependent Queries

Gate the second query on the first's data via `enabled` so it only runs once its prerequisite resolves:

```typescript
function useUserWithPosts(userId: string) {
  const userQuery = useUser(userId);

  const postsQuery = useQuery(["posts", userId], () => fetchUserPosts(userId), {
    enabled: !!userQuery.data,
  });

  return { userQuery, postsQuery };
}
```

## Paginated Queries

`keepPreviousData` keeps the last page visible while the next loads, avoiding layout flashes:

```typescript
function usePaginatedUsers(page: number, limit: number = 10) {
  return useQuery(
    ["users", "list", { page, limit }],
    () => fetchUsers({ page, limit }),
    {
      keepPreviousData: true,
    },
  );
}
```

## Infinite Scroll

`useInfiniteQuery` accumulates pages; `getNextPageParam` derives the next cursor from the last page:

```typescript
import { useInfiniteQuery } from "react-query";

function useInfiniteUsers() {
  return useInfiniteQuery(
    ["users", "infinite"],
    ({ pageParam = 1 }) => fetchUsers({ page: pageParam }),
    {
      getNextPageParam: (lastPage) => lastPage.nextPage ?? undefined,
    },
  );
}
```
