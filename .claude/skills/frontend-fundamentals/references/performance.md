# Web Application Performance

## Web Vitals (Core Metrics)

1. **LCP (Largest Contentful Paint):** loading performance — target **≤ 2.5s**.
2. **INP (Interaction to Next Paint):** interactivity/responsiveness — target **≤ 200ms**.
3. **CLS (Cumulative Layout Shift):** visual stability — target **≤ 0.1**.

## Network performance

- **HTTP version matters.** HTTP/2 and HTTP/3 multiplex many resources over a single connection and compress headers, versus HTTP/1.1 which loads resources sequentially and re-sends headers.
- **Multiplexing.** HTTP/1.1 serializes requests; HTTP/2+ sends them concurrently over one connection.
- **Header compression.** HTTP/2+ compresses headers ~**98%** (≈5KB → ≈12.5 bytes).

## JavaScript bundle optimization

- **Question polyfills.** Modern support is high — ES6 ≈ 98.2%, ES7–10 ≈ 96%, ES11 ≈ 90%, ES12 ≈ 89%. A single polyfilled method can dominate the bundle: `String.prototype.matchAll` is **16.9 KB** (ES5/core-js) vs **69 B** (ES2020).
- **Multi-bundle approach.** Compile several targets (es5 / es6–10 / es2024) and serve the right one per `user-agent`.
- **Code splitting** — load on demand with dynamic `import()`:
  ```js
  cta.addEventListener("click", async () => {
    const { render } = await import("./module2.js");
    render(root);
  });
  ```
- **Pre-fetch / pre-load.** `<link rel="preload">` fetches a resource now at **high** priority; `<link rel="prefetch">` fetches and caches at **low** priority for later.
- **Minify & compress.** Minification averages ~**20%** reduction (1MB → ~800KB). For transport compression, **Brotli is ~20–30% more efficient than gzip** but less supported on old browsers; **gzip is faster and near-universal**. (e.g. `lodash.js` 531 KiB → Brotli 73 KiB / 86% vs gzip 94 KiB / 82%.)
- **Deferred load.** Mark non-critical scripts (analytics, telemetry) with `defer` so they run after the rest of the assets are ready.

## CSS optimization

- **Bundle split** per target (mobile / standard / super-wide) and serve per `user-agent`.
- **Minify & compress** (e.g. Tailwind: 2413 KB uncompressed → 1967 KB minified → 190 KB gzip → **46 KB Brotli**).
- **Critical style extraction.** Split styles into **critical** (page can't render/use without them) and **non-critical** (pop-ups, advanced features, inactive pages). **Inline** the critical CSS and defer the rest:
  ```html
  <!-- critical inlined, non-critical fetched without blocking render -->
  <link
    rel="stylesheet"
    href="non-critical.css"
    media="print"
    onload="this.media='all'"
  />
  <!-- or -->
  <link rel="preload" as="style" href="non-critical.css" />
  ```

## Image asset optimization

Choose the right format per content type:

| Content          | Format(s)                  |
| ---------------- | -------------------------- |
| Animated content | GIF → **MP4**              |
| Icons & logos    | SVG → **compressed SVG**   |
| Raster graphics  | PNG → **WebP**             |
| Photos           | JPEG → **WebP** → **AVIF** |

- **WebP** replaces PNG/JPG/GIF on the web; **AVIF** compresses even better at similar quality. At full quality: WebP ≈ **−25%** and AVIF ≈ **−38%** vs JPEG (a 16KB GIF → ~5KB WebP).
- **SVG path compression.** Collapse multiple primitives (`<rect>`, `<ellipse>`) into compact `<path d="…">` definitions and shorten color values (`#ff6666` → `#f66`) — can roughly third the byte size.

## Font loading optimization

Use `font-display` so text isn't blocked while a custom font downloads:

- `auto` — browser may block (~3s wait) for the font.
- `fallback` — render fallback text immediately, swap if the font loads within ~3s.
- `optional` — render fallback immediately, swap only on a later refresh if it's cached.

---

\*The golden rule of Web UI applications: **Do not block the Main Thread (UI Thread).\***
