# Presence and the host: design

Date: 2026-12-24. Status: built 2026-12-24 on branch `presence` (plan: docs/superpowers/plans/2026-12-24-presence-and-host.md).

First of four pieces on the way to phones and a TV (see "Context"). This one
is rules, not screens: what happens when a phone goes dark, who holds the
controls, and what only the host may do.

## Intent

The family will play on phones. Phones lock, switch apps and die, and every
one of those drops the socket. Today the game treats a dropped socket as a
decision: offline players are dropped when the host starts, the host's
controls jump to the next person five seconds after a lock screen and jump
back when it wakes, and the chat announces every one of those.

The user's rule, in their words: **nobody gets kicked unless the host kicks
them. If your phone turns off, when you reconnect it should have you pick
right back up.** Expanded in conversation:

- The game never acts on a player's behalf. It waits. Only a person, the
  host, may skip a turn or remove a player.
- A kicked detective's piece stays where it is.
- Reconnecting on the same phone is automatic. Reconnecting on a different
  phone is one tap: pick your own character again.

## Goals

1. A player whose connection drops keeps their seat, in the lobby and in the
   game, for as long as the game lasts.
2. Reconnecting puts them back exactly where they were, with no action beyond
   opening the page (same device) or picking their character (new device).
3. The host is one person at a time and the controls do not bounce.
4. The host, and only the host, can skip the current turn or remove a player.
5. Nobody in the room is told about a lock screen. Only a real absence is
   announced.

## Non-goals

- Waking a phone. A page on a LAN over plain http cannot push
  notifications. "Your turn" comes from the room and the TV page.
- Letting a kicked player back in.
- Mr X's double move (not implemented; stays that way).
- Any screen layout work. The banner wording here is the only UI change; the
  phone and TV layouts are the next two specs.

## Anti-goals

- Any path by which the server removes, skips or demotes a player without a
  host's click. If a rule here would do that, the rule is wrong.
- Two people holding host controls at once, or the controls changing hands
  while someone is mid-tap.

## Constraints

- Flask + Flask-SocketIO, one `Game` in memory, the existing token-per-seat
  model (`entry['token']`, `Game.rebind`). No database, no accounts.
- Themes: every player-facing string goes through `theme['strings']`
  (`themes/scotland_yard.json` is the base; `themes/psych.json` overrides).
- All work in `/Users/cnelson/sandbox/scotland_pYard-dev` on branch
  `presence`. Merge only when the user says so.
