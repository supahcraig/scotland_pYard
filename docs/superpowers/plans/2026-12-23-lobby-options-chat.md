# Lobby options, ready, detectives' chat — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Host-set game options, per-player ready flags, and a detectives-only chat with per-message Mr X inclusion.

**Architecture:** All state lives on `Game` (options, lobby `ready` flags, chat log) and reaches the page through the existing lobby payload plus two new events. The page adds an options block and ready controls to the lobby panel and a chat panel to the game sidebar.

**Tech Stack:** Flask-SocketIO, vanilla JS, unittest with `socketio.test_client`.

**Spec:** `docs/superpowers/specs/2026-12-23-lobby-options-chat-design.md`

## Global Constraints
- Options locked after `started`; `set_options`/`set_ready` rejected then.
- Mr X never receives a chat message with `to_mrx` false, including on rejoin.
- Defaults must equal today's behaviour (tickets, reveal rounds, 24 rounds).

## Review Focus
- Reveal move 1 → round index 0: Mr X visible at his very first turn (allowed, must not crash).
- `rounds` lower than the largest reveal move → rejected, not silently dropped.
- Chat text of only whitespace → rejected.
- Rejoining Mr X gets a history containing only `to_mrx` messages.
- New game keeps options, clears ready and chat.

---

### Task 1: Options on the Game
**Files:** `game.py`, `player.py`, `tests/test_lobby.py`.
**Produces:** `DEFAULT_OPTIONS`, `Game.options`, `Game.set_options(opts) -> (ok, reason)`, `Game.reveal_rounds()` (0-based set), players created with option tickets, `MrX.update_visibility(round, turn_index, reveal_rounds)`.
- [ ] Failing tests: defaults; set_options validation (bad ticket, reveal beyond rounds); players get option tickets; visibility follows reveal rounds; rematch keeps options.
- [ ] Implement; suite green; commit.

### Task 2: Ready flags
**Files:** `game.py`, `app.py`, `tests/test_lobby.py`, `tests/test_app_lobby.py`.
**Produces:** entry `ready`, `Game.set_ready(sid, ready)`, `ready_summary() -> (n_ready, n_total)`, socket `set_ready`, lobby payload `ready` per entry and `options`.
- [ ] Failing tests; implement; commit.

### Task 3: Options socket + end-of-game uses options
**Files:** `app.py`, `tests/test_app_lobby.py`.
- [ ] `set_options` host-only, locked after start, broadcasts lobby; `handle_move` uses `game.options['rounds']`; `increment_turn` passes `reveal_rounds()`.
- [ ] Tests; commit.

### Task 4: Chat on server
**Files:** `game.py`, `app.py`, `tests/test_lobby.py`, `tests/test_app_lobby.py`.
**Produces:** `Game.add_chat(player, text, to_mrx) -> msg`, `Game.chat_for(player) -> list`, socket `chat`, `chat_history` in `send_game_state`; remove `message` handler.
- [ ] Tests for routing (detective sees all, Mr X only flagged), validation, history on rejoin; implement; commit.

### Task 5: Page — lobby options and ready
**Files:** `templates/index.html`, `static/css/playerLobby.css`.
- [ ] Options block (host editable, others read-only), ready checkbox/badge, host message "n of m ready"; tray built from options; `node --check`; screenshots; commit.

### Task 6: Page — chat panel
**Files:** `templates/index.html`, `static/css/game.css`.
- [ ] Panel, send flow, `internal` shading, Mr X read-only panel; `node --check`; screenshots; commit.

### Task 7: README
- [ ] Describe options, ready, chat; commit.
