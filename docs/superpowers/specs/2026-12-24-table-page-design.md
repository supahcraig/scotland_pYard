# The table: a TV page — design

**Status:** approved in the mobile brainstorm of 2026-12-24 (piece 3 of 5); details below are the builder's calls unless marked as the user's. Builder check done; its answers are in their own section.
**Size:** a project (one new route, a spectator mode across the page, a TV layout).

## Intent and why

The user wants the board on the living-room TV with nothing wired in: a browser on the TV (or a cast tab from the Mac) shows the whole table, so people play from their phones and look up at the map. Before the game it is the sign-in screen: who is seated, and a QR code big enough to scan from the sofa. During the game it is the public board: pieces, the ticket ledger, the suspect's travel log, whose turn it is. At the end it plays the replay.

The TV is visible to everyone, the suspect included. It shows **only public information**: what a detective's screen shows about positions (the suspect only on reveal moves), the travel log, the ledger. Never the detectives' chat, never the suspect's position between reveals.

## Goals

1. `GET /table` serves the same page in **table mode**: no seat, no join form, no controls, no chat; it never writes or reads the player token in `localStorage`.
2. Before the start: the theme's title, the roster (large rows: avatar, name, role badge, ready tick, offline marker) and the share QR code(s) at TV size with the URL under each, for every visitor, not only the host.
3. During the game: the map with pieces, the ticket ledger, the suspect's travel log and the turn banner ("<name> to move", "Waiting for <name>", the round). The move controls, the tray, the you-badge, the chat panel and the lobby view are hidden.
4. At the end: the result in the banner and the replay, started automatically. "New game" or a reset from a phone takes the TV back to the roster view without anyone touching it.
5. A TV that loads (or reloads) mid-game gets the current public state at once.
6. Everything is theme-aware (Scotland Yard and Psych), and the page is readable from across a room at 1080p.

## Builder-check answers (the builder's calls)

