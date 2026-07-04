# Error Handling Patterns

Handle errors in two complementary places: a global default on the `QueryClient`
for cross-cutting behavior (logging, toasts), and error boundaries for render-time
recovery with a retry affordance.

## Global Error Handler

Set default `onError` handlers once so every query/mutation gets baseline error behavior without repetition:

```typescript
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      onError: (error: Error) => {
        console.error("Query error:", error);
      },
    },
    mutations: {
      onError: (error: Error) => {
        toast.error(error.message);
      },
    },
  },
});
```

## Error Boundaries

`QueryErrorResetBoundary` wires the cache's reset into an error boundary so "Try
again" actually refetches the failed query:

```typescript
import { QueryErrorResetBoundary } from 'react-query';
import { ErrorBoundary } from 'react-error-boundary';

function App() {
  return (
    <QueryErrorResetBoundary>
      {({ reset }) => (
        <ErrorBoundary
          onReset={reset}
          fallbackRender={({ error, resetErrorBoundary }) => (
            <div>
              <p>Something went wrong: {error.message}</p>
              <button onClick={resetErrorBoundary}>Try again</button>
            </div>
          )}
        >
          <UserProfile />
        </ErrorBoundary>
      )}
    </QueryErrorResetBoundary>
  );
}
```
