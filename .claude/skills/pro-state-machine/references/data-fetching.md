# Data Fetching with Specialized Libraries

**Rule**: Use TanStack Query or SWR instead of manual `useEffect` + `useState`.

Manual fetching requires 20+ lines of boilerplate per query, manual race-condition
handling, and gives you no caching or retry logic. A dedicated library handles all
of that for you.

**When to use which:**
- **TanStack Query**: Complex apps with mutations and optimistic updates
- **SWR**: Simpler apps with primarily GET requests
- **Manual**: Simple one-off fetches (rare)

> For the repo's full React Query conventions, see the `react-query` skill — this file is the state-machine-focused summary.

## Queries

```typescript
import { useQuery } from '@tanstack/react-query';

function FlightResults({ searchParams }: Props) {
  const { data, isLoading, error } = useQuery({
    queryKey: ['flights', searchParams],
    queryFn: () => fetchFlights(searchParams),
    staleTime: 5 * 60 * 1000, // Cache for 5 minutes
    retry: 2, // Retry failed requests twice
    refetchOnWindowFocus: false
  });

  if (isLoading) return <Spinner />;
  if (error) return <Error message={error.message} />;
  if (!data) return null;

  return <FlightList flights={data} />;
}

async function fetchFlights(params: SearchParams): Promise<Flight[]> {
  const response = await fetch(`/api/flights?${new URLSearchParams(params)}`);
  if (!response.ok) throw new Error('Failed to fetch flights');
  return response.json();
}
```

**Benefits:**
- 5 lines instead of 20+
- Automatic race-condition handling
- Built-in caching with configurable staleness
- Automatic retry with exponential backoff
- Request deduplication across components

## Mutations with Optimistic Updates

```typescript
import { useMutation, useQueryClient } from '@tanstack/react-query';

function BookFlight() {
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: bookFlight,
    onMutate: async (newBooking) => {
      // Cancel outgoing refetches
      await queryClient.cancelQueries({ queryKey: ['bookings'] });

      // Snapshot current value
      const previous = queryClient.getQueryData(['bookings']);

      // Optimistically update UI
      queryClient.setQueryData(['bookings'], (old: Booking[]) => [...old, newBooking]);

      return { previous };
    },
    onError: (err, newBooking, context) => {
      // Rollback on error
      queryClient.setQueryData(['bookings'], context?.previous);
    },
    onSettled: () => {
      // Refetch after mutation
      queryClient.invalidateQueries({ queryKey: ['bookings'] });
    }
  });

  return (
    <button onClick={() => mutation.mutate(booking)}>
      {mutation.isPending ? 'Booking...' : 'Book Flight'}
    </button>
  );
}
```

## Further reading

- [TanStack Query Docs](https://tanstack.com/query/latest)
- [TanStack Query: React Integration](https://tanstack.com/query/latest/docs/react/overview)
- [SWR Documentation](https://swr.vercel.app/)
- [TanStack Query vs SWR Comparison](https://tanstack.com/query/latest/docs/react/comparison)
