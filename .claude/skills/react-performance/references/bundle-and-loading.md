# Bundle Performance & Loading Optimization

## Table of Contents
- [Code Splitting](#code-splitting)
- [Lazy Loading Patterns](#lazy-loading-patterns)
- [Tree Shaking](#tree-shaking)
- [Bundle Analysis](#bundle-analysis)
- [Performance Budgets](#performance-budgets)
- [Resource Loading](#resource-loading)

## Code Splitting

### Route-Based Splitting (Easiest Win)

```tsx
import { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';

const Home = lazy(() => import('./pages/Home'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const AdminPanel = lazy(() => import('./pages/AdminPanel'));

function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<PageSkeleton />}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/admin" element={<AdminPanel />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
```

Always wrap lazy-loaded components in `Suspense`. Without it, React throws when rendering a still-loading component.

### Component-Based Splitting (Heavy Components)

```tsx
// Lazy-load expensive components that aren't immediately visible
const RichTextEditor = lazy(() => import('./components/RichTextEditor'));
const DataVisualization = lazy(() => import('./components/DataVisualization'));

function DocumentPage() {
  const [showEditor, setShowEditor] = useState(false);

  return (
    <div>
      <button onClick={() => setShowEditor(true)}>Edit Document</button>
      {showEditor && (
        <Suspense fallback={<EditorSkeleton />}>
          <RichTextEditor />
        </Suspense>
      )}
    </div>
  );
}
```

### Preloading on Interaction Intent

```tsx
const HeavyModal = lazy(() => import('./HeavyModal'));

function App() {
  const [show, setShow] = useState(false);

  // Preload on hover — component is ready before click
  const preload = () => { import('./HeavyModal'); };

  return (
    <button onMouseEnter={preload} onClick={() => setShow(true)}>
      Open
    </button>
  );
}
```

## Lazy Loading Patterns

### Named Export Workaround

`lazy()` requires default exports. For named exports:

```tsx
// If the module exports { MyComponent }
const MyComponent = lazy(() =>
  import('./MyComponent').then(mod => ({ default: mod.MyComponent }))
);
```

### Error Boundaries for Lazy Components

```tsx
<ErrorBoundary fallback={<p>Failed to load. <button onClick={retry}>Retry</button></p>}>
  <Suspense fallback={<Spinner />}>
    <LazyComponent />
  </Suspense>
</ErrorBoundary>
```

## Tree Shaking

Tree shaking removes unused exports from the final bundle. Requirements:

1. **ES modules** — Use `import`/`export`, not `require`/`module.exports`
2. **Named exports** — `export { foo }` is tree-shakeable; `export default bigObject` is not
3. **`sideEffects` field** — Set in `package.json` to tell bundlers what's safe to eliminate

```json
{
  "sideEffects": false
}
// Or specify files with side effects:
{
  "sideEffects": ["*.css", "./src/polyfills.js"]
}
```

### Import Practices for Tree Shaking

```tsx
// ✅ Tree-shakeable: bundler can eliminate unused exports
import { Button, Input } from '@ui/components';

// ❌ Imports entire library
import * as UI from '@ui/components';

// ✅ Deep imports for libraries that don't tree-shake well
import debounce from 'lodash/debounce';

// ❌ Imports entire lodash
import { debounce } from 'lodash';
```

## Bundle Analysis

### Tools

- **webpack-bundle-analyzer**: `npx webpack-bundle-analyzer stats.json`
- **source-map-explorer**: `npx source-map-explorer build/static/js/*.js`
- **Next.js built-in**: `ANALYZE=true next build` (with `@next/bundle-analyzer`)

### What to Look For

1. **Duplicate dependencies** — Same library bundled multiple times at different versions
2. **Oversized dependencies** — Large libraries used for small features (moment.js for date formatting)
3. **Missing tree shaking** — Full libraries included when only one function is used
4. **Dead code** — Features/pages that ship but are never accessed

## Performance Budgets

Set automated size limits to prevent regression:

```json
// package.json
{
  "bundlesize": [
    { "path": "build/static/js/main.*.js", "maxSize": "150 kB" },
    { "path": "build/static/js/*.chunk.js", "maxSize": "100 kB" },
    { "path": "build/static/css/*.css", "maxSize": "20 kB" }
  ]
}
```

Integrate into CI to fail builds that exceed budgets.

### Webpack Performance Hints

```js
// webpack.config.js
module.exports = {
  performance: {
    maxAssetSize: 250_000,      // 250 KB per asset
    maxEntrypointSize: 400_000, // 400 KB for entry point
    hints: 'error',             // Fail the build
  },
};
```

## Resource Loading

### Preloading Critical Resources

```tsx
// React 19 APIs
import { preload, preinit } from 'react-dom';

function App() {
  preload('/fonts/inter.woff2', { as: 'font', type: 'font/woff2', crossOrigin: 'anonymous' });
  preinit('/critical-styles.css', { as: 'style' });
  return <div>...</div>;
}
```

### HTML Hints

```html
<link rel="preload" href="/hero-image.webp" as="image" />
<link rel="prefetch" href="/next-page-bundle.js" />
<link rel="preconnect" href="https://api.example.com" />
```

### Priority Hints

```html
<!-- High priority for above-the-fold image -->
<img src="hero.webp" fetchpriority="high" alt="Hero" />

<!-- Low priority for below-the-fold images -->
<img src="footer-logo.webp" fetchpriority="low" alt="Logo" loading="lazy" />
```
