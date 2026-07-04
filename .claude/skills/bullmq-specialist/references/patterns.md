# BullMQ Patterns

Production-ready shapes to adapt — connection config, scheduling, flows, shutdown, and monitoring.

## Basic Queue Setup

Starting point for any new queue. The `maxRetriesPerRequest: null` is mandatory — without it workers stop on a Redis blip.

```ts
import { Queue, Worker, QueueEvents } from 'bullmq';
import IORedis from 'ioredis';

// Shared connection for all queues
const connection = new IORedis(process.env.REDIS_URL, {
  maxRetriesPerRequest: null,  // Required for BullMQ
  enableReadyCheck: false,
});

// Create queue with sensible defaults
const emailQueue = new Queue('emails', {
  connection,
  defaultJobOptions: {
    attempts: 3,
    backoff: { type: 'exponential', delay: 1000 },
    removeOnComplete: { count: 1000 },
    removeOnFail: { count: 5000 },
  },
});

// Worker with concurrency limit + rate limiter
const worker = new Worker('emails', async (job) => {
  await sendEmail(job.data);
}, {
  connection,
  concurrency: 5,
  limiter: { max: 100, duration: 60000 },  // 100 jobs per minute
});

worker.on('failed', (job, err) => {
  console.error(`Job ${job?.id} failed:`, err);
});
```

## Delayed and Scheduled Jobs

For future tasks, reminders, or recurring work. Always pin a timezone on repeatable jobs or they drift with DST.

```ts
// Delayed job — runs once after a delay
await queue.add('reminder', { userId: 123 }, {
  delay: 24 * 60 * 60 * 1000,  // 24 hours
});

// Repeatable job — runs on a cron schedule
await queue.add('daily-digest', { type: 'summary' }, {
  repeat: { pattern: '0 9 * * *', tz: 'America/New_York' },
});

// Remove a repeatable job (must match pattern + tz)
await queue.removeRepeatable('daily-digest', {
  pattern: '0 9 * * *', tz: 'America/New_York',
});
```

## Job Flows and Dependencies

When a parent job must wait for children to finish first (multi-step processing).

```ts
import { FlowProducer } from 'bullmq';

const flowProducer = new FlowProducer({ connection });

await flowProducer.add({
  name: 'process-order',
  queueName: 'orders',
  data: { orderId: 123 },
  children: [
    { name: 'validate-inventory', queueName: 'inventory', data: { orderId: 123 } },
    { name: 'charge-payment',      queueName: 'payments',  data: { orderId: 123 } },
    { name: 'notify-warehouse',    queueName: 'notifications', data: { orderId: 123 } },
  ],
});
```

## Graceful Shutdown

Handle SIGTERM/SIGINT so a deploy doesn't orphan in-flight jobs.

```ts
const shutdown = async () => {
  await worker.pause();   // stop accepting new jobs
  await worker.close();   // wait for current jobs (with timeout)
  await queue.close();    // close queue connection
  process.exit(0);
};

process.on('SIGTERM', shutdown);
process.on('SIGINT', shutdown);
```

## Bull Board Dashboard

Visual monitoring of queue status and job states.

```ts
import { createBullBoard } from '@bull-board/api';
import { BullMQAdapter } from '@bull-board/api/bullMQAdapter';
import { ExpressAdapter } from '@bull-board/express';

const serverAdapter = new ExpressAdapter();
serverAdapter.setBasePath('/admin/queues');

createBullBoard({
  queues: [new BullMQAdapter(emailQueue), new BullMQAdapter(orderQueue)],
  serverAdapter,
});

app.use('/admin/queues', serverAdapter.getRouter());
```
