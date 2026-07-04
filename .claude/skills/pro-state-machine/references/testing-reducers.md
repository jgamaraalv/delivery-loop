# Testing Pure Reducer Functions

**Rule**: Test reducers directly as pure functions — no rendering, no mocks, no timing.

Because a reducer is `(state, action) => newState`, you can assert transitions and
invariants (e.g. "cannot start a search from the error state") with plain input/output
checks. This is the payoff of keeping transitions pure and separate from side effects.

```typescript
import { describe, it, expect } from "vitest";
import { bookingReducer, type State, type Action } from "./bookingReducer";

describe("bookingReducer", () => {
  const initialState: State = {
    status: "idle",
    departure: "",
    arrival: "",
    date: "",
  };

  describe("USER_ENTERED_DEPARTURE", () => {
    it("updates departure field", () => {
      const action: Action = { type: "USER_ENTERED_DEPARTURE", value: "LAX" };
      const nextState = bookingReducer(initialState, action);

      expect(nextState.departure).toBe("LAX");
      expect(nextState.status).toBe("idle");
    });

    it("preserves other form fields", () => {
      const state: State = { ...initialState, arrival: "JFK", date: "2026-03-01" };
      const action: Action = { type: "USER_ENTERED_DEPARTURE", value: "LAX" };
      const nextState = bookingReducer(state, action);

      expect(nextState.arrival).toBe("JFK");
      expect(nextState.date).toBe("2026-03-01");
    });
  });

  describe("SEARCH_STARTED", () => {
    it("transitions from idle to loading", () => {
      const state: State = {
        status: "idle",
        departure: "LAX",
        arrival: "JFK",
        date: "2026-03-01",
      };
      const nextState = bookingReducer(state, { type: "SEARCH_STARTED" });

      expect(nextState.status).toBe("loading");
      expect(nextState.departure).toBe("LAX");
    });

    it("cannot start search from error state", () => {
      const state: State = {
        status: "error",
        departure: "LAX",
        arrival: "JFK",
        date: "2026-03-01",
        error: "Network error",
      };
      const nextState = bookingReducer(state, { type: "SEARCH_STARTED" });

      expect(nextState.status).toBe("error");
      expect(nextState).toEqual(state); // No changes
    });
  });

  describe("state transitions", () => {
    it("idle → loading → success", () => {
      let state: State = {
        status: "idle",
        departure: "",
        arrival: "",
        date: "",
      };

      state = bookingReducer(state, { type: "SEARCH_STARTED" });
      expect(state.status).toBe("loading");

      const mockFlights = [
        { id: "1", name: "Flight 123", price: 299 },
        { id: "2", name: "Flight 456", price: 349 },
      ];

      state = bookingReducer(state, { type: "SEARCH_SUCCESS", results: mockFlights });

      expect(state.status).toBe("success");
      expect(state.results).toEqual(mockFlights);
    });
  });
});
```

**Benefits:**
- Fast: no rendering
- Reliable: no timing issues
- Clear: tests document business logic
- Maintainable: UI changes don't break tests

## Further reading

- [Vitest Documentation](https://vitest.dev/)
- [Kent C. Dodds: Write Tests](https://kentcdodds.com/blog/write-tests)
- [Redux: Writing Tests](https://redux.js.org/usage/writing-tests)
- [React Testing Library Docs](https://testing-library.com/docs/react-testing-library/intro/)
