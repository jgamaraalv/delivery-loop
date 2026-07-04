# Concurrent React Features

## Table of Contents
- [useTransition](#usetransition)
- [useDeferredValue](#usedeferredvalue)
- [Choosing Between Them](#choosing-between-them)
- [Suspense for Data Fetching](#suspense-for-data-fetching)
- [useOptimistic](#useoptimistic)
- [The use Hook](#the-use-hook)

## useTransition

Marks a state update as non-urgent (transition lane), allowing urgent updates (user input) to interrupt it.

```tsx
function SearchPage() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<Item[]>([]);
  const [isPending, startTransition] = useTransition();

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    const value = e.target.value;
    setQuery(value);  // Urgent: update input immediately

    startTransition(() => {
      setResults(filterLargeDataset(value));  // Non-urgent: can be interrupted
    });
  }

  return (
    <div>
      <input value={query} onChange={handleChange} />
      {isPending && <Spinner />}
      <ResultsList items={results} />
    </div>
  );
}
```

**How it works**: Without `startTransition`, both `setQuery` and `setResults` would be in the same high-priority lane. With it, `setResults` goes to a transition lane — React processes the input update first, and if another keystroke arrives before the filter finishes, it discards the in-progress work.

**`isPending`**: true while the transition is in progress. Use for loading indicators that don't replace content (spinners, opacity changes).

### Important: Transitions Don't Make Things Faster

They make the UI _feel_ faster by ensuring urgent interactions (typing, clicking) are never blocked by expensive renders.

## useDeferredValue

Returns a deferred version of a value that lags behind during urgent updates.

```tsx
function SearchResults({ query }: { query: string }) {
  const deferredQuery = useDeferredValue(query);
  const isStale = query !== deferredQuery;

  const results = useMemo(
    () => filterLargeDataset(deferredQuery),
    [deferredQuery]
  );

  return (
    <div style={{ opacity: isStale ? 0.7 : 1 }}>
      <ResultsList items={results} />
    </div>
  );
}
```

**Two-step process**:
1. Urgent update occurs → React re-renders with old `deferredQuery` value
2. After urgent render completes → React schedules background re-render with new value

This is interruptible — if another urgent update arrives, React discards the background render.

## Choosing Between Them

| Scenario | Use |
|----------|-----|
| You call `setState` directly | `useTransition` — wrap the setter |
| Value comes from props or parent | `useDeferredValue` — wrap the value |
| Need loading indicator | `useTransition` — gives `isPending` |
| Third-party library controls state | `useDeferredValue` — you can't wrap their setter |

**Rule of thumb**: `useTransition` wraps the *cause*, `useDeferredValue` wraps the *effect*.

## Suspense for Data Fetching

Suspense lets a component "throw a promise" to indicate it's not ready. React marks the fiber as suspended and shows the fallback.

```tsx
// With a Suspense-compatible data source (React Query, Relay, use() hook)
function UserProfile({ userId }: { userId: string }) {
  return (
    <Suspense fallback={<ProfileSkeleton />}>
      <UserDetails userId={userId} />
    </Suspense>
  );
}

function UserDetails({ userId }: { userId: string }) {
  const user = use(fetchUser(userId)); // Suspends until resolved
  return <div>{user.name}</div>;
}
```

### Suspense + Transitions

When a promise suspends inside a transition, it inherits the transition's priority. React keeps showing the current UI instead of the fallback while the transition resolves:

```tsx
function App() {
  const [userId, setUserId] = useState('1');
  const [isPending, startTransition] = useTransition();

  function handleSelectUser(id: string) {
    startTransition(() => {
      setUserId(id); // If UserDetails suspends, keep showing current user
    });
  }

  return (
    <div>
      <UserPicker onSelect={handleSelectUser} />
      <div style={{ opacity: isPending ? 0.7 : 1 }}>
        <Suspense fallback={<Skeleton />}>
          <UserDetails userId={userId} />
        </Suspense>
      </div>
    </div>
  );
}
```

### Nested Suspense Boundaries

Use nested boundaries for progressive loading:

```tsx
<Suspense fallback={<PageSkeleton />}>
  <Header />
  <Suspense fallback={<ContentSkeleton />}>
    <MainContent />
  </Suspense>
  <Suspense fallback={<SidebarSkeleton />}>
    <Sidebar />
  </Suspense>
</Suspense>
```

## useOptimistic

For optimistic UI updates while waiting for server responses:

```tsx
function TodoList({ todos }: { todos: Todo[] }) {
  const [optimisticTodos, addOptimistic] = useOptimistic(
    todos,
    (state, newTodo: Todo) => [...state, { ...newTodo, pending: true }]
  );

  async function handleAdd(text: string) {
    const tempTodo = { id: crypto.randomUUID(), text, pending: true };
    addOptimistic(tempTodo); // Immediately show in UI
    await saveTodoToServer(text); // If this fails, optimistic state auto-reverts
  }

  return (
    <ul>
      {optimisticTodos.map(todo => (
        <li key={todo.id} style={{ opacity: todo.pending ? 0.6 : 1 }}>{todo.text}</li>
      ))}
    </ul>
  );
}
```

## The use Hook

`use()` can read promises and context values. Unlike other hooks, it can be called conditionally.

```tsx
function UserProfile({ userPromise }: { userPromise: Promise<User> }) {
  const user = use(userPromise); // Suspends until resolved
  return <div>{user.name}</div>;
}

// Conditional context reading
function ThemedButton({ themed }: { themed: boolean }) {
  const theme = themed ? use(ThemeContext) : 'default';
  return <button className={theme}>Click</button>;
}
```

`use()` with promises integrates with Suspense — the component suspends until the promise resolves.
