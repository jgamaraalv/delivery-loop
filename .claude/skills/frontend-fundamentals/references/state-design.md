# Application State Design

State splits into **data classes** and **data properties**:

- **Data classes:** **App Config** (theme, locale, font-size, accessibility settings), **UI Elements State** (selected controls, text formatting, entered text, element configuration), and **Server Data** (messages, posts).
- **Data properties:** access level, read/write frequency, and size — these drive how you store each class.

**General principles:** minimize **access cost**, **search cost**, and **RAM usage**.

## Minimize access cost — normalize

Deeply nested state makes access expensive. Reading a message via `state.contacts.find(...).conversation.messages.find(...)` costs `O(C) + O(M)`. Normalization flattens this.

Goals of normalization: optimized access performance, optimized storage structure, and high readability/maintainability.

- **1NF** — data is **atomic** and has a **primary key** (flatten nested objects into `job_id`, `country_code`, … instead of nested `job`/`location` objects).
- **2NF** — 1NF **plus** non-primary keys depend on the entity's primary key (split into keyed maps: `users`, `jobs`, `countries`, join tables like `user_jobs`).
- **3NF** — 2NF **plus** non-primary keys depend **only** on the primary key (remove transitive dependencies, e.g. split `department` out of `jobs`).

Normalized app state becomes id-keyed maps for O(1) entity access:

```ts
type TAppState = {
  messages: { [message_id: string]: TMessage };
  conversations: { [convo_id: string]: TConversation };
  contacts: { [user_id: string]: TContact };
};
```

## Minimize search cost — index

In-app search over normalized state is still O(N). Build an **Inverted Index Table** (key → matching entity tuples), ideally on a background **Web Worker** so indexing doesn't block the main thread:

```ts
type TMessageInvertedIndex = {
  [key: string]: Array<[message_id: string, timestamp: number]>;
};
```

For prefix/typeahead search use a **Composite Inverted Index** — store both simple keys and composite prefix keys (`"Jane"` → `[J, Ja, Jan, Jane]`). Attach the index to app state (`message_index: TMessageInvertedIndex`).

## Minimize RAM — memory offloading

When data is large: identify unused data, offload it to disk, and fetch it back on demand. Pick a suitable storage (see Browser Storage below).

**Summary:** know your scale and optimize accordingly → start with how you structure data → use normal forms to cut access cost → add indexes when in-app search is needed → offload to disk when necessary → pick a suitable storage.

## Browser storage options

- **`IndexedDB`** — effectively unlimited, supports advanced/async search; best for large offloaded datasets.
- **`LocalStorage`** — ~5MB limit and **blocks the main thread** (synchronous); use sparingly.
- **`SessionStorage`** — per-session scratch storage.
