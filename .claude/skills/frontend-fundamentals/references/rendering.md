# Rendering: Stacking Context & Browser Rendering

When building layouts we work on the X/Y plane (a single layer). Any 3D transformation, absolute positioning, or other action that removes an element from the normal flow activates an additional **Z-axis** known as the _Stacking Context_.

Why the browser needs a stacking context:

1. **Layering** — a way to represent layers in layouts.
2. **Performance optimization:**
   - Elements removed from the normal flow are placed into a new stacking context.
   - Modifications to elements inside a separate stacking context do not impact other elements in the normal flow.
   - All CSS transformations are **GPU accelerated**, so the browser doesn't recalculate the DOM tree for them — this minimizes the reflow cycle.
   - Later elements stack above earlier ones (so `Box 2` declared after `Box 1` renders on top).

## The rendering pipeline (Reflow)

```
DOM  ┐
     ├─> Render Tree ─> Reflow (Layout) ─> Repaint ─> Composite
CSSOM┘
```

1. Build the **DOM** (HTML) and **CSSOM** (CSS).
2. Build the **Render Tree**.
3. **Layout / Reflow** — compute geometry.
4. **Paint / Repaint**, then **Composite**.

**Optimized pipeline:** animating a GPU-friendly property skips Layout and Paint and goes straight to Composite. The classic 4-line example — same visual motion, very different cost:

```css
/* Slow: animates margin-top -> triggers Reflow every frame */
@keyframes moving-down-slow {
  from {
    margin-top: 0;
  }
  to {
    margin-top: 500px;
  }
}

/* Fast: animates transform -> GPU composited, no reflow */
@keyframes moving-down-fast {
  from {
    transform: translateY(0);
  }
  to {
    transform: translateY(500px);
  }
}
```

## Composition Layers (the graphics pipeline)

The browser derives three trees from the DOM:

```
DOM Tree -> Render Object Tree -> Render Layer Tree -> Graphic Layer Tree
```

A **Render Layer** is created when an element:

- has `position: relative | absolute`, or a `transform`;
- is the root object (`<html>`);
- is transparent, or has a CSS filter;
- is a `<canvas>` with a 3D (WebGL)/accelerated-2D context, or a `<video>` element.

A **Graphic Layer** (its own GPU layer / VRAM) is created when a Render Layer:

- has a 3D or perspective transform;
- is a `<video>` using accelerated decoding, or a `<canvas>` with a 3D/2D context;
- animates `opacity` or an (animated) webkit transform;
- uses accelerated CSS filters;
- has a descendant that is a compositing layer, or overlaps a composited layer with a lower `z-index`.

> **Caveat — "with great power comes great responsibility."** A Graphic Layer is an expensive object: it consumes VRAM and CPU. Overusing it (e.g. `translateZ(0)` everywhere) can blow up the device. Promote to a layer deliberately.
