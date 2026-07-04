# Reducer Patterns

**Rule**: Combine related state variables into a single reducer for atomic updates.

Use `useReducer` when you have:
- **3+ related state variables** that change together
- **Complex state transitions** with many possible actions
- **Need for consistency** (no intermediate invalid states)
- **Desire for testability** (pure reducer functions)

Keep using `useState` for simple independent values (a toggle, a single input field).
Combine the reducer with the Context API for feature-level shared state.

```typescript
type State =
  | { status: "idle"; from: string; to: string; date: string }
  | { status: "loading"; from: string; to: string; date: string }
  | { status: "success"; from: string; to: string; date: string; results: Flight[] }
  | { status: "error"; from: string; to: string; date: string; error: string };

type Action =
  | { type: "UPDATE_FIELD"; field: "from" | "to" | "date"; value: string }
  | { type: "SEARCH_STARTED" }
  | { type: "SEARCH_SUCCESS"; results: Flight[] }
  | { type: "SEARCH_ERROR"; error: string };

function bookingReducer(state: State, action: Action): State {
  switch (action.type) {
    case "UPDATE_FIELD":
      return { ...state, [action.field]: action.value };

    case "SEARCH_STARTED":
      return { ...state, status: "loading" };

    case "SEARCH_SUCCESS":
      return {
        status: "success",
        from: state.from,
        to: state.to,
        date: state.date,
        results: action.results,
      };

    case "SEARCH_ERROR":
      return {
        status: "error",
        from: state.from,
        to: state.to,
        date: state.date,
        error: action.error,
      };

    default:
      return state;
  }
}

function BookingForm() {
  const [state, dispatch] = useReducer(bookingReducer, {
    status: "idle",
    from: "",
    to: "",
    date: "",
  });

  async function handleSearch() {
    dispatch({ type: "SEARCH_STARTED" });

    try {
      const data = await searchFlights({
        from: state.from,
        to: state.to,
        date: state.date,
      });
      dispatch({ type: "SEARCH_SUCCESS", results: data });
    } catch (err) {
      dispatch({ type: "SEARCH_ERROR", error: err.message });
    }
  }

  // Single atomic update per action — all related state changes happen together.
}
```

## Further reading

- [React Docs: useReducer](https://react.dev/reference/react/useReducer)
- [React Docs: Choosing the State Structure](https://react.dev/learn/choosing-the-state-structure)
- [Redux: Designing Reducers / Actions](https://redux.js.org/tutorials/fundamentals/part-3-state-actions-reducers#designing-actions)
- [XState: State Machines with React](https://xstate.js.org/docs/recipes/react.html)
