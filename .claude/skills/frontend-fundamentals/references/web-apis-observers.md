# Web APIs for Complex UI Patterns

## Observer APIs

| Observer         | Typical uses                                                    |
| ---------------- | --------------------------------------------------------------- |
| **Intersection** | Virtualisation, lazy components, analytics, dynamic UI elements |
| **Mutation**     | Rich text editors, drawing tools                                |
| **Resize**       | Adaptive design, charting/drawing tools                         |

These replace expensive polling. The naive alternative — `setInterval` calling `getBoundingClientRect()` on two elements to test overlap — is wasteful and janky; the observers run asynchronous callbacks driven by the browser instead.

### Intersection Observer

Runs an async callback when targets cross the _viewport_ (or `root`) by a configured `threshold` (the minimum intersection ratio).

```js
const observer = new IntersectionObserver(
  (entries, observer) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        /* logic — entry may also STOP intersecting */
      }
    });
  },
  { root: document.getElementById("container"), threshold: 0.1 },
);
observer.observe(document.getElementById("target"));
```

- `root` — the "window" the intersection is checked against.
- `threshold` — minimal intersection ratio required to trigger the callback.
- Callback receives `IntersectionObserverEntry[]`; always check `entry.isIntersecting` (entries fire on both enter and exit).

### Mutation Observer

Observes changes to the DOM tree.

```js
const observer = new MutationObserver((mutations) => {
  for (const { target, type } of mutations) {
    if (type === "characterData") {
      /* your logic */
    }
  }
});
observer.observe(targetNode, {
  childList: false, // changes to direct children
  attributes: false, // attribute changes
  characterData: true, // textContent changes
  subtree: false, // changes in any descendant
  attributeFilter: ["one", "two"], // attributes to observe
});
```

`MutationRecord` shape: `{ type: "attributes" | "characterData" | "childList"; target: Node; addedNodes: NodeList; removedNodes: NodeList; oldValue: ?string }`.

### Resize Observer

Tracks element size changes — substantially more performant than the window `resize` event (~10× faster) and, unlike CSS, can run a JS callback.

```js
const observer = new ResizeObserver((entries) => {
  for (const entry of entries) {
    const [width, height] = [
      entry.borderBoxSize[0].inlineSize,
      entry.borderBoxSize[0].blockSize,
    ];
    // do stuff
  }
});
observer.observe(document.body, { box: "border-box" }); // or 'content-box'
```

`ResizeObserverEntry`: `{ borderBoxSize: Box[]; contentBoxSize: Box[]; contentRect: DOMRectReadOnly; target: Element }`.

**Choosing a resize-tracking mechanism:**

| Mechanism           | Performance        | JS callback | Element tracking | When to use                                  |
| ------------------- | ------------------ | ----------- | ---------------- | -------------------------------------------- |
| CSS Media Queries   | Super fast         | ❌          | ❌ (window)      | General adaptive layout, no JS needed        |
| CSS Container Query | Super fast         | ❌          | ✅               | Per-container adaptive layout, no JS needed  |
| `"resize"` event    | Potentially slow   | ✅          | ❌ (window only) | Last resort if ResizeObserver is unavailable |
| **Resize Observer** | Fast (~10× resize) | ✅          | ✅               | Element-level resize logic that needs JS     |
