# Functions, Triggers & Extensions Review

What to flag in PL/pgSQL functions, trigger wiring, and extension usage.

## Function and Trigger Issues

```sql
-- ❌ BAD: Trigger fires on every UPDATE, even no-op ones
CREATE OR REPLACE FUNCTION update_modified_time()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_modified_time_trigger
    BEFORE UPDATE ON table_name
    FOR EACH ROW
    EXECUTE FUNCTION update_modified_time();

-- ✅ GOOD: Trigger fires only when a row actually changed
CREATE TRIGGER update_modified_time_trigger
    BEFORE UPDATE ON table_name
    FOR EACH ROW
    WHEN (OLD.* IS DISTINCT FROM NEW.*)
    EXECUTE FUNCTION update_modified_time();
```

Review triggers for: a `WHEN` clause limiting when they fire, `TIMESTAMPTZ` columns behind any `NOW()`/`CURRENT_TIMESTAMP` assignment, error handling in the function body, and row-by-row work that should be a set-based statement.

## Extension Usage

```sql
-- ✅ Check if extension exists before creating
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ✅ Use extensions appropriately
-- UUID generation
SELECT uuid_generate_v4();

-- Password hashing
SELECT crypt('password', gen_salt('bf'));

-- Fuzzy text matching
SELECT word_similarity('postgres', 'postgre');
```

Flag hand-rolled implementations of problems an extension already solves (UUIDs, crypto, fuzzy matching), and `CREATE EXTENSION` without `IF NOT EXISTS` in migrations.
