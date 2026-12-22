# Refresh-safe reconnect — plan

**Spec:** docs/superpowers/specs/2026-12-22-reconnect-design.md
**Approach:** native, TDD with `socketio.test_client`, one commit.

### Task 1: identity in the model (`game.py`, `tests/test_lobby.py`)
- `add_to_lobby(name, sid, color)` stores `token` and `online: True`.
- `entry_for_token(token)`, `player_for_token(token)`.
- `rebind(token, sid)` -> entry or None; updates Player.sid when started.
- `set_online(sid, flag)`; `lobby_state()` includes `token`? No: tokens are
  secrets, strip them from `lobby_state()`.
- `create_player(..., token)` copies the token onto the Player.

### Task 2: server handlers (`app.py`, `tests/test_app_lobby.py`)
- `you_joined` carries `token`.
- `rejoin {token}`: rebind, `you_joined`, lobby broadcast, replay if started
  via `send_game_state(p)`; unknown -> `rejoin_failed`.
- `disconnect` after start marks offline instead of removing.
- `initialize_ticket_grid(room=None)`, `update_tickets(room=None)`.
- `send_turn_state(p)` extracted from `initiate_turn`.

### Task 3: client (`templates/index.html`, `playerLobby.css`)
- store token on `you_joined`; send `rejoin` on `connect`; forget on
  `rejoin_failed` and `game_reset`; offline badge in roster.
