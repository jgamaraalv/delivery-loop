# Avoid Redundant State

**Rule**: Don't store derived values. Calculate them during render instead.

**When to apply**: Lists need filtering, totals/counts, computed values, formatted strings.

**Anti-pattern**: Using `useState` + `useEffect` to sync derived data creates synchronization bugs and extra re-renders.

**Solution**: Calculate during render or use `useMemo` if expensive. If you have an `items` array, don't store `totalCount` separately — compute it when needed.

```typescript
function TripPlanner() {
  const [tripItems, setTripItems] = useState<TripItem[]>([
    { id: 1, name: 'Hotel', cost: 200 },
    { id: 2, name: 'Flight', cost: 300 }
  ]);

  // Derived value calculated during render
  const totalCost = tripItems.reduce((sum, item) => sum + item.cost, 0);

  return <div><p>Total: ${totalCost}</p></div>;
}
```

**Benefits:**
- Always in sync, no lag
- Single source of truth
- No extra re-renders

## Further reading

- [React Docs: Choosing the State Structure — Avoid Redundant State](https://react.dev/learn/choosing-the-state-structure#avoid-redundant-state)
- [Kent C. Dodds: Don't Sync State. Derive It!](https://kentcdodds.com/blog/dont-sync-state-derive-it)
