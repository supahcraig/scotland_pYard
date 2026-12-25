# Table (TV page) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `GET /table` shows the game on a TV: roster and a big QR code before the start, the public board during, the replay at the end, with no seat and no controls.

**Architecture:** The same `index.html` is served with `table=True`; a `TABLE` flag in the JS skips rejoin and tokens, asks the server for the public state with `watch_table`, and a `body.table` / `html.table` class drives a TV layout in a new `static/css/table.css`. The server gains one route, one event that replays the public state to one socket, and a public move log that redacts the suspect's unrevealed destinations for everyone.

**Tech Stack:** Flask, Flask-SocketIO, Jinja, inline JS, CSS; unittest + node; headless Chrome for the visual check.

**Spec:** docs/superpowers/specs/2026-12-24-table-page-design.md

## Global Constraints

- The TV never receives or shows the detectives' chat or the suspect's unrevealed position.
- No second copy of the rendering code: one template, one script.
- New CSS carries no `text-transform: uppercase` and no hard-coded role words (`tests/test_theme.py` ThemeLeakTest).
- Both themes carry every new string.

## Review Focus

1. A TV that loads mid-game after the suspect has been revealed once: the travel log shows that stop and no other; the positions payload shows the suspect only if this is a reveal turn. Test in Task 1 (public log) and Task 2 (watch_table replays positions).
2. A phone and the TV on the same browser profile (same Mac): the TV must not consume or clear the phone's token. Test in Task 3 (every `localStorage` access gated).
3. The host presses New game while the TV is replaying: the TV returns to the roster view with the replay stopped. Covered by the existing `new_game` handler; checked visually in Task 4.
4. The TV connects before anyone has joined: roster shows the empty-roster line and the QR block. Task 4 visual check.
5. The suspect's own page after the public move log change: his travel log still shows exactly the reveal stops it showed before. Test in Task 1 (the page reads `log[i-1].destination` only on reveal slots; assert the public log keeps those entries' destinations).

---

### Task 1: Public move log

**Files:**
- Modify: `game.py` (`Game.public_move_log()`), `app.py` (the three `update_map` emissions)
- Test: `tests/test_lobby.py` (class `PublicMoveLogTest`), `tests/test_app_lobby.py`

**Interfaces:**
- Produces: `Game.public_move_log() -> list[{'destination': int|None, 'mode': str}]`, same length as `players[0].move_log`; `destination` kept only at index `m - 2` for each `m` in `options['reveal_moves']`.

- [ ] **Step 1: Write the failing tests.** `PublicMoveLogTest`: a game with `reveal_moves [3, 8]` and five Mr X log entries → entries 1 and 6 (0-based; 6 is out of range so only 1) keep their destination, all others are `None`, modes untouched, length 5. Socket test: after a move, the `update_map` payload a detective receives has `destination` None on entry 0.
- [ ] **Step 2: Run** → FAIL (no `public_move_log`).
- [ ] **Step 3: Implement** `public_move_log` and use it in `app.py` wherever `move_log` was emitted.
- [ ] **Step 4: Run** the suite → OK.
- [ ] **Step 5: Commit** `fix: the suspect's unrevealed stops no longer ride the move-log broadcast`.

### Task 2: Route and `watch_table`

**Files:**
- Modify: `app.py` (`/table` route, `index()` passes `table`, `handle_watch_table`)
- Modify: `templates/index.html` (`<html class="{{ 'table' if table else '' }}">`, `<body class="...">`, `const TABLE`)
- Test: `tests/test_app_lobby.py` (class `TableSocketTest`), `tests/test_app.py` or the route test file in use

**Interfaces:**
- Produces: event `watch_table` → to the caller only: when started, `initialize_ticket_grid`, `update_tickets`, `update_map` (public log), `positions`; when finished, also `game_over`. Template variable `table: bool`.

- [ ] **Step 1: Write the failing tests.** Route: `/table` 200 with `class="table"` in the body; `/` without. Socket: three seated players start; a fourth client emits `watch_table` and receives the four events, none of `your_turn`/`waiting`/`chat`; it is not in `lobby_state()` and `player_for_sid` is None; after `game.finish('x')` and another `watch_table`, `game_over` arrives. Before the start, `watch_table` yields nothing but no error.
- [ ] **Step 2: Run** → FAIL (404 / no events).
- [ ] **Step 3: Implement** the route and handler.
- [ ] **Step 4: Run** → PASS; suite OK.
- [ ] **Step 5: Commit** `feat: /table serves the page as a spectator and asks for the public state`.

### Task 3: Table mode in the page

**Files:**
- Modify: `templates/index.html`, `themes/scotland_yard.json`, `themes/psych.json`
- Test: `tests/test_template_js.py`, `tests/test_theme.py`

**Interfaces:**
- Consumes: `TABLE` (Task 2), `avatar()`.
- Produces: in table mode: no `rejoin`, no token reads/writes, `watch_table` on every `connect`; `renderLobby` renders the share block for everyone and hides join form/theme row/options/lobby chat; `in-game` is entered on the first `positions` or `initialize_ticket_grid` while `lastLobby.started`; `game_over` starts the replay after 2 s. Strings `table_scan`, `table_waiting` in both themes.

- [ ] **Step 1: Write the failing tests.** Template: every `localStorage` call in the script is inside a `if (!TABLE)` guard or a function that returns early on `TABLE` (assert `TOKEN_KEY` usages count equals guarded count via a regex on `!TABLE`); `socket.on('connect'` handler contains `watch_table`; `renderLobby` contains `TABLE || isHost` for the share block. Theme: strings present in both.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS; suite OK.
- [ ] **Step 5: Commit** `feat: the page in table mode watches without a seat`.

### Task 4: TV layout and README

**Files:**
- Create: `static/css/table.css` (linked from the template after the others)
- Modify: `README.md` (a "### The table on a TV" section)
- Visual: headless Chrome 1920×1080 at `/table` before the start and mid-game

- [ ] **Step 1: Write the failing test.** `tests/test_theme.py` ThemeLeakTest already scans `static/css/*.css`; add `test_table_css_is_linked` in `tests/test_template_js.py` asserting the template links `table.css`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** the CSS per the spec (pre-start: roster + QR two-column stage; in-game: masthead hidden, map by height, right column ledger + log; hide chat/tray/you-badge/controls) and the README section.
- [ ] **Step 4: Run** the suite → OK; take the two screenshots and look at them.
- [ ] **Step 5: Commit** `feat: TV layout for the table page`.
