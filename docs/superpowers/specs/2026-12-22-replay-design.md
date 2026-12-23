# End-of-game replay, "New game", and joiner IPs

**Date:** 2026-12-22. **Branch:** `ui-redesign`.

## Intent
When a game ends, show how it played out: every player's route drawn round by round,
all markers moving together, trails left behind, looping until the host starts a new game.
Also let the host start a rematch without everyone retyping their names, and show each
joiner's IP address in the lobby.

## Decisions (from the conversation)
- Game over becomes a server-held state. `exit(99)` goes away. A finished game rejects
  further moves and replays its history to anyone who loads or refreshes.
- The server records a per-turn history, skips included, plus each player's starting
  position, so the replay can step every player at once per round.
- Host gets **New game** (keeps roster, colours and Mr X choice; reshuffles starts; back to
  the lobby, tokens stay valid, no page reload) alongside the existing **Reset** (full wipe).
- Lobby entries carry the joiner's IP (`X-Forwarded-For` first hop, else `remote_addr`),
  updated on rejoin, shown in the roster to everyone.

## Server
- `Game.history`: list of `{'turn', 'player_index', 'from', 'to', 'mode'}`; `mode` is
  `'skip'` for a skipped turn. `Game.record_move(p, frm, to, mode)`, `Game.record_skip(p)`.
- `Player.start_position` set at creation.
- `Game.finished: bool`, `Game.result: str`, `Game.finish(message)`.
- `Game.replay_payload()` → `{'result', 'players': [{name, color, mrx, player_index,
  start}], 'turns': history}`.
- `Game.fresh_for_rematch()` → a new `Game` carrying over `lobby` (sids, tokens, roles,
  colours, online flags, ips) with `started=False`.
- Events: `game_over` carries the replay payload (broadcast at the end, and to a rejoining
  or late-loading player via `send_game_state`); `new_game` broadcast after the host's
  `new_game` request, followed by `lobby_updated`. `player_move` on a finished game →
  `move_rejected`.
- `lobby_payload` gains `finished`.

## Page
- On `game_over`: hide move controls, banner shows the result, an SVG trail layer
  (viewBox 0 0 24 18, grid coordinates) is added over the map, markers get a CSS
  transition on left/top. Turns are grouped into rounds by `turn // players`; one round
  per 1.2 s, all markers move together and a polyline per player extends. After the last
  round: 3 s pause, clear, repeat. Mr X is drawn for everyone during the replay.
- Host sees **New game** in the masthead once a game has started; **Reset** remains.
- On `new_game`: stop the replay, clear markers, trails, tray and ledger, drop the
  `in-game` class; the lobby re-renders from `lobby_updated`.
- Roster rows show the IP in small muted text under the name.

## Tests
Model: history records moves and skips with from/to; start positions kept; finish sets
state; replay payload shape; rematch keeps lobby and tokens, clears players and history.
Socket: game over emits `game_over` with replay and the process survives; moves after the
end are rejected; rejoin after the end receives `game_over`; `new_game` is host-only,
keeps the roster, emits `new_game` and `lobby_updated` with `started` false; lobby
entries carry `ip`.
