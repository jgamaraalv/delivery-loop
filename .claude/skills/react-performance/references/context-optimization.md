# Context API Performance Optimization

## Table of Contents
- [How Context Triggers Re-renders](#how-context-triggers-re-renders)
- [The Mega Context Anti-pattern](#the-mega-context-anti-pattern)
- [Split by Domain](#split-by-domain)
- [Two-Context Pattern](#two-context-pattern-state-vs-dispatch)
- [Component Granularity Splitting](#component-granularity-splitting)
- [Stable Provider Values](#stable-provider-values)

## How Context Triggers Re-renders

Context is a broadcast mechanism. When a Provider's `value` changes (by reference), **every** component that calls `useContext` for that context re-renders — regardless of whether they use the specific piece of data that changed.

Components that don't consume the context are NOT affected (unless they re-render because their parent re-renders for other reasons).

## The Mega Context Anti-pattern

```tsx
// ❌ BAD: Everything in one context
interface AppContextValue {
  user: User | null;
  theme: Theme;
  sidebarOpen: boolean;
  notifications: Notification[];
  cart: CartItem[];
  // ... 15 more fields
}
```

**Problem**: Toggling the sidebar re-renders every component that reads the user, theme, cart, or anything else from this context.

## Split by Domain

```tsx
// ✅ GOOD: Separate contexts by update frequency and domain
const AuthContext = createContext<AuthState>(/* ... */);      // Rarely changes
const ThemeContext = createContext<ThemeState>(/* ... */);     // Rarely changes
const UIContext = createContext<UIState>(/* ... */);           // Changes often
const CartContext = createContext<CartState>(/* ... */);       // Changes moderately

// Each has its own Provider
function Providers({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      <ThemeProvider>
        <UIProvider>
          <CartProvider>
            {children}
          </CartProvider>
        </UIProvider>
      </ThemeProvider>
    </AuthProvider>
  );
}
```

**Guideline**: Group state that changes together and is consumed together. Separate state that changes at different frequencies.

## Two-Context Pattern: State vs Dispatch

The most impactful optimization. Separate read-only state from dispatch/actions:

```tsx
interface TodoState {
  todos: Todo[];
  filter: Filter;
}

type TodoAction =
  | { type: 'ADD'; payload: string }
  | { type: 'TOGGLE'; payload: string }
  | { type: 'SET_FILTER'; payload: Filter };

const TodoStateContext = createContext<TodoState>(initialState);
const TodoDispatchContext = createContext<Dispatch<TodoAction>>(() => {});

function TodoProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(todoReducer, initialState);

  return (
    <TodoDispatchContext.Provider value={dispatch}>
      {/* dispatch is stable — never triggers consumer re-renders */}
      <TodoStateContext.Provider value={state}>
        {children}
      </TodoStateContext.Provider>
    </TodoDispatchContext.Provider>
  );
}

// Custom hooks for clean consumption
function useTodoState() {
  return useContext(TodoStateContext);
}

function useTodoDispatch() {
  return useContext(TodoDispatchContext);
}
```

**Why this works**: `dispatch` from `useReducer` has a stable identity — it never changes. Components that only dispatch actions (buttons, forms) never re-render when state changes.

```tsx
// This component NEVER re-renders on state changes
function AddTodoButton() {
  const dispatch = useTodoDispatch(); // stable reference
  return <button onClick={() => dispatch({ type: 'ADD', payload: 'New' })}>Add</button>;
}

// This component re-renders only when todos state changes
function TodoList() {
  const { todos } = useTodoState();
  return <ul>{todos.map(t => <li key={t.id}>{t.text}</li>)}</ul>;
}
```

## Component Granularity Splitting

Extract context-consuming parts into small, focused components:

```tsx
// ❌ BAD: Large component consumes context — entire thing re-renders
function Dashboard() {
  const { user } = useContext(AuthContext); // Re-renders entire Dashboard
  return (
    <div>
      <h1>Welcome, {user.name}</h1>
      <ExpensiveChart />      {/* Re-renders unnecessarily */}
      <ExpensiveTable />      {/* Re-renders unnecessarily */}
      <ExpensiveAnalytics />  {/* Re-renders unnecessarily */}
    </div>
  );
}

// ✅ GOOD: Only the greeting consumes context
function Dashboard() {
  return (
    <div>
      <WelcomeGreeting />     {/* Small, consumes context */}
      <ExpensiveChart />      {/* Not affected by auth changes */}
      <ExpensiveTable />
      <ExpensiveAnalytics />
    </div>
  );
}

function WelcomeGreeting() {
  const { user } = useContext(AuthContext);
  return <h1>Welcome, {user.name}</h1>;
}
```

## Stable Provider Values

Always memoize provider values to prevent unnecessary consumer re-renders:

```tsx
// ❌ BAD: New object on every render of Provider
function ThemeProvider({ children }) {
  const [theme, setTheme] = useState('light');
  return (
    <ThemeContext.Provider value={{ theme, setTheme }}>
      {/* New object reference every render → all consumers re-render */}
      {children}
    </ThemeContext.Provider>
  );
}

// ✅ GOOD: Memoized value
function ThemeProvider({ children }) {
  const [theme, setTheme] = useState('light');
  const value = useMemo(() => ({ theme, setTheme }), [theme]);
  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
}
```

**Even better**: Use the two-context pattern so `setTheme` is in a separate stable context.
