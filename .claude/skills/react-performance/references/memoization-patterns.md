# Memoization Patterns

## Table of Contents
- [React.memo](#reactmemo)
- [useMemo](#usememo)
- [useCallback](#usecallback)
- [The Memoization Chain](#the-memoization-chain)
- [Anti-patterns](#anti-patterns)

## React.memo

A higher-order component that skips re-rendering when props are shallow-equal (`Object.is` on each key).

```tsx
const ExpensiveList = React.memo(function ExpensiveList({ items, onSelect }: Props) {
  return (
    <ul>
      {items.map(item => (
        <li key={item.id} onClick={() => onSelect(item.id)}>{item.name}</li>
      ))}
    </ul>
  );
});
```

**Justification**: Use when React Profiler shows a component re-rendering frequently because its parent re-rendered, but its own props haven't changed. Most effective on expensive-to-render components.

**Contraindication**: Don't wrap simple components or components whose props change on almost every render. The prop comparison cost can exceed the render cost.

### Custom Comparison

```tsx
const Chart = React.memo(
  function Chart({ data, config }: Props) { /* ... */ },
  (prevProps, nextProps) => {
    // Return true to SKIP re-render
    return prevProps.data.length === nextProps.data.length
      && prevProps.config.type === nextProps.config.type;
  }
);
```

Use custom comparison sparingly — it's easy to introduce bugs by accidentally skipping needed renders.

## useMemo

Caches the return value of a function. Re-runs only when dependencies change.

### Pattern 1: Expensive Computation

```tsx
function DataAnalyzer({ dataset }: { dataset: number[] }) {
  const statistics = useMemo(() => {
    const sorted = [...dataset].sort((a, b) => a - b);
    const mean = dataset.reduce((sum, n) => sum + n, 0) / dataset.length;
    const median = sorted[Math.floor(sorted.length / 2)];
    return { mean, median };
  }, [dataset]);

  return <StatsDisplay stats={statistics} />;
}
```

### Pattern 2: Referential Stability for Memoized Children

```tsx
function Parent({ users, filters }: Props) {
  // Without useMemo, new array reference on every render breaks React.memo on UserList
  const filteredUsers = useMemo(
    () => users.filter(u => u.active && u.role === filters.role),
    [users, filters.role]
  );

  return <MemoizedUserList users={filteredUsers} />;
}
```

### Pattern 3: Stable Context Values

```tsx
function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [theme, setTheme] = useState<Theme>('light');

  // Without useMemo, every render creates a new object → all consumers re-render
  const value = useMemo(() => ({ user, theme }), [user, theme]);

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}
```

**Contraindication**: Don't wrap simple calculations (`a + b`, string concatenation) or objects not passed to memoized children.

## useCallback

Caches a function definition. Syntactic sugar: `useCallback(fn, deps)` ≡ `useMemo(() => fn, deps)`.

### Pattern: Stable Callback for Memoized Child

```tsx
function TodoApp() {
  const [todos, setTodos] = useState<Todo[]>([]);

  // Without useCallback: new function on every render → MemoizedTodoItem re-renders
  const handleToggle = useCallback((id: string) => {
    setTodos(prev => prev.map(t => t.id === id ? { ...t, done: !t.done } : t));
  }, []); // Empty deps because we use functional setState

  return todos.map(todo => (
    <MemoizedTodoItem key={todo.id} todo={todo} onToggle={handleToggle} />
  ));
}
```

**Key insight**: Use functional `setState` (`prev => ...`) to avoid adding state to callback dependencies. This keeps the callback identity stable.

**Contraindication**: Don't use for functions not passed to memoized children or dependency arrays. Adds complexity and memory overhead for no benefit.

## The Memoization Chain

Memoization must be complete to work. A single break in the chain defeats everything:

```tsx
// BROKEN CHAIN — useMemo on data but new callback reference breaks React.memo
function Parent() {
  const data = useMemo(() => expensiveComputation(), [input]);
  const handleClick = () => doSomething(); // ❌ New reference every render!
  return <MemoizedChild data={data} onClick={handleClick} />;
}

// COMPLETE CHAIN — all props are stable
function Parent() {
  const data = useMemo(() => expensiveComputation(), [input]);
  const handleClick = useCallback(() => doSomething(), []); // ✅
  return <MemoizedChild data={data} onClick={handleClick} />;
}
```

## Anti-patterns

### Over-memoization

```tsx
// ❌ Pointless: Child is not wrapped in React.memo
function Parent() {
  const value = useMemo(() => ({ a: 1 }), []);
  return <Child data={value} />; // Child re-renders anyway when Parent re-renders
}

// ❌ Pointless: Memoizing a primitive
const count = useMemo(() => items.length, [items]);
// items.length is O(1) — the comparison is more expensive than the computation

// ❌ Pointless: Dependencies change every render
const filtered = useMemo(
  () => items.filter(predicate),
  [items, predicate] // If predicate is recreated each render, useMemo never caches
);
```

### Wrong Dependency Granularity

```tsx
// ❌ Too broad: re-runs when ANY user field changes
const greeting = useMemo(() => `Hello, ${user.name}`, [user]);

// ✅ Precise: only re-runs when name changes
const greeting = useMemo(() => `Hello, ${user.name}`, [user.name]);
```
