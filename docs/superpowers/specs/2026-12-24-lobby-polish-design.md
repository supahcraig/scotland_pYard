# Lobby and chat polish — design

Date: 2026-12-24. Branch: `lobby-polish`. Builds on `main` at 1c7ac26.

## Intent

Make the lobby and the two chats feel like a real multiplayer room: the room
narrates who arrives and who is Mr X, the host can see at a glance when the
table is ready, two players can never end up with the same colour, people can
call each other out by name, and you can tell when somebody is mid-sentence.
Requested by the host after several family games.

## Goals

1. **System lines in the lobby chat**, italic, with no author, for: a player
   joining, a player going offline / coming back, someone becoming Mr X, and
   the host starting the game.
2. **Start button colour**: red while anyone seated and online is not ready,
   green once every online seat is ready. Clickability is unchanged (Mr X
   claimed, a detective online); red never blocks the host.
3. **No two players share a colour.** The free colour picker stays. When a
   colour is too close to another seated player's, the server nudges it to the
   nearest distinct colour and tells the player it did so.
4. **@mentions** in both chats: typing `@` pops a list of names to pick from;
   a mentioned name renders bold in that player's colour.
5. **Typing indicator** in both chats: "Dad is typing…" with animated dots.
   In the detectives' chat Mr X never sees it.

## Non-goals

- No change to who may read either chat.
- No colour palette, no colour picker redesign.
- No host kick, table host, or deploy work (parked separately).
- No mention notifications (sound, highlight of the recipient's screen).

## Anti-goals

- A typing indicator that leaks detective activity to Mr X.
- A colour nudge that leaves two players still indistinguishable.
- System lines that look like a player said them.

## Constraints

- Flask-SocketIO server, single `Game` in memory, vanilla JS in
  `templates/index.html`, no build step. Tests are `unittest`.
- Lobby chat history is kept (last 100) and carried into a rematch; system
  lines live in that same list.
- Chat text stays plain on the wire (≤ 280 chars); mention markup is applied
  only when rendering.

## Approaches considered for colour uniqueness

- **Fixed palette of swatches.** Can't collide, simplest, loses free choice.
- **Keep the picker, reject near-duplicates.** Full freedom, but the native
  picker fires while dragging so rejections feel jumpy.
- **Keep the picker, auto-nudge (chosen).** Smooth; the player may get a
  colour slightly off what they picked, so we tell them when it happens.

## Design

### Colour distance and nudge (server, `game.py`)

- Port the page's CIE76 delta-E (`labOf` / `deltaE`) to Python:
  `color_distance(hex_a, hex_b) -> float`.
- `TOO_CLOSE = 45.0`, the same threshold the page already uses for the
  reveal X.
- `distinct_color(wanted, taken) -> str`: if `wanted` is ≥ `TOO_CLOSE` from
  every colour in `taken`, return it unchanged. Otherwise walk the hue
  (HSL) in 15° steps alternating +/- from the wanted hue, same S and L, and
  return the first candidate ≥ `TOO_CLOSE` from all of `taken`. If a full
  circle fails, repeat with lightness moved toward 0.35 then 0.65. If that
  also fails (more than ~20 players), return the best candidate found.
- `add_to_lobby` and `set_color` both pass the colour through
  `distinct_color` against the other seated players' colours (offline seats
  count: they may come back). `set_color` returns the colour actually
  stored.
- `handle_color_change` and `handle_join_lobby` emit a private
  `color_adjusted {color}` to the player when the stored colour differs
  from the requested one. The client applies it to its picker and shows
  "Your colour was adjusted to stay distinct" via the existing message bar.
- Both the join picker and the lobby picker therefore work unchanged.

### System chat lines (server + client)

- `Game.add_system_chat(text)` appends `{n, system: True, text}` to
  `lobby_chat` (same 100-line cap, same rematch carry-over). Returns the
  entry.
- `app.py` emits it as a `lobby_chat` event (broadcast) from:
  - `join_lobby`: "*Name* joined the lobby"
  - `disconnect` (seated, not started): "*Name* went offline"
  - `rejoin` (not started, was offline): "*Name* is back"
  - `claim_mrx`: "*Name* is now Mr X" (only if the role actually changed)
  - `start_game`: "*Host* started the game"
- Client `appendLobbyChat` renders `msg.system` rows as `.msg.system`:
  italic, muted ink, no author span, text as given.

### Start button readiness colour (client)

- `ready_summary()` counts online seats only: `(ready & online, online)`.
- In `lobby_updated`, host side: `startBtn.classList.toggle('all-ready',
  ready[0] === ready[1] && ready[1] > 0)`. CSS: `#startGameButton` red
  background by default when enabled, green with `.all-ready`. Disabled
  keeps the current grey look.

### @mentions (client only)

- A shared helper `attachMentions(input, namesFn)` wired to both chat
  inputs. On `input`, if the text before the caret matches `/@([^@\s]*)$/`
  (or an `@` followed by a partial name with spaces, matched as a prefix
  against known names), show a popup `ul.mention-list` anchored under the
  input with the names that start with the partial, case-insensitive,
  each with its colour dot. Up/Down move, Enter/Tab/click pick, Esc closes.
  Picking replaces `@partial` with `@Name ` (name verbatim, may contain
  spaces).
- `namesFn` returns `[{name, color}]`: lobby entries for the lobby chat,
  `players` for the game chat.
- Rendering: `renderChatText(text, names) -> DocumentFragment`. Scan for
  `@` and try known names longest-first, case-insensitive, at that
  position; a match becomes `<span class="mention" style="color: …">@Name</span>`,
  everything else text nodes. Used by `appendChat` and `appendLobbyChat`
  instead of `textContent`.

### Typing indicator

- Client: on `input` in a chat box with non-empty text, emit
  `typing {chat: 'lobby' | 'game'}` at most once per 2 s; on send or when
  the box empties, stop (no stop event needed; indicators expire).
- Server `typing` handler: lobby → must be seated and not started, emit
  `typing {name, color, chat: 'lobby'}` to everyone but the sender;
  game → must be a seated detective and started, emit `typing {name, color,
  chat: 'game'}` to each other detective's sid (never Mr X), using the
  same recipient rule as `chat` without `to_mrx`.
- Client: `typers[chat] = {name → {color, until}}`; a line under each log
  `.typing` reads "Dad is typing", "Dad and PARKER are typing", "3 people
  are typing", with a three-dot CSS animation. Entries expire 3 s after
  their last event (a 500 ms interval sweeps them).

## Tests

- `tests/test_lobby.py`: `ColorNudgeTest` (identical colour is moved;
  distinct colour unchanged; result ≥ TOO_CLOSE from all taken; join and
  set_color both nudge; offline seats count), `SystemChatTest` (entry shape,
  cap, rematch carry-over), `ReadySummaryTest` (offline not counted).
- `tests/test_app_lobby.py`: system lines emitted on join / Mr X / start /
  offline / back; `color_adjusted` sent only when changed; typing routed to
  lobby minus sender; game typing reaches detectives, never Mr X, rejected
  from Mr X.
- `tests/test_board.py` / template test: `node --check` on the inline JS as
  the existing tests do; the mention tokenizer gets a small JS unit check
  run under node by extracting the function.

## Left to the builder

- Exact CSS values (reds/greens drawn from `buttons.css` palette, mention
  popup sizing, dot animation timing).
- Keyboard handling details in the popup.
- Whether the typing line reserves height or collapses (prefer reserved
  height so the log doesn't jump).
