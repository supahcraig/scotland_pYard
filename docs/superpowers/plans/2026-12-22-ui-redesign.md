# UI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Browser-drawn map markers with blink and click-to-move, a ticket ledger with a Mr X column, a 3×8 travel-log tray, and a game layout that hides the lobby panels once play starts.

**Architecture:** The server stops rendering SVGs and instead sends a `positions` event plus stop coordinates in the template; the page overlays markers on the static map. Tickets and move log are re-rendered from the existing events with richer payloads.

**Tech Stack:** Flask, Flask-SocketIO, vanilla JS, CSS grid. Tests: unittest + `socketio.test_client`.

**Spec:** `docs/superpowers/specs/2026-12-22-ui-redesign-design.md`

## Global Constraints
- Palette and fonts from `static/css/theme.css`; no new dependencies.
- Mr X's position never reaches a detective's socket except when `visible_location` is true.
- Round shown to players is 1-based: `game.round_number + 1`? No: `round_number` already starts at 1 and the known off-by-one stays as is. Send `game.round_number` unchanged.
- Run the full suite: `./venv/bin/python -m unittest discover -s tests -t .`

## Review Focus
- A detective's `positions` payload must not contain Mr X on a non-reveal turn (Task 2 test).
- A rejoining Mr X mid-game must get a `positions` event and his own `position` (Task 2 test).
- Ticket cells keyed by `player_index` so two players with the same name do not collide (Task 3).
- Clicking a destination reached by taxi and bus must not fire two moves (Task 5, manual).
- Map markers must stay on their stops when the window is resized (percent offsets, Task 4).

---

### Task 1: Stop coordinates to the page; remove draw_map
**Files:** Modify `game.py`, `app.py`, `templates/index.html`; delete `draw_map.py`, `static/images/public_map.svg`, `static/images/mrx_map.svg`; Test `tests/test_board.py`.
- [ ] Test `Game.stop_coords()` returns `{1: [3.0, 16.0], ...}` with 199 entries and no 108.
- [ ] Test: constructing `Game()` writes no file under `static/images` (compare mtimes/listing).
- [ ] Implement `stop_coords`, remove `draw_map` from `game.py`/`app.py`, pass `stops=game.stop_coords()` to `render_template`.
- [ ] Test the page body contains `const STOPS =` (Flask test client).
- [ ] Commit.

### Task 2: `positions` event and `round` on turn events
**Files:** Modify `app.py`; Test `tests/test_app_lobby.py` (new class `PositionsSocketTest`).
- [ ] Test: after `start_game`, detective's `positions` lists only detectives, has `current == 0`, `round`.
- [ ] Test: Mr X's `your_turn` has `position`, `round`, `current`.
- [ ] Test: after a move, both clients receive a fresh `positions`.
- [ ] Test: rejoining player receives `positions`.
- [ ] Implement `positions_payload()` and `send_positions(room=None)`; call in `start_game`, `handle_move`, `send_game_state`; add `round` and `current` to `send_turn_state`.
- [ ] Commit.

### Task 3: Ticket grid includes Mr X
**Files:** Modify `app.py`; Test `tests/test_app_lobby.py`.
- [ ] Test: `initialize_ticket_grid` players include Mr X with `mrx: True` and `player_index`; `update_tickets` includes Mr X's `incognito` count.
- [ ] Implement.
- [ ] Commit.

### Task 4: Page rebuild (layout, banner, ledger, tray, markers)
**Files:** Rewrite `templates/index.html` body + script; replace `static/css/maingrid.css`, `tickets.css`, `movelog.css`; add `static/css/map.css`.
- [ ] Build HTML per spec; `body.in-game` toggle on `initialize`.
- [ ] Ledger renders from `initialize_ticket_grid` + `update_tickets`, keyed by `player_index`.
- [ ] Tray renders from `update_map` (24 rows, reveal rows, next-round outline).
- [ ] Markers from `positions`; Mr X's own marker from `position` on turn events; blink on `current`.
- [ ] `node --check` on extracted script; Flask test client returns 200 and CSS 200.
- [ ] Commit.

### Task 5: Click-to-move
**Files:** `templates/index.html`, `static/css/map.css`.
- [ ] Destination rings from `potentialMovesList`; single mode → `handleMove`; multiple → picker.
- [ ] Mr X: rings and own marker only under `#mapStage:hover`.
- [ ] `node --check`; commit.

### Task 6: README and cleanup
- [ ] Update README map section and TODO list (svgwrite items done); note branch in Known Issues untouched.
- [ ] Full suite green; commit.
