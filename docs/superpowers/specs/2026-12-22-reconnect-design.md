# Refresh-safe reconnect — design

**Intent.** A player who refreshes their browser, or whose laptop sleeps, must
land back in the same seat with the same state, in the lobby or mid-game,
without the game hanging on their turn.

**Today.** Identity is the Socket.IO session id. A refresh gets a new one, the
server still addresses the old one, the new page is refused by `join_lobby`
once the game has started, and the turn loop emits into the void.

## Goals / non-goals
- Goals: reconnect in lobby and mid-game; replay full state to the returning
  player only; show others who is offline; a reset invalidates old identities.
- Non-goals: kicking or auto-playing an absent player (the game waits, as it
  does today); multiple tabs per player (the newest tab wins the seat).

## Approaches considered
1. **Token in localStorage, server rebinds sid** (chosen). Minimal: identity
   becomes a random token issued at join; the sid is a transient address.
2. Flask session cookie as identity. Works, but ties identity to the HTTP
   session and complicates the socket test client. Rejected.
3. Name-based rejoin. Collides on duplicate names and is trivially spoofable
   on a LAN party. Rejected.

## Design
- `join_lobby` issues `token` (urlsafe random) and returns it in `you_joined`.
  The page stores it in `localStorage`.
- On every socket connect the page sends `rejoin {token}` if it has one.
  Server: `game.rebind(token, sid)` updates the lobby entry (and the Player,
  once started) to the new sid, marks it online, replies `you_joined`,
  broadcasts the lobby, and if the game has started replays that player's
  state: `initial_player_state`, `initialize`, `initialize_ticket_grid`,
  `update_tickets`, `update_map`, then `your_turn` or `waiting`.
  Unknown token: reply `rejoin_failed`; page forgets the token and stays a
  visitor.
- `disconnect`: mark the entry offline and broadcast, before and after start
  (a refresh in the lobby is a disconnect too, so removing the entry would
  defeat the point). The roster shows an "offline" badge. Offline entries
  are dropped when the host starts; an offline Mr X blocks starting.
- Host is the first *online* entry, so the host survives a refresh, and the
  controls pass to the next player while the host is away.
- Reset replaces the Game, so every token dies with it; `game_reset` also
  makes pages forget their token before reloading.
- Turn loop: per-player turn messages move into `send_turn_state(p)` so the
  reconnect path and `initiate_turn` share one implementation.
