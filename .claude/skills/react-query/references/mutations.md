# Mutation Patterns

Writing server state. Every mutation should invalidate or update the cache it
affects so the UI reflects the new truth. Reach for optimistic updates when the
change should feel instant and is safe to roll back.

## Basic Mutation

Invalidate the affected queries on success; surface errors to the user on failure:

```typescript
import { useMutation, useQueryClient } from "react-query";

function useCreateUser() {
  const queryClient = useQueryClient();

  return useMutation(createUser, {
    onSuccess: () => {
      queryClient.invalidateQueries(["users"]);
    },
    onError: (error: Error) => {
      toast.error(error.message);
    },
  });
}
```

## Optimistic Updates

Apply the change to the cache immediately, snapshot the previous value, roll back
on error, and re-sync on settle. This is the canonical four-callback shape —
`onMutate` (cancel in-flight + snapshot + write), `onError` (restore), `onSettled`
(invalidate):

```typescript
function useUpdateUser() {
  const queryClient = useQueryClient();

  return useMutation(updateUser, {
    onMutate: async (updatedUser) => {
      await queryClient.cancelQueries(["user", updatedUser.id]);

      const previousUser = queryClient.getQueryData(["user", updatedUser.id]);

      queryClient.setQueryData(["user", updatedUser.id], updatedUser);

      return { previousUser };
    },
    onError: (err, updatedUser, context) => {
      if (context?.previousUser) {
        queryClient.setQueryData(
          ["user", updatedUser.id],
          context.previousUser,
        );
      }
    },
    onSettled: (data, error, updatedUser) => {
      queryClient.invalidateQueries(["user", updatedUser.id]);
    },
  });
}
```
