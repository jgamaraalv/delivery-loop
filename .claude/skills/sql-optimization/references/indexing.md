# Index Strategy

Designing indexes that match real query shapes — column order, covering, partial — without over-indexing into slow writes.

## Composite Index Design

```sql
-- ❌ BAD: Poor indexing strategy
CREATE INDEX idx_user_data ON users(email, first_name, last_name, created_at);

-- ✅ GOOD: Optimized composite indexing
-- For queries filtering by email first, then sorting by created_at
CREATE INDEX idx_users_email_created ON users(email, created_at);

-- For full-text name searches
CREATE INDEX idx_users_name ON users(last_name, first_name);

-- For user status queries
CREATE INDEX idx_users_status_created ON users(status, created_at)
WHERE status IS NOT NULL;
```

Column order rules a composite index: equality filters first, then range/sort columns. One wide kitchen-sink index rarely serves any query well — design each index from an actual query's shape.

## Covering Indexes

```sql
-- ✅ GOOD: Covering index design
CREATE INDEX idx_orders_covering
ON orders(customer_id, created_at)
INCLUDE (total_amount, status);  -- SQL Server / PostgreSQL 11+ syntax
-- Or: CREATE INDEX idx_orders_covering ON orders(customer_id, created_at, total_amount, status); -- Other databases
```

When the index contains every column the query touches, the engine skips the table lookup entirely (index-only scan).

## Partial Indexes

```sql
-- ✅ GOOD: Partial indexes for specific conditions
CREATE INDEX idx_orders_active
ON orders(created_at)
WHERE status IN ('pending', 'processing');
```

A partial index over the hot 2% of rows is smaller, faster, and cheaper to maintain than indexing the whole table (PostgreSQL and SQL Server filtered indexes; MySQL does not support them).

## Index Design Principles

- Create indexes for the columns queries actually filter, join, and sort on — derived from the workload, not the schema.
- Avoid over-indexing: every index taxes INSERT/UPDATE/DELETE. Drop unused ones (see `monitoring.md`).
- Prefer one good composite index over several single-column indexes the optimizer must merge.
- Expression indexes (e.g. `LOWER(email)`) rescue queries that must apply a function to a column.
