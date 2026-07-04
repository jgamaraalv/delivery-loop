# Finite State Machines (Discriminated Unions)

**Rule**: Use discriminated unions to make invalid states impossible to represent.

Never use boolean flag soup like `isLoading`, `isError`, `isSuccess` — that allows
nonsensical combinations (`isLoading && isError`). Use a single `status` field with
specific state variants, each carrying exactly the data that state needs:

```typescript
type FlightState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'error'; error: string }
  | { status: 'success'; data: FlightData };

function SearchFlights() {
  const [state, setState] = useState<FlightState>({ status: 'idle' });

  // Only 4 valid states — impossible to represent invalid combinations.
  // TypeScript enforces each state has exactly the data it needs.
  switch (state.status) {
    case 'idle':
      return <SearchForm onSearch={handleSearch} />;
    case 'loading':
      return <Spinner />;
    case 'error':
      return <Error message={state.error} />; // No assertion needed
    case 'success':
      return <Results data={state.data} />; // TypeScript knows data exists
  }
}
```

**Benefits:**
- Only valid states are representable
- TypeScript prevents invalid state access
- No manual enforcement of mutual exclusivity
- Exhaustive switch statements guarantee all cases handled

## Further reading

- [TypeScript Handbook: Discriminated Unions](https://www.typescriptlang.org/docs/handbook/2/narrowing.html#discriminated-unions)
- [Kent C. Dodds: Make Impossible States Impossible](https://kentcdodds.com/blog/make-impossible-states-impossible)
- [David Khourshid: State Workshop — FSM Patterns](https://github.com/davidkpiano/frontend-masters-state-workshop)
- [XState: States](https://xstate.js.org/docs/guides/states.html)
