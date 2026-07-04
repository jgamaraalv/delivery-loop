# Core Fundamentals

## Box Model

The _Box Model_ is composed of several layers, each serving a distinct purpose in an element's layout:

- **Content Box:** The area that holds the block's content.
- **Padding Box:** The layer that wraps the content box, providing space around the content.
- **Border Box:** Includes the border space surrounding both the padding box and the content box.
- **Margin Box:** Represents the outer space outside the element's border.

### Box sizing

A box's size is either **Intrinsic** (the content determines the space it occupies) or **Restricted** (governed by explicit CSS rules, flex/grid layouts, or the parent element's size). The `box-sizing` property decides how `width`/`height` are interpreted:

- **`content-box`** (default): `width`/`height` apply to the content box only; padding and border are added _on top_, so the rendered box is larger than the declared size.
- **`border-box`**: `width`/`height` include padding and border, so the rendered box matches the declared size — usually the more predictable choice for layout.

## Box Types

- **Block Level:** Rendered top to bottom, takes 100% of the parent container's width, and the content height equals the intrinsic size. Participates in a **Block Formatting Context (BFC)**. (Includes, but is not limited to, `display: block`.)
- **Inline Elements:** Rendered as a string, flowing left to right and top to bottom. Participate in an **Inline Formatting Context (IFC)** and generate inline-level boxes. Their math is special:
  - They do **not** respond to `width`/`height` (ignored completely).
  - They do **not** react to vertical margins (ignored).
  - Inline padding does **not** alter the height of the inline element.
- **Anonymous Box:** Boxes generated automatically by the browser around loose text nodes (e.g. raw text directly inside a `<p>` becomes an anonymous box around a TextNode).

## Formatting Contexts

A Formatting Context is an isolated layout region with its own rules. Core ideas:

- **Isolation:** Elements within a context are shielded from the rules of external contexts.
- **Scalability:** Introducing a new ruleset is as simple as creating a new context (e.g., flex-box, grid).
- **Predictability:** With a strict set of rules, element placement becomes predictable.

The Formatting Context family includes **Flex**, **Grid**, **Inline**, and **Block**. When the browser parses the tree it nests these contexts — e.g. a `<section style="display:flex">` opens a Flex Formatting Context whose children follow flex rules, while a sibling `<ul>` stays in a Block Formatting Context.

## Browser Positioning System

```
position: static | relative | absolute | sticky | fixed
```

The `position` property determines the element's positioning variant relative to the browser window or to other elements. Most commonly used: `static`, `relative`, `absolute`.

- **Static / Normal Flow:** Default positioning.
- **Relative:** Positioned according to the normal flow, then offset by `top/right/bottom/left` relative to itself. The offset does **not** affect other elements (its original space is preserved). Creates a new _Stacking Context_ when `z-index` is not `auto`.
- **Absolute:** Removed from the normal document flow (no space is reserved) and positioned relative to its nearest **positioned ancestor** (otherwise the initial containing block). Final position is set by `top/right/bottom/left`. Creates a new _Stacking Context_ when `z-index` is not `auto`.

### Containing block rules

- The **viewport** is always the containing block for the root `<html>` element.
- If an element is positioned, its **closest positioned (e.g. `position: relative`) ancestor** is its containing block.
- A positioned element itself becomes a containing block for its positioned descendants.

### Why positioning matters

`relative` and `absolute` let you remove items from the normal flow, which enables:

- **Isolation** — modifications to a removed element do not affect other elements in the normal flow.
- **Performance optimization** — a key prerequisite for minimizing updates to the DOM tree (fewer reflows).
