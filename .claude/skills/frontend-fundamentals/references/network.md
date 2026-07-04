# Network Connectivity

## Protocols overview

Two transports underpin everything:

- **UDP** — fire-and-forget; client sends, server may respond, no guaranteed delivery/ordering.
- **TCP** — reliable, ordered; established with a **3-way handshake** (`SYN` → `SYN-ACK` → `ACK`) before any request.

The application protocols layer on top:

```
UDP ──over──> QUIC ──> HTTP/3 (limited server support)
UDP ──over──> WebRTC
TCP ──over──> HTTP/1.1
TCP ──over──> HTTP/2 ──> WebSockets, Server-Sent Events (SSE)
```

## Talking to the server

### Long polling

Repeatedly `GET` on an interval (`setInterval(() => fetch(api).then(update), timeout)`).

- **Problem 1 — energy.** Re-establishing the connection costs CPU, drains battery, and re-sends header data each request. A duplex (bi-directional) radio uses far more power than a receive-only one.
- **Problem 2 — latency.** Reconnection is complex: the server must keep state, the client must implement reconnection, and each reconnect pays a new TCP 3-way handshake.
- **Pros:** trivial & cheap to implement; no extra infrastructure; ~99.9% server support.
- **Cons:** battery/network/data-inefficient; HTTP/1.1 resends headers every request; latency degrades fast on mobile.
- **Use it** for desktop apps where minor delay is acceptable (e.g. loading new group posts). **Avoid** on mobile web apps.

### Server-Sent Events (SSE)

One-way stream **server → client** over HTTP/2.

- **Benefits:** duplex used only for the initial connection; no junk headers; automatic reconnection; easy to scale (server keeps no state); reuses the existing HTTP/2 TCP connection.
- **Battery-efficient** (uses only the receiver antenna), minimal overhead, fast.
- **Cons:** can't push to the server; **string data only** (you parse the payload).
- **Use it** when you must receive data with minimal latency, as a lighter WebSocket alternative when minor latency is OK, or for large text-data streaming.

### WebSockets

Full-duplex channel with near-zero latency.

**Anatomy:** client sends a handshake with `UPGRADE` headers → server responds → the browser upgrades the protocol to WebSockets → client and server exchange binary packets bi-directionally over the TCP connection.

- HTTP is used **only** for the initial handshake; pure TCP is used afterwards. TCP allows ~65K connections per socket.
- **Pros:** almost real-time; large number of connections.
- **Cons:** infrastructure & engineering cost; reconnection not built-in; **stateful**; resource-inefficient (maintains a constant TCP connection, uses a duplex antenna, drains energy/CPU).
- **Use it** for real-time environments: machine sensors/controls, online gaming, trading, precise location tracking.

### API design example

Tailor the transport per platform and call:

| Call                                  | Mobile    | Desktop            |
| ------------------------------------- | --------- | ------------------ |
| `getShoppingOrders(ts, count, token)` | SSE       | Long-polling, SSE  |
| `getNewMessages(ts, count, token)`    | SSE       | Short-polling, SSE |
| `sendMessage(message, token)`         | HTTP POST | HTTP POST          |

## REST vs GraphQL

GraphQL adds complexity: a client library, a client caching layer, an extra state manager (it syncs client/server state), and potential bundle-size impact. Default to **Classic REST** for simplicity; reach for **GraphQL** when the API model is genuinely complex.

Decision heuristics (prefer REST unless the last one is true):

- Widely-used public API → REST.
- Mostly read-only requests, or limited budget/team size → REST.
- Isomorphic data types, or bundle size is critical → REST.
- **Complex API model → GraphQL** (its biggest payoff).

GraphQL can also _reduce_ client complexity by unifying transports: short-polling, WebSockets, and SSE can all be expressed as a GraphQL **Subscription** (source stream → response stream), hiding the transport behind one client API.
