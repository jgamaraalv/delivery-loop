# Virtualisation

Virtualisation is a UI optimization technique: keep data in memory while rendering only a limited subset — a **"sliding window."**

**Goals:**

1. Minimize the number of elements rendered in the DOM tree.
2. Minimize DOM mutations.
3. Minimize CPU & memory used to maintain the DOM tree.

**The pattern runs in phases**, driven by a **Top Observer** and a **Bottom Observer** plus a fixed-size **element pool**:

1. **Pool Initiation** — empty list triggers the bottom observer; render the first page(s) of data until the pool is full.
2. **Recycling** — as the user scrolls and the element limit is reached, select the off-screen elements (e.g. the top ones when scrolling down) to reuse instead of creating new nodes.
3. **Update** — re-bind recycled elements to the next page of data, then reposition each with `transform: translateY(...)` and move the observers to the new boundaries.

Positioning math while recycling forward: for each element, `y(n) = y(n-1) + h(n-1) + margin` (and the reverse, `y(n) = y(n-1) − h(n-1) − margin`, when scrolling back up); apply via `current.style.transform = \`translateY(${y}px)\``. Recycling reuses a constant number of DOM nodes regardless of dataset size, which is what keeps CPU/memory flat.
