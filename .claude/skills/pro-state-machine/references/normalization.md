# Data Normalization

**Rule**: Store entities in flat maps by ID instead of deeply nested arrays.

Deeply nested data requires O(n×m) traversals to update, causes excessive re-renders,
and makes update logic complex. Flat entity maps with ID references give O(1) lookups
and updates.

## Incorrect (deeply nested — every update traverses the whole tree)

```typescript
type State = {
  destinations: Array<{
    id: string;
    name: string;
    todos: Array<{
      id: string;
      text: string;
      completed: boolean;
    }>;
  }>;
};

case "TOGGLE_TODO": {
  return {
    ...state,
    destinations: state.destinations.map((dest) => ({
      ...dest,
      todos: dest.todos.map((todo) =>
        todo.id === action.todoId
          ? { ...todo, completed: !todo.completed }
          : todo,
      ),
    })),
  };
}
```

## Correct (flat maps + ID references)

```typescript
type State = {
  destinations: Record<string, { id: string; name: string }>;
  todos: Record<
    string,
    {
      id: string;
      text: string;
      completed: boolean;
      destinationId: string;
    }
  >;
  destinationIds: string[];
};

// O(1) lookup and update
case "TOGGLE_TODO": {
  const todo = state.todos[action.todoId];
  if (!todo) return state;

  return {
    ...state,
    todos: {
      ...state.todos,
      [action.todoId]: {
        ...todo,
        completed: !todo.completed,
      },
    },
  };
}

case "DELETE_TODO": {
  const { [action.todoId]: removed, ...remainingTodos } = state.todos;

  return {
    ...state,
    todos: remainingTodos,
  };
}

// Use selectors to reconstruct relationships for components
function getTodosForDestination(state: State, destinationId: string) {
  return Object.values(state.todos).filter(
    todo => todo.destinationId === destinationId
  );
}
```

**Benefits:**
- O(1) lookups and updates
- Minimal re-renders
- Simple update logic
- Scales well with data size

## Further reading

- [Redux: Normalizing State Shape](https://redux.js.org/usage/structuring-reducers/normalizing-state-shape)
- [normalizr Library](https://github.com/paularmstrong/normalizr)
- [Redux Toolkit: Entity Adapters](https://redux-toolkit.js.org/api/createEntityAdapter)
