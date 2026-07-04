# Profiling & Debugging React Performance

## Table of Contents
- [Systematic Debugging Workflow](#systematic-debugging-workflow)
- [React DevTools Profiler](#react-devtools-profiler)
- [React Profiler API](#react-profiler-api)
- [Chrome Performance Tab](#chrome-performance-tab)
- [Core Web Vitals Measurement](#core-web-vitals-measurement)
- [Common Bottleneck Patterns](#common-bottleneck-patterns)

## Systematic Debugging Workflow

1. **Reproduce** — Document exact steps, browser, device, network conditions
2. **Measure baseline** — Get numbers before changing anything
3. **Profile** — React DevTools Profiler for component issues; Chrome Performance tab for runtime
4. **Hypothesize** — Form a specific theory about the cause
5. **Isolate** — Test hypothesis with minimal changes
6. **Fix** — Apply the minimal fix needed
7. **Verify** — Measure improvement under identical conditions

**Critical**: Never measure development builds. React dev mode includes extra checks that make profiling meaningless.

## React DevTools Profiler

### Setup for Production Profiling

```js
// webpack.config.js — enable profiling in production
module.exports = {
  resolve: {
    alias: {
      'react-dom$': 'react-dom/profiling',
      'scheduler/tracing': 'scheduler/tracing-profiling',
    },
  },
};
```

### Reading the Flame Graph

1. Open React DevTools → Profiler tab
2. Click Record, perform the interaction, click Stop
3. **Flame graph view**: Shows component render tree. Gray = didn't render. Colored = rendered (color indicates duration)
4. **Ranked view**: Components sorted by render duration — start investigating from the top
5. **"Why did this render?"**: Enable in Profiler settings. Shows whether render was caused by state change, parent re-render, or context change

### Key Questions to Answer

- Which components rendered? (Look for gray vs colored)
- Why did they render? (State? Parent? Context? Props?)
- How long did each render take? (actualDuration vs baseDuration)
- Was the render necessary? (Did the output actually change?)

## React Profiler API

Programmatic profiling for automated measurement:

```tsx
import { Profiler, ProfilerOnRenderCallback } from 'react';

const onRender: ProfilerOnRenderCallback = (
  id,             // Profiler tree id
  phase,          // "mount" or "update"
  actualDuration, // Time spent rendering this commit
  baseDuration,   // Estimated time without memoization
  startTime,
  commitTime,
) => {
  // Log to analytics or console
  if (actualDuration > 16) {  // Longer than one frame at 60fps
    console.warn(`Slow render: ${id} took ${actualDuration.toFixed(2)}ms (${phase})`);
  }
};

function App() {
  return (
    <Profiler id="SuspectArea" onRender={onRender}>
      <SuspectComponent />
    </Profiler>
  );
}
```

**Key metric**: `actualDuration` vs `baseDuration`. If actual is much less than base, memoization is working. If they're similar, memoization has no effect or isn't applied.

## Chrome Performance Tab

For runtime-level analysis beyond React components:

1. Open DevTools → Performance
2. Enable CPU throttling (4x-6x slowdown) to simulate real devices
3. Record the interaction
4. Analyze the flame chart

### What to Look For

- **Long tasks** (>50ms) — Red corner indicator. These block the main thread
- **Layout thrashing** — Repeated purple "Layout" blocks indicate forced synchronous layout
- **Excessive paint** — Green blocks indicate visual updates. Too many = unnecessary re-renders reaching the DOM
- **JavaScript bottlenecks** — Yellow blocks. Zoom into the Bottom-Up tab to find expensive functions

### Performance.measure API

```tsx
function handleClick() {
  performance.mark('filter-start');
  const results = filterLargeDataset(query);
  performance.mark('filter-end');
  performance.measure('Filter Duration', 'filter-start', 'filter-end');

  const measure = performance.getEntriesByName('Filter Duration')[0];
  console.log(`Filter took ${measure.duration.toFixed(2)}ms`);
}
```

## Core Web Vitals Measurement

```tsx
import { onLCP, onINP, onCLS } from 'web-vitals';

onLCP(metric => {
  console.log('LCP:', metric.value, 'ms');
  // Send to analytics
});

onINP(metric => {
  console.log('INP:', metric.value, 'ms');
  // target: < 200ms
});

onCLS(metric => {
  console.log('CLS:', metric.value);
  // target: < 0.1
});
```

### LCP Optimization Checklist
- Server-side render critical content
- Preload hero images with `<link rel="preload">`
- Use modern image formats (WebP, AVIF)
- Reduce JavaScript blocking render

### INP Optimization Checklist
- Break long tasks with `startTransition` or `setTimeout`
- Memoize expensive computations
- Debounce/throttle user input handlers
- Move heavy computation to Web Workers

### CLS Optimization Checklist
- Set explicit `width`/`height` on images and videos
- Reserve space for async content (skeleton loaders)
- Use `font-display: swap` with metrically similar fallback fonts
- Avoid injecting content above existing content

## Common Bottleneck Patterns

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| Entire app re-renders on typing | State too high in tree | Colocate state |
| List re-renders on unrelated state change | Missing memoization | `React.memo` + stable props |
| Slow initial load | Large bundle | Code split, lazy load |
| Janky scrolling in long lists | Rendering all items | Virtualization (react-window, tanstack-virtual) |
| Input feels laggy | Expensive computation on each keystroke | `useTransition` or `useDeferredValue` |
| Flash of empty content | Layout shift from async data | Skeleton screens, reserved dimensions |
| Memory grows over time | Event listener / subscription leaks | Cleanup in `useEffect` return |
