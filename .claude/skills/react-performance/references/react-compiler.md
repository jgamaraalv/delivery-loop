# React Compiler

## Table of Contents
- [What It Does](#what-it-does)
- [How It Works](#how-it-works)
- [Setup](#setup)
- [What It Can Optimize](#what-it-can-optimize)
- [What It Cannot Optimize](#what-it-cannot-optimize)
- [When Manual Memoization Is Still Needed](#when-manual-memoization-is-still-needed)
- [Preparing Your Codebase](#preparing-your-codebase)
- [Debugging](#debugging)

## What It Does

The React Compiler is a Babel plugin that analyzes your React code at build time and automatically inserts memoization (`useMemo`, `useCallback`, and JSX caching). It targets prop-churn-driven re-renders — the most common class of unnecessary work in React apps.

**Status (as of late 2025)**: Release Candidate. Stable and near-final, safe for production, but not the final stable tag yet.

**Key insight**: The compiler automates memoization. It does NOT replace good state architecture, virtualization, Suspense/streaming, or network optimization.

## How It Works

```tsx
// What you write
function ProductCard({ product, onAddToCart }: Props) {
  const discount = product.price * product.discountRate;
  const finalPrice = product.price - discount;
  const handleAdd = () => {
    trackEvent('add_to_cart', { productId: product.id });
    onAddToCart(product.id);
  };
  return (
    <div className="product-card">
      <h3>{product.name}</h3>
      <span>${finalPrice.toFixed(2)}</span>
      <button onClick={handleAdd}>Add to Cart</button>
    </div>
  );
}

// What the compiler outputs (conceptually)
function ProductCard({ product, onAddToCart }: Props) {
  const discount = useMemo(() => product.price * product.discountRate, [product.price, product.discountRate]);
  const finalPrice = useMemo(() => product.price - discount, [product.price, discount]);
  const handleAdd = useCallback(() => {
    trackEvent('add_to_cart', { productId: product.id });
    onAddToCart(product.id);
  }, [product.id, onAddToCart]);
  return useMemo(() => (
    <div className="product-card">
      <h3>{product.name}</h3>
      <span>${finalPrice.toFixed(2)}</span>
      <button onClick={handleAdd}>Add to Cart</button>
    </div>
  ), [product.name, finalPrice, handleAdd]);
}
```

The compiler prioritizes **safety over performance** — if it thinks optimizing something is risky, it won't.

## Setup

### Next.js

```js
// next.config.js
const nextConfig = {
  experimental: {
    reactCompiler: true,
  },
};
module.exports = nextConfig;
```

### Vite / Generic Babel

```bash
npm install -D babel-plugin-react-compiler
```

```js
// babel.config.js
module.exports = {
  plugins: ['babel-plugin-react-compiler'],
};
```

### Gradual Adoption

Opt-in specific files/components instead of the entire codebase:

```js
// babel.config.js
module.exports = {
  plugins: [
    ['babel-plugin-react-compiler', {
      compilationMode: 'annotation', // Only compile files with "use memo" directive
    }],
  ],
};
```

```tsx
// In a specific file
'use memo'; // Opt this file into compilation

function MyComponent() { /* ... */ }
```

Or opt-out specific components:

```tsx
// eslint-disable-next-line react-compiler/react-compiler
function LegacyComponent() {
  // This component won't be compiled
}
```

## What It Can Optimize

- **Callback identity stabilization** — Replaces manual `useCallback`
- **Derived value memoization** — Replaces manual `useMemo` for computations
- **JSX output caching** — Replaces many `React.memo` wrappers
- **Simple closure memoization** — Inline event handlers and derived functions

## What It Cannot Optimize

- **Impure components** — Components with side effects in render, mutation, reading global mutable state
- **External library components** — Components from packages not compiled with the compiler
- **MobX-style observer patterns** — Known incompatibility; must opt out
- **Complex closure semantics** — Callbacks capturing values in non-trivial ways
- **Architecture problems** — Won't fix state placed too high, missing virtualization, network waterfalls

## When Manual Memoization Is Still Needed

### React.memo Still Needed For

- **Impure components** — Components with non-pure behavior the compiler can't analyze
- **Third-party components** — External library components not compiled
- **Explicit render boundaries** — When you want to enforce a specific prop-change contract

### useMemo Still Needed For

- **Expensive computations** — The compiler doesn't cache arbitrary heavy calculations it can't prove safe
- **Referential stability for effect deps** — When stable values are needed in `useEffect`/`useCallback` deps
- **Custom equality logic** — When you need deep compare or specific heuristics

### useCallback Still Needed For

- **Deeply memoized children** — Complex inter-component callback relationships
- **Library APIs** — External APIs that expect stable function identities (subscriptions, event registration)
- **Dependency-driven closures** — Callbacks that capture changing values in complex ways

## Preparing Your Codebase

The compiler assumes the **Rules of React**:

1. **Components must be pure** — Same inputs → same JSX output
2. **Props and state are immutable** — Never mutate, always create new references
3. **Side effects outside render** — No `fetch()`, `localStorage`, or DOM manipulation in render body
4. **Hooks follow rules** — No conditional hooks, consistent call order

### Pre-migration Checklist

```bash
# 1. Run the ESLint plugin to find violations
npm install -D eslint-plugin-react-compiler
```

```js
// eslint.config.js
import reactCompiler from 'eslint-plugin-react-compiler';
export default [{ plugins: { 'react-compiler': reactCompiler }, rules: { 'react-compiler/react-compiler': 'warn' } }];
```

```bash
# 2. Run linting
npx eslint --ext .tsx,.ts src/
```

Fix all warnings before enabling the compiler.

## Debugging

If the compiler causes issues:

1. **Check the `react-compiler` ESLint plugin** — It flags code the compiler can't safely optimize
2. **Use React DevTools** — The "Compiled" badge shows which components were optimized
3. **Opt out individual components** — Use the eslint-disable comment for problem components
4. **Compare before/after** — Profile with React DevTools Profiler to verify improvements

Common issues:
- **Effects over-firing** — The compiler may memoize differently, exposing hidden reliance on referential equality
- **Loops from effect deps** — If your code relied on memoization for correctness (not just performance), the compiler may break it. Fix: remove the reliance on reference identity