- Existing behaviour to keep: a player whose own piece has no legal move is
  skipped automatically (`initiate_turn`'s no-moves branch). That is the
  board acting, not a decision about a person, and it stays.

## Approaches considered

**A. Rules on the server, surfaced in the banner (chosen).** Presence and
host rules live in `game.py` with socket handlers in `app.py`; the client
only shows what it is told. Cheap, fully unit-testable with the existing
`socketio.test_client` suites, and the phone and TV pages inherit it for
free.

**B. Client-side tolerance.** Keep the server as is and make the client
reconnect faster and hide the churn. Rejected: the five-second drop and the
host bounce are server decisions; hiding them does not stop the start button
changing hands.

**C. Explicit host role claimed with a button ("host the table").** Discussed
earlier as the way to run a game from a Mac nobody plays on. Superseded: the
TV page (next spec) is a spectator and needs no host, so the host stays a
player and this spec only makes that stickier.

## The rules

### Seats

- A seat is `{name, token, color, role, ...}` in `Game.lobby`, as today. The
  token is the identity; the sid is only where the player can be reached.
- **Starting the game drops nobody.** `create_players_from_lobby` no longer
  filters out offline entries. Every seat becomes a `Player`.
- `can_start` keeps requiring exactly one Mr X who is online, and at least one
  detective (online or not). An offline Mr X at start would stall the first
  move, which the host can see and fix; an offline detective just gets waited
  for when their turn comes.

### Waiting

- When the current player is offline, the game waits, as it does today. New:
  the turn banner on every screen says so, **immediately**, not after the
  grace (builder's call after review: a locked phone on the player whose turn
  it is, is exactly what the room needs to know; Goal 5 is about chat
  announcements, and the banner is a state, not an announcement).
  `strings.waiting_for`: `"Waiting for {name} to reconnect"` (Psych: same
  words). Sent in the existing `positions` payload as `waiting_for: name|null`
  so the TV and phones need no new event; `send_positions` runs on
  disconnect and rejoin while the game is started.
- No timer, no auto-skip, no auto-kick.

### Reconnecting

- **Same device:** unchanged. The page presents its token on `rejoin`,
  `Game.rebind` points the seat at the new sid, `send_game_state` redraws.
- **New device, lobby or game:** a join whose name matches an **offline**
  seat is a reclaim, in both phases (builder's call after review: the lobby is
  where phones sit locked longest). `join_lobby` with such a name, or
  `reclaim {name}` from the in-game form, moves the seat to the new sid,
  issues a fresh token, and the old token stops working (`rebind` with it
  returns `None`; that device sees `rejoin_failed` and the join screen with
  `strings.seat_moved` `"Your seat moved to another phone"`).
  In Psych the dropdown lists free characters and, marked, the offline ones;
  in Scotland Yard typing the exact name of an offline seat reclaims it, and
  a name matching an online seat is refused as a duplicate.
- After the start the join form reappears only when at least one seat is
  offline, titled `strings.reclaim_title`, listing just those seats.
- Reclaim is refused for an online seat: `strings.seat_taken`
  `"{name} is still connected"`.
- **Reclaim is open: no host confirmation.** User's decision (2026-12-24):
  anyone on the LAN can take an offline seat, Mr X's included. It is a family
  living room; the chat line and the displaced device's notice make a
  takeover visible, and the host can kick a hijacker. If this ever bites, the
  gate to add is a host confirm on `reclaim`, nothing else changes.
- A reclaimed seat is a reconnect, not a join: no `joined` system line; the
  chat gets `strings.back_new_phone` `"{name} is back on a new phone"`.
- Reclaiming the host's seat carries `host_token` with it.

### Offline notices

- `OFFLINE_GRACE` goes from 5 s to **60 s**, in the lobby and now also in the
  game. "X is offline" / "X is back" are posted to chat only when the absence
  outlasts it. A player who comes back inside the window generates nothing.
- The roster still shows a seat dimmed the moment its socket drops; that is a
  glance, not an announcement.

### The host

- `Game.host_token` is set when the first seat is created.
- **The host never changes on a timer.** A host whose phone locks is still
  the host when it wakes, like every other seat (the user's rule applies to
  the host most of all). Builder's call after review: an automatic pass after
  60 s would have handed the controls away every time the host put the phone
  down in a lobby waiting for a latecomer.
- Instead, once the host has been offline for `HOST_GRACE` = **60 s**, every
  other online player's roster shows a **take the controls** button on the
  host's row. Clicking it sends `take_host`; the server checks the host is
  still offline past the grace and rewrites `host_token` to the clicker. The
  pass is permanent; the old host, on return, is an ordinary player. Someone
  chose that, which is the rule.
- `host_sid` resolves `host_token` to a sid (or `None`); the "first online
  entry" fallback is removed. With the host offline and nobody having taken
  the controls, there is no host for the moment: start, options, skip and
  kick are simply unavailable until the host is back or someone takes over.
- The lobby payload carries `host_offline_since` (seconds, or null) so the
  button can appear at the right moment without a server timer; a client
  tick is enough.
- `hand_host {target_sid}`: the current host may give the controls to any
  online seat at any time, lobby or game. Refused from a non-host with
  `strings.only_host`.
- Reset keeps today's behaviour: anyone holding host may reset; a reset
  empties the lobby, so the next joiner is host.

### Host tools in the game

Both are host-only, game-started-only, and each is one socket event.

- `host_skip`: passes over the current player this turn. Records a
  `{'mode': 'skip'}` history entry (reuses `record_skip`), increments the
  turn, calls `initiate_turn`. Posts `strings.skipped_by_host`
  `"{host} skipped {name}'s turn"` to every chat. Works on any current player,
  Mr X included; skipping Mr X records a skip in the travel log cell.
- `host_kick {player_index}`: the seat is removed from the game.
  - `Player.active = False`. `increment_turn` passes over inactive players.
    If the kicked player is the current one, the turn advances now.
  - **The piece stays where it is.** `positions_payload` keeps the position,
    flagged `active: false`; the marker draws dimmed. `blocked_for` keeps the
    stop, so Mr X still cannot enter it and no detective can land on it.
  - The seat leaves the lobby, so the join form never offers it to reclaim,
    and the old token's `rebind` returns `None`. The device sees
    `rejoin_failed` and the join screen.
  - The ledger column stays, greyed, tagged `strings.kicked_tag` `"out"`.
  - Chat line `strings.kicked_by_host` `"{host} removed {name} from the game"`.
  - Kicking Mr X ends the game: `game.finished = True`, `game_over` with the
    replay and `strings.win_kicked_mrx` `"{name} left the game. The
    detectives win by default."` (Psych: "the SBPD win by default").
  - Kicking the only remaining detective ends the game the other way:
    `strings.win_no_detectives` `"Nobody is left to chase. Mr X escapes."`
  - The host cannot kick themself (`strings.cannot_kick_self`).
- Both tools are refused when the game is finished.

### System lines during the game

Offline/back, skipped and kicked lines happen mid-game, where today's chat is
the detectives' room and Mr X's read-only panel. Builder's call after review:
in-game system lines are `game.chat` entries shaped like the lobby's
(`{n, system: True, name, color, text}`), delivered to **every** player,
Mr X included, and replayed by `chat_history`. Mr X's panel opens on its
first line if it is not open yet. `add_system_chat` already builds the shape.

### Lobby-time kick

- `host_kick` also works before the start: the seat is removed from the lobby
  and the device gets `rejoin_failed`. Chat line as above. Their colour and
  character become free again.

### Client (desktop; the phone spec inherits it)

- Turn banner shows `waiting_for` when set, with a small "reconnecting" state
  on the player's own screen while their socket is re-establishing.
- Roster rows (lobby and game) gain, for the host only, a **skip** button on
  the current player's row and a **kick** button on every other row, both
  behind a confirm. Non-hosts see nothing new.
- Roster rows gain, for the host only, a **make host** action; the host's own
  row shows the host badge as today. For everyone else, the host's row shows
  **take the controls** once `host_offline_since` passes 60 s.
- Join form after start: shown when the game has started and at least one
  seat is offline, listing those seats, titled `strings.reclaim_title`
  `"Back on a new phone? Pick your seat"`.
- Kicked marker: dimmed, no name tooltip change. Ledger column greyed.

### Strings added to both theme files

`waiting_for, seat_taken, seat_moved, back_new_phone, only_host,
take_host, skipped_by_host, kicked_by_host, kicked_tag, win_kicked_mrx,
win_no_detectives, cannot_kick_self, reclaim_title, reconnecting`. Psych versions use "the suspect" / "the SBPD".

## What is left to the builder

- Whether `HOST_GRACE` and `OFFLINE_GRACE` are one constant or two (they are
  the same number; two names keeps the tests readable).
- Exactly how the grace timers are bound so a stale timer never fires for a
  later disconnect. The sid-bound pattern from `_delayed_offline` is the
  model.
- The confirm dialogs' wording.
- Whether kicked players appear in the replay (they should: their trail is
  history).

## Context

Order agreed with the user on 2026-12-24: (1) this spec; (2) a single
`avatar` renderer so every surface draws a player the same way, ready for
character headshots the user is producing; (3) the TV spectator page
`/table`; (4) the phone layout, one page that reshapes below ~700px into
five bottom tabs, with home-screen install, `.local` address preference and
a README note on reserving the Mac's IP; (5) headshots when the image set is
ready. Mockups for (4) are in `.superpowers/brainstorm/`.
