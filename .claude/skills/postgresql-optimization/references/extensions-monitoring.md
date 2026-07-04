# PostgreSQL Extensions, Monitoring & Maintenance

The extension ecosystem, plus the observability queries (sizes, index usage, connections, memory) and routine maintenance that keep an instance healthy.

## Useful Extensions

```sql
-- Enable commonly used extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";    -- UUID generation
CREATE EXTENSION IF NOT EXISTS "pgcrypto";     -- Cryptographic functions
CREATE EXTENSION IF NOT EXISTS "unaccent";     -- Remove accents from text
CREATE EXTENSION IF NOT EXISTS "pg_trgm";      -- Trigram matching
CREATE EXTENSION IF NOT EXISTS "btree_gin";    -- GIN indexes for btree types

-- Using extensions
SELECT uuid_generate_v4();                     -- Generate UUIDs
SELECT crypt('password', gen_salt('bf'));      -- Hash passwords
SELECT similarity('postgresql', 'postgersql'); -- Fuzzy matching
```

`pg_trgm` plus a GIN index is the standard answer to "make `LIKE '%term%'` fast"; `pg_stat_statements` (below) should be on in every environment you care about.

## Query Performance Monitoring

```sql
-- Identify slow queries
SELECT query, calls, total_time, mean_time, rows
FROM pg_stat_statements
ORDER BY total_time DESC
LIMIT 10;

-- Index usage statistics — unused indexes
SELECT schemaname, tablename, indexname, idx_scan, idx_tup_read, idx_tup_fetch
FROM pg_stat_user_indexes
WHERE idx_scan = 0;
```

## Size & Growth

```sql
-- Database size and growth
SELECT pg_size_pretty(pg_database_size(current_database())) as db_size;

-- Table and index sizes
SELECT schemaname, tablename,
       pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
FROM pg_tables
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
```

## Connection & Memory Management

```sql
-- Check connection usage
SELECT count(*) as connections, state
FROM pg_stat_activity
GROUP BY state;

-- Monitor memory usage
SELECT name, setting, unit
FROM pg_settings
WHERE name IN ('shared_buffers', 'work_mem', 'maintenance_work_mem');
```

Use connection pooling (pgbouncer) for high-concurrency applications — PostgreSQL connections are processes, not threads, and each one costs real memory.

## Routine Maintenance

- **VACUUM and ANALYZE** — regular maintenance for performance; keep query-planner statistics current.
- **Index maintenance** — monitor and rebuild fragmented/bloated indexes; drop the unused ones surfaced above.
- **Configure `postgresql.conf` for the workload** — OLTP and OLAP want very different memory and planner settings.
- **Partition large tables** — PostgreSQL 10+ declarative partitioning, with a partition key that matches the dominant query filter.
- **Log analysis** — review PostgreSQL logs regularly; set `log_min_duration_statement` to capture slow queries.
