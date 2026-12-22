# Lobby, free choice of Mr X, and reset protection

## Intent

Today the first person to press Join becomes Mr X and host, and anyone can press Reset.
Players want to gather first, decide among themselves who plays Mr X, and not have the
game wiped by a stray click. AI seats are explicitly out of scope for now.

## Goals

- Everyone joins a lobby as an undecided player with a name and colour.
- Any lobby member can claim Mr X; the host can also assign it. Never more than one.
- Start is only possible with exactly one Mr X and at least one detective, and only by the host.
- Reset only works from the host's session, after a confirmation on the page.
- The lobby and surrounding chrome look sharp and in the spirit of the Ravensburger board:
  dark navy/charcoal, mustard yellow accents, cream text, Mr X silhouette, ticket colours
  (taxi yellow, bus green, underground red, black for hidden moves).

## Non-goals

- AI players, reconnection after refresh, double moves, round-number fix.
- Restyling the map or rebuilding the page layout.

## Anti-goals

- Breaking the `players[0]` is Mr X invariant that the turn loop, map and move log rely on.

## Approaches considered

- **A. Lobby first, players created at start (chosen).** Join adds a lobby entry; `Player`
  objects are built when the host starts, Mr X first. Smallest blast radius, matches the
  stub already in `game.py`.
- B. Create players on join, swap Mr X into index 0 on claim. Mutates live objects, easy to desync.
- C. Roles as attributes, drop the index-0 convention. Cleanest long term, touches most of `app.py`.

## Design

### Server (`game.py`)

- `Game.lobby`: ordered list of entries `{name, sid, color, role}` where role is `detective`
  or `mrx`. `Game.host_sid` is the sid of the first entry. `Game.started` is False until start.
- `add_to_lobby(name, sid, color)`, `remove_from_lobby(sid)`, `set_mrx(sid)` (replace, so at most
  one), `set_color(sid, color)`, `lobby_state()`, `can_start() -> (ok, reason)`,
  `create_players_from_lobby()` builds `MrX` then `Detective`s in join order and sets `started`.
- `create_player(name, sid, role)` takes an explicit role instead of inferring it from count.

### Server (`app.py`)

- `connect` sends `lobby_updated` to the newcomer. `disconnect` before start removes the entry.
- `join_lobby` refused once started. Replies `you_joined {sid, is_host}` to the sender and
  broadcasts `lobby_updated {lobby, host_sid, can_start, reason}`.
- `claim_mrx {target_sid?}`: host may name anyone; others only themselves.
- `color_change` and `start_game` and `reset_game` are keyed on `request.sid`; `start_game`
  and `reset_game` are refused unless sender is host, with `action_rejected {reason}`.
- Start builds players, then runs the existing initialise and turn flow.
  `initial_player_state` is sent to each player at start, not on join.

### Client (`templates/index.html`)

- Lobby card: name field, colour swatch, Join. Roster re-rendered from each `lobby_updated`:
  colour chip, name, role badge, host marker, "Play Mr X" button on own row (host: every row).
- Start button visible to host only, disabled with the server's reason until `can_start`.
- Reset visible to host only; `confirm()` before emitting.
- `initial_player_state` handler registered once, globally.

### Look

```
┌──────────────────────────────────────────────────────┐
│  SCOTLAND YARD                      [ Reset game ]   │   navy bar, mustard rule under title
├──────────────────────────────────────────────────────┤
│  THE LOBBY                                           │
│  ┌─────┐ Craig        ♛ host   DETECTIVE  [Play Mr X]│   row: colour chip, name, badges
│  ┌─────┐ Dana                  MR X ●                 │   Mr X badge black with silhouette
│  ┌─────┐ Dee                   DETECTIVE  [Play Mr X]│
│                                                      │
│  [ Start game ]   Waiting for a detective...          │   mustard button, grey when disabled
└──────────────────────────────────────────────────────┘
```

Fonts: a condensed display face (Oswald) for headings, system sans for body.
A `theme.css` with CSS variables; existing cells adopt the palette, layout unchanged.

## Left to the builder

Exact spacing and badge artwork, event names, and test fixtures.
