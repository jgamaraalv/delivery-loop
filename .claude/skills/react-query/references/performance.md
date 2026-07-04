# Performance Optimization

Three high-leverage levers: structure query keys so invalidation is precise,
subscribe narrowly with `select` so components re-render less, and prefetch on
intent so navigation feels instant.

## Query Key Best Practices

Centralize keys in a typed factory so related queries share a hierarchy and can be
invalidated at any granularity (`queryKeys.users.all` invalidates everything below it):

```typescript
// Structured query keys
const queryKeys = {
  users: {
    all: ["users"] as const,
    lists: () => [...queryKeys.users.all, "list"] as const,
    list: (filters: Filters) => [...queryKeys.users.lists(), filters] as const,
    details: () => [...queryKeys.users.all, "detail"] as const,
    detail: (id: string) => [...queryKeys.users.details(), id] as const,
  },
};
```

## Selective Subscriptions

`select` narrows what a component subscribes to, so it only re-renders when the
derived slice changes — not on every field of the cached object:

```typescript
// Only subscribe to user name changes
function useUserName(userId: string) {
  return useUser(userId, {
    select: (user) => user.name,
  });
}
```

## Prefetching

Warm the cache on user intent (e.g. hover) so the data is already there when they navigate:

```typescript
function UserListItem({ userId }: { userId: string }) {
  const queryClient = useQueryClient();

  const handleMouseEnter = () => {
    queryClient.prefetchQuery(
      ['user', userId],
      () => fetchUser(userId),
      { staleTime: 60000 }
    );
  };

  return (
    <li onMouseEnter={handleMouseEnter}>
      <Link to={`/users/${userId}`}>View Profile</Link>
    </li>
  );
}
```
