# Faster reconnects — design (small change)

**Why.** In the 2026-12-25 games a phone that woke from its lock screen took up to a minute to come back. The live log shows the rejoin itself is instant (the `reconnected as` line lands in the same second as the new connection); the wait is in noticing that the old connection is dead. Server and client both use the library defaults (ping every 25 s, 20 s timeout), the page does nothing when it becomes visible again, reconnect attempts back off 1–5 s and start with long polling, and the socket.io script is fetched from a CDN on every reload.

**Goals.** A phone that wakes or regains Wi-Fi is back in the game within a couple of seconds. A dead seat shows as offline within about ten seconds. A reload works with no internet.

**Non-goals.** No change to the seat, token, host or presence rules; no change to what anyone sees once connected.

**Approaches.** (a) Tune the ping cycle only: simple, but a woken phone still waits for the next missed ping. (b) Tune the cycle *and* check the link when the page wakes: the phone asks the server for an ack and reconnects at once if none comes. (c) Replace socket.io's transport with a hand-rolled websocket: not worth it. **Chosen: (b).**

**The change.**
- Server: `SocketIO(app, ping_interval=5, ping_timeout=5)`; a `link_check` event that acks `True`.
- Client: socket.io 4.8.1 served from `static/js/`, connected with `reconnectionDelay: 250`, `reconnectionDelayMax: 1000`. A `checkLink()` runs on `visibilitychange` (visible), `pageshow` and `online`: if the socket is disconnected it calls `connect()`; otherwise it emits `link_check` and, without an ack within one second, disconnects and reconnects.
- README: one sentence under "Phones, dropped connections and the host".

**Ruled out while building.** Websocket-first: with a direct websocket connection python-engineio's threading driver never calls `start_response`, so Werkzeug logs `write() before start_response` on every disconnect. The default polling handshake with upgrade costs one extra round trip on the LAN and is clean.

**Left to the builder.** Exact placement of `checkLink` in the page; the structural tests that pin the options.
