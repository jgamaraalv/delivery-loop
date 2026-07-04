# DOM API

The DOM API is the set of JavaScript methods for manipulating the DOM. Reach for it directly when:

1. Building a low-level library (e.g. virtualisation, DOM management).
2. Creating generic components (a Video Player, a Chart Engine).
3. Developing minimal-blueprint apps.

## Global objects & class hierarchy

`window` is the global (`typeof window === "object"`), and `window.document === document`. Key handles: `document.body` / `document.head`.

The DOM class hierarchy:

```
TextNode ─extends─> Node ─extends─> Element ─extends─> HTMLElement
                     │                  │
                     │                  └─ Element.prototype  ≈ DOM API
                     └─ provides tree-like properties
HTMLDocument ─extends─> Node   (HTMLDocument.prototype ≈ DOM API)
```

- **Node** provides tree-like navigation properties.
- **Element** carries most of the DOM API on its prototype.
- **TextNode** is the text representation; **HTMLElement** is the concrete element type.

## Querying Performance

| Method                   | Return type             | Time                           | Read cost | Memory | Notes                                                                                   |
| ------------------------ | ----------------------- | ------------------------------ | --------- | ------ | --------------------------------------------------------------------------------------- |
| `getElementById`         | `Element`               | O(1)                           | O(1)      | O(1)   | Browser builds an index table — instant access.                                         |
| `getElementsByClassName` | `HTMLCollection` (live) | O(N)\*                         | O(N)\*    | Low    | DFS + hashmap; no object cloning, but maintains a **live collection**.                  |
| `getElementsByTagName`   | `HTMLCollection` (live) | O(N)\*                         | O(N)\*    | Low    | Same characteristics as by-class.                                                       |
| `querySelector`          | `Element`               | O(1)/O(N) (selector-dependent) | O(1)      | O(1)   | Slightly slower than `getElementById`, but comparable on repeat runs thanks to caching. |
| `querySelectorAll`       | `NodeList` (non-live)   | O(N) (selector-dependent)      | O(1)      | O(N)   | Returns a **non-live** list — higher memory, but cheap reads.                           |

**Performance best-practices:**

- **Simplify selectors.** `#container.flex > .target` beats `div > div > section > .flex > .target` — complex selectors cost time, especially over large sets.
- **Use IDs for core containers** — direct, efficient access.
- **Pick the right start point.** Querying from a closer ancestor narrows the search and improves performance.

## Adding / removing elements

| Method                                             | Perf impact |
| -------------------------------------------------- | ----------- |
| `Element.prototype.innerHTML = …`                  | Extreme     |
| `Element.prototype.insertAdjacentHTML(pos, html)`  | Extreme     |
| `Element.prototype.insertAdjacentElement(pos, el)` | High        |
| `Element.prototype.appendChild(el)`                | High        |

Remove with `el.remove()` (removes the node) or `el.innerHTML = ""` (clears children).

### Prefer `DocumentFragment` / `<template>` for batch inserts

A `DocumentFragment` is a lightweight, in-memory element representation:

1. It is a lightweight HTMLElement representation held in memory.
2. Modifying its content does **not** cause a reflow.
3. It can be reused many times.
4. It is isolated from the main DOM tree.
5. You can author component markup in HTML via `<template>` and clone it.

```js
function createCardElement(title, body) {
  const template = document.getElementById("card_template");
  const element = template.content.cloneNode(true).firstElementChild;
  element.querySelector("h3").textContent = title;
  element.querySelector("section").textContent = body;
  return element;
}
container.appendChild(createCardElement("Title", "Body"));
```

When inserting many nodes, append them to a fragment first, then append the fragment once.