- **Public means what a detective's screen shows.** Today the wire carries more: `update_map` broadcasts the suspect's full move log, destinations included, and only the page hides them (a pre-existing leak, visible in a browser's dev tools). This project closes it: the server sends a **public move log** in which `destination` is kept only for the entries the travel log shows (entry `j` is shown in reveal slot `j + 1`, i.e. `j = m - 2` for each reveal move `m`); every other entry carries `destination: null`. The page already reads destinations only on reveal slots, so nothing changes on screen, for the suspect's own page included. The replay payload at game end still carries everything.
- **In-game TV layout fits 1080p without scrolling:** once the TV is `in-game` the masthead is hidden (the theme title moves into the banner as a small label), the map panel is sized by the remaining viewport height (`100vh` minus the banner) with width following the 4:3 image, and the right column takes what is left. The pre-start view keeps the masthead.
- **Order is piece 3 then piece 4.** The TV rules hook on stable IDs (`#ledger`, `#mrx_move_log`, `.map-panel`, `.turn-banner`, `#roster`, `#shareInfo`) rather than on the section grid, so the phone layout can restructure sections without redoing the TV.
- Font scaling goes on the root: the template renders `<html class="table">` so rem sizes follow.
- Every `localStorage` token access (rejoin, you_joined, rejoin_failed, game_reset) sits behind the `TABLE` gate.

## Non-goals

- A seat for the TV; host controls on the TV; any input from the TV page at all.
- Casting or pairing technology: the user opens a URL in the TV's browser or casts a tab.
- Phone layout (piece 4); the TV is 16:9 landscape only.

## Anti-goals

- Leaking the suspect's position or the detectives' chat to the TV.
- A second copy of the rendering code. The table page is the same template and the same JS.

## Constraints

- Flask + Flask-SocketIO, one Jinja template, inline JS, no build step (as today).
- All game state events the page relies on are already broadcast to every socket (`lobby_updated`, `positions`, `initialize_ticket_grid`, `update_tickets`, `update_map`, `game_over`, `new_game`, `game_reset`). The only per-seat events (`your_turn`, `waiting`, `initialize`, `initial_player_state`, `chat`, `chat_history`, `typing`) never go to a socket without a seat, so the TV never receives them.
- Headless-Chrome screenshots are the visual check (no live TV in the test harness).

## Approaches

1. **Same template, a `table` flag** (`/table` renders `index.html` with `table=True`): the JS skips rejoin and the join form, emits `watch_table` on connect, and a `body.table` class drives a TV layout in CSS. The server answers `watch_table` by pushing the public state to that socket. One rendering code path. **Picked.**
2. A separate `table.html` with its own JS: a second copy of markers, ledger, log and replay to keep in step with every later change. Rejected.
3. Extract the renderers into a shared `static/js/board.js` used by both pages: the right long-term shape, but a large refactor of 1,600 lines of inline JS before any TV appears, and piece 4 reshapes the same page anyway. Deferred; not needed for one page in two modes.

## Design

### Server (`app.py`, `game.py`)

- Route `GET /table` → `render_template('index.html', ..., table=True)`; `/` passes `table=False`.
- Event `watch_table` (no payload): replies to `request.sid` only with the public state: `lobby_updated` is already sent on connect; if `game.started`, send `initialize_ticket_grid(room=sid)`, `update_tickets(room=sid)`, `update_map` (the suspect's move log) to the sid, `send_positions(room=sid)`, and `game_over` with the replay payload if `game.finished`. Nothing else. A spectator sid is never added to the lobby or the players; it needs no server-side record.
- `positions_payload` is already public (the suspect only when `visible_location`). No change.
- Nothing in the table mode can emit a game action; the server does not need to guard against it beyond what it already does (unseated sids are refused everywhere).

### Page (`templates/index.html`)

- `const TABLE = {{ 'true' if table else 'false' }};` and `document.body.classList.add('table')` when set, before first paint (class on `<body>` in the template).
- In table mode: never call `rejoin`, never store or read the token; on `connect` emit `watch_table`. `renderLobby` hides the join form, the theme row, the options panel (options are shown read-only? no: hidden; the TV shows people, not settings), the lobby chat, and renders the share QR codes at TV size for everyone (today the host only). Roster rows are rendered as today (avatars from the `avatar()` helper), without any button.
- `in-game` class is added when the first `initialize_ticket_grid` / `positions` arrives with `started` true (the TV never receives `initialize`). The banner uses the existing `setBanner` / `showWaitingFor` with the current player's name and colour from `positions`.
- `game_over`: banner shows the result; the replay starts after a 2 s pause. `new_game`/`game_reset` already return the page to the lobby view.
- Mr X's own-marker code path (`role === 'mrx'`) is never taken (role stays `''`), so the TV draws exactly what a detective sees.

### Layout (`static/css/table.css`, loaded always, scoped by `body.table`)

- Before the start: a centred two-column stage: roster (left, rows ~2× today's size, avatar 44px) and the QR block (right, QR 360px, URL in 1.6rem monospace). Masthead title stays. No "how to play" panel.
- During the game: banner across the top at 1.4× size; the map fills the left ~68% of the width; right column holds the ledger (header avatars 28px) above the travel log. Chat panel, move controls, tray, you-badge, host buttons: `display: none`.
- Replay: as today, on the big map.
- Base font 18px on `body.table`; everything else inherits.

### Strings

New theme strings in both themes: `table_scan` ("Scan to join" / Psych "scan in, join the sbpd"), `table_waiting` ("Waiting for the host to start" / "waiting on the chief to start"). The banner strings already exist.

### Tests

- Route test: `/table` returns 200 and the body carries `class="table"`; `/` does not.
- Socket test: a client that emits `watch_table` after the start receives `initialize_ticket_grid`, `update_tickets`, `update_map`, `positions`, and nothing private (`your_turn`, `waiting`, `chat`); after `game.finish`, also `game_over`. A watcher is not in the lobby and `player_for_sid` is None.
- Template JS tests: `TABLE` gate on `rejoin` and on token storage; `watch_table` emitted on connect in table mode; the share block is rendered when `TABLE` regardless of `isHost`.
- Theme test: the two new strings are in both themes.
- Visual check (not automated): headless Chrome at 1920×1080 on `/table` before the start and mid-game.

## Left to the builder

Exact TV sizes and spacing; whether the roster shows IPs (no: they mean nothing on a TV); the replay pause length; how `in-game` is derived on the TV (from the first started payload).
