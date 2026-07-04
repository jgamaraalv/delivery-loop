# BullMQ Review Checklist

What to flag when writing or reviewing queue/worker code, by severity. Each item names the failure mode it prevents.

## ERROR — will break in production

- **Redis connection missing `maxRetriesPerRequest: null`** — a queue/worker created without it will stop processing on a Redis connection blip instead of reconnecting.

## WARNING — reliability/observability gaps

- **No `stalled` event handler** — stalled jobs signal a crashed worker; without a handler the crash is invisible.
- **No `failed` event handler** — failed jobs must be logged/alerted, not swallowed.
- **No graceful shutdown** — a worker file without SIGTERM/SIGINT handling orphans in-flight jobs on every deploy.
- **Large inline data in the payload** — pass IDs, not full objects; large payloads bloat Redis memory.
- **Retry without backoff** — `attempts > 1` with no backoff strategy retries instantly and stampedes a struggling downstream (use exponential).
- **Repeatable job without explicit timezone** — falls back to server local time and drifts with DST.

## INFO — worth a second look

- **`await queue.add(...)` in a request handler** — prefer fire-and-forget so the response isn't blocked on Redis.
- **Job without a timeout** — a stuck job runs forever; set an explicit timeout.
- **High worker concurrency** — confirm downstream capacity (DB connections, API rate limits) before raising it; start conservative.
