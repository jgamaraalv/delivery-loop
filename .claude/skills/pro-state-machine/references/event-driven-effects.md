# Side Effects Management — Event-Driven

**Rule**: Think "why" data changes (events), not "when" (reactive).

Modeling effects reactively — multiple `useEffect` hooks that trigger each other —
creates cascading chains, race conditions, and unpredictable state flows. Instead,
dispatch explicit events and let a **single** effect monitor the reducer's `status`
and fire the matching async operation.

```typescript
type State =
  | { status: "idle"; departure: string; arrival: string }
  | { status: "loading-airports"; departure: string; arrival: string }
  | { status: "ready"; departure: string; arrival: string; airports: Airport[] }
  | { status: "searching"; departure: string; arrival: string; airports: Airport[] }
  | { status: "results"; departure: string; arrival: string; flights: Flight[] };

type Action =
  | { type: "USER_ENTERED_DEPARTURE"; value: string }
  | { type: "USER_ENTERED_ARRIVAL"; value: string }
  | { type: "AIRPORTS_LOADED"; airports: Airport[] }
  | { type: "USER_CLICKED_SEARCH" }
  | { type: "FLIGHTS_LOADED"; flights: Flight[] };

function flightReducer(state: State, action: Action): State {
  switch (action.type) {
    case "USER_ENTERED_DEPARTURE":
      return {
        status: "loading-airports",
        departure: action.value,
        arrival: state.arrival,
      };

    case "USER_ENTERED_ARRIVAL":
      return { ...state, arrival: action.value };

    case "AIRPORTS_LOADED":
      return {
        status: "ready",
        departure: state.departure,
        arrival: state.arrival,
        airports: action.airports,
      };

    case "USER_CLICKED_SEARCH":
      if (state.status !== "ready") return state;
      return { ...state, status: "searching" };

    case "FLIGHTS_LOADED":
      if (state.status !== "searching") return state;
      return {
        status: "results",
        departure: state.departure,
        arrival: state.arrival,
        flights: action.flights,
      };

    default:
      return state;
  }
}

function FlightSearch() {
  const [state, dispatch] = useReducer(flightReducer, {
    status: "idle",
    departure: "",
    arrival: "",
  });

  // Single effect monitors state and triggers side effects based on status.
  useEffect(() => {
    if (state.status === "loading-airports") {
      fetchAirports(state.departure).then((airports) => {
        dispatch({ type: "AIRPORTS_LOADED", airports });
      });
    }

    if (state.status === "searching") {
      searchFlights(state.departure, state.arrival).then((flights) => {
        dispatch({ type: "FLIGHTS_LOADED", flights });
      });
    }
  }, [state]);

  function handleDepartureChange(value: string) {
    dispatch({ type: "USER_ENTERED_DEPARTURE", value });
  }

  function handleArrivalChange(value: string) {
    dispatch({ type: "USER_ENTERED_ARRIVAL", value });
  }

  function handleSearch() {
    dispatch({ type: "USER_CLICKED_SEARCH" });
  }
}
```

**Benefits:**
- Single source of truth for all state
- Explicit event-driven transitions
- No cascading effects
- Pure reducer is testable
- Complete action history in React DevTools

## Further reading

- [David Khourshid: Event-Driven State](https://github.com/davidkpiano/frontend-masters-state-workshop)
- [XState: Events](https://xstate.js.org/docs/guides/events.html)
- [Redux: Actions](https://redux.js.org/tutorials/fundamentals/part-3-state-actions-reducers#designing-actions)
- [React Docs: useEffect](https://react.dev/reference/react/useEffect)
