# Presence and Host Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A dropped phone never costs anyone a seat; reconnecting puts a player straight back; the host is one sticky person with skip and kick as the only ways a player is ever passed over or removed.

**Architecture:** All rules live in `game.py` (`Game` keeps `host_token`, per-seat `offline_since`, `Player.active`) with one socket handler per host action in `app.py`. The client only renders what the server says: a `waiting_for` name in the positions payload, a `host_offline_since` age in the lobby payload, `active` flags on players, and system lines that now also flow through the in-game chat.

**Tech Stack:** Python 3.11, Flask, Flask-SocketIO (`socketio.test_client`), unittest, Jinja template with inline JS checked by `node --check` through `tests/test_template_js.py`.

**Spec:** `docs/superpowers/specs/2026-12-24-presence-and-host-design.md`

## Global Constraints

- Work in `/Users/cnelson/sandbox/scotland_pYard-dev` on branch `presence`; never touch the live checkout. Merge only when the user says so.
- Test command for every task, from the worktree root: `/Users/cnelson/sandbox/scotland_pYard/venv/bin/python -m unittest discover -s tests -t .` (currently 423 green).
- The game never removes, skips or demotes a player without a host's event. The only automatic skip is the existing "no legal move" branch in `initiate_turn`.
- Every player-facing string is a key in **both** `themes/scotland_yard.json` and `themes/psych.json` under `strings`; Psych wording says "the suspect" / "the SBPD" where the base says "Mr X" / "the detectives".
- `OFFLINE_GRACE = 60.0` and `HOST_GRACE = 60.0`, both module constants in `app.py`; tests set them to 0 as the existing `SystemChatSocketTest` does.
- Tokens are secrets: `lobby_state()` keeps stripping them. New payload fields never include a token.
- Commit trailer on every commit: `Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>`.

## Review Focus

1. Host offline and nobody has taken the controls: a non-host pressing Start, Skip or Kick is refused, not silently honoured. Test in Task 4.
2. A seat reclaimed during that player's own turn: the new device receives `your_turn`, the old device can no longer move. Test in Task 3.
3. Kicking the player whose turn it is advances the turn at once, and a round with every detective kicked ends the game rather than looping. Test in Task 6.
4. After the game has started, a join with a name that is **not** an offline seat (a free Psych character, or a kicked seat's name) is still refused with "The game has already started". Test in Task 3.
5. Kicking the only Mr X in the lobby before the start: the seat goes, `can_start` reports no Mr X, no crash. Test in Task 6.

---

### Task 1: Seats survive the start; the banner knows who the room is waiting for

**Files:**
- Modify: `game.py` (`create_players_from_lobby`, `ready_summary`, new `player_online`, `waiting_for`)
- Modify: `app.py` (`positions_payload`, `handle_disconnect`, `handle_rejoin`)
- Modify: `themes/scotland_yard.json`, `themes/psych.json` (`strings.waiting_for`)
- Modify: `templates/index.html` (banner shows `waiting_for`)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`, `tests/test_template_js.py`

**Interfaces:**
- Produces: `Game.player_online(p) -> bool` (the lobby entry for `p.token` is online); `Game.waiting_for() -> str | None` (name of the current player if the game is started, not finished, and they are offline); `positions_payload()['waiting_for']`.

- [ ] **Step 1: Write the failing tests**

In `tests/test_lobby.py`, class `CreatePlayersFromLobbyTest`: replace the test that asserts offline seats are dropped with

```python
def test_offline_seats_still_get_a_player(self):
    self.game.set_online('s3', False)
    players = self.game.create_players_from_lobby()
    self.assertEqual(sorted(p.name for p in players), ['Craig', 'Dana', 'Dee'])
    self.assertFalse(self.game.player_online(self.game.player_for_token(self.game._lobby_entry('s3')['token'])))
```

In `ReadySummaryTest`: offline seats now count: with three seats, one offline and two ready, `ready_summary()` is `(2, 3)`.

New in `tests/test_lobby.py`:

```python
class WaitingForTest(unittest.TestCase):
    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111'); self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.set_mrx('s1'); self.game.create_players_from_lobby()

    def test_none_while_everyone_is_online(self):
        self.assertIsNone(self.game.waiting_for())

    def test_names_the_current_player_when_offline(self):
        self.game.set_online('s1', False)          # Mr X moves first
        self.assertEqual(self.game.waiting_for(), 'Craig')

    def test_not_the_other_player(self):
        self.game.set_online('s2', False)
        self.assertIsNone(self.game.waiting_for())
```

In `tests/test_app_lobby.py`: rename/replace `test_offline_detective_is_dropped_at_start` with `test_offline_detective_keeps_a_seat_at_start` asserting `len(appmod.game.players) == 3` after a start with one detective disconnected, and `can_start` is True with an offline detective. Add to `PositionsSocketTest`:

```python
def test_positions_carry_waiting_for_when_current_player_is_offline(self):
    # start a game with c1 as Mr X; disconnect c1; c2 gets positions with waiting_for == Mr X's name
```

and `test_positions_waiting_for_is_null_when_everyone_is_online`.

In `tests/test_template_js.py`, `TemplateJsTest`: `test_banner_uses_waiting_for` asserts the inline script contains `data.waiting_for` and `THEME.strings.waiting_for`.

- [ ] **Step 2: Run them, expect failures**

Run: the test command. Expected: FAIL/ERROR for the new tests (`waiting_for` not defined, players dropped, strings missing).

- [ ] **Step 3: Implement**

`game.py`: `create_players_from_lobby` no longer filters `self.lobby`. `ready_summary` counts every seat. Add `player_online(self, p)` and `waiting_for(self)`.

`app.py`: `positions_payload()` adds `'waiting_for': game.waiting_for()`. In `handle_disconnect` and `handle_rejoin`, when `game.started`, call `send_positions()` after `broadcast_lobby()` (use `socketio.emit` form if outside a request context).

Themes: `waiting_for: "Waiting for {name} to reconnect"` in both files.

Client: in the `positions` handler, if `data.waiting_for` set the banner hint to `THEME.strings.waiting_for.replace('{name}', data.waiting_for)`; otherwise restore the normal hint (keep `setBanner` signature).

- [ ] **Step 4: Run the suite** — Expected: all green.

- [ ] **Step 5: Commit** — `feat: seats survive the start; banner names who the room waits for`

---

### Task 2: Sixty-second grace, and system lines reach the game chat

**Files:**
- Modify: `app.py` (`OFFLINE_GRACE`, `system_line`, `announce_offline_if_still`, `handle_disconnect`, `handle_rejoin`)
- Modify: `game.py` (`add_game_system_line`, `chat_for`, `chat_recipients`)
- Modify: `templates/index.html` (game chat renders `system` entries; Mr X panel opens on one)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`, `tests/test_template_js.py`

**Interfaces:**
- Consumes: `add_system_chat(name, color, text)` shape from lobby polish.
- Produces: `Game.add_game_system_line(name, color, text) -> dict` appending `{n, system: True, name, color, text, to_mrx: True}` to `self.chat`; `app.system_line(entry, text)` posts to the lobby chat before the start and to the game chat after it (event `chat`, to every player).

- [ ] **Step 1: Write the failing tests**

`tests/test_lobby.py`, new `GameSystemLineTest`: `chat_for(mrx)` includes a game system line; `chat_recipients(line)` is every player; the line's `n` continues the chat numbering.

`tests/test_app_lobby.py`, `SystemChatSocketTest`: add `test_offline_after_start_is_announced_in_the_game_chat_to_everyone`: with `OFFLINE_GRACE = 0`, start a game, disconnect a detective; both Mr X's and the other detective's clients receive a `chat` event with `system: True` and text `'went offline'`. Add `test_default_grace_is_sixty_seconds`: `self.assertEqual(appmod.OFFLINE_GRACE, 60.0)` (read the module constant before the fixture zeroes it; place in a class that does not override it).

`tests/test_template_js.py`: the `appendChat` function body handles `msg.system` (assert the string `msg.system` occurs inside `function appendChat`), and the Mr X panel check uses `#chatLog .msg` which now matches system rows too (no new assertion needed beyond the above).

- [ ] **Step 2: Run, expect failures.**

- [ ] **Step 3: Implement**

`app.py`: `OFFLINE_GRACE = 60.0`. `system_line(entry, text)`: if `game.started`, `msg = game.add_game_system_line(...)` and `socketio.emit('chat', msg)` to each player's sid; else the existing lobby path. `announce_offline_if_still` drops its `not game.started` condition. `handle_disconnect` schedules the delayed offline in both phases. `handle_rejoin` posts `is back` in both phases.

Client: `appendChat` renders `msg.system` as `.msg.system` with the coloured name and italic text (mirror `appendSystemLine` from the lobby); `showChatPanel` for Mr X already opens when any `.msg` exists.

- [ ] **Step 4: Run the suite** — green.
- [ ] **Step 5: Commit** — `feat: one-minute offline grace; system lines reach the game chat`

---

### Task 3: Reclaim a seat from a new device

**Files:**
- Modify: `game.py` (`reclaim`, `free_names` unchanged, `add_to_lobby` unchanged)
- Modify: `app.py` (`handle_join_lobby`, new `handle_reclaim`, shared `_seat_moved(entry, old_sid)`)
- Modify: themes (`seat_taken`, `seat_moved`, `back_new_phone`, `reclaim_title`)
- Modify: `templates/index.html` (`renderJoinForm` lists offline seats after start; `rejoin_failed` shows the reason; offline names marked in the Psych dropdown)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`, `tests/test_template_js.py`

**Interfaces:**
- Produces: `Game.reclaim(name, sid, ip=None) -> (entry, old_sid) | (None, reason_key)` where `reason_key` is `'seat_taken'` (seat online) or `'unknown'` (no such seat). Rewrites `entry['token']` (new `secrets.token_urlsafe(16)`), `entry['sid']`, `entry['online'] = True`, `entry['ip']`; if `self.players` exist, the matching `Player.sid`/`.token` follow; if `entry['token']` was `host_token`, `host_token` follows (Task 4 adds `host_token`; until then this line is a no-op guarded by `getattr`).
- Produces: socket event `reclaim {name}`; `rejoin_failed {reason}` where reason is a theme string or `''`.

- [ ] **Step 1: Write the failing tests**

`tests/test_lobby.py`, new `ReclaimTest` (Scotland Yard, two seats, `s2` offline):
- `test_reclaim_moves_seat_and_rotates_token`: `entry, old = g.reclaim('Dana', 's9')`; `entry['sid'] == 's9'`; `old == 's2'`; `g.entry_for_token(old_token) is None`; `g.rebind(old_token, 'sX') is None`.
- `test_reclaim_refused_while_online`: `g.reclaim('Craig', 's9') == (None, 'seat_taken')`.
- `test_reclaim_unknown_name`: `== (None, 'unknown')`.
- `test_reclaim_mid_game_follows_the_player`: after `create_players_from_lobby`, reclaim rebinds `player_for_token(new)` and `player_for_sid('s9')` is Dana.

`tests/test_app_lobby.py`, new `ReclaimSocketTest(LobbySocketTest)`:
- `test_join_with_offline_name_in_lobby_is_a_reclaim`: join Craig, Dana; disconnect Dana's client; new client joins as `'Dana'`; lobby has two seats; new client gets `you_joined` with a token different from Dana's first; the system line is `'is back on a new phone'`.
- `test_join_with_online_name_is_refused`: a second 'Craig' gets `action_rejected`.
- `test_reclaim_after_start_gets_game_state_and_turn` (Review Focus 2): start with Dana as Mr X (moves first); disconnect Dana; new client emits `reclaim {'name': 'Dana'}`; it receives `your_turn`; the old client's `player_move` is rejected (its sid is nobody).
- `test_join_after_start_with_a_free_name_is_still_refused` (Review Focus 4): Psych game, started, new client joins as `'Gus'` (free, not a seat) → `action_rejected` 'The game has already started'.
- `test_displaced_device_is_told`: the old client receives `rejoin_failed` with `reason == THEMES['scotland_yard']['strings']['seat_moved']`.

`tests/test_template_js.py`: `renderJoinForm` references `data.started` and `entry.online === false` (offline list after start); the `rejoin_failed` handler references `data.reason`.

- [ ] **Step 2: Run, expect failures.**
- [ ] **Step 3: Implement**

`game.py`: `reclaim` as specified.

`app.py`: in `handle_join_lobby`, before the started check, look up `game._lobby_entry_by_name(name)`; if it exists and is offline, perform the reclaim path (`_seat_moved`: emit `rejoin_failed {reason: theme_string('seat_moved')}` to `old_sid`; emit `you_joined` to the new sid with the new token; `broadcast_lobby()`; `system_line(entry, theme_string('back_new_phone', name=entry['name']).replace(entry['name'] + ' ', '', 1))` — simpler: pass the bare text `'is back on a new phone'` through `system_line`, whose rendering prefixes the name; make `back_new_phone` the bare suffix in both themes; if started, `send_game_state(player)` and `send_positions()`). If it exists and is online, reject with `theme_string('seat_taken', name=name)`. Otherwise fall through to today's logic. `handle_reclaim(data)` calls the same path and rejects unknown names.

Client: `renderJoinForm`: when `data.started`, show the form only if any `entry.online === false`; the list is those names; title `THEME.strings.reclaim_title`; the join button sends `reclaim` instead of `join_lobby`. In the lobby, Psych dropdown adds offline seats after the free names, labelled `name + ' (offline)'`, value = name. `rejoin_failed` handler shows `data.reason` via `showMessage` if present.

Themes: `seat_taken: "{name} is still connected"`, `seat_moved: "Your seat moved to another phone"`, `back_new_phone: "is back on a new phone"`, `reclaim_title: "Back on a new phone? Pick your seat"`.

- [ ] **Step 4: Run the suite** — green.
- [ ] **Step 5: Commit** — `feat: reclaim your seat from a new phone, in the lobby or mid-game`

---

### Task 4: A sticky host

**Files:**
- Modify: `game.py` (`host_token`, `host_sid`, `set_online` timestamps, `host_offline_since`, `take_host`, `hand_host`, `fresh_for_rematch`, `reclaim` carries host)
- Modify: `app.py` (`HOST_GRACE`, `lobby_payload['host_offline_since']`, `handle_take_host`, `handle_hand_host`, `is_host`)
- Modify: themes (`only_host: "Only the host can do that"`, `take_host: "Take the controls"`, `make_host: "Make host"`, `host_still_here: "The host is still here"`, `not_seated: "That player is not in the game"`, `target_offline: "{name} is offline"`); the handlers map a reason key to `theme_string(key)`
- Modify: `templates/index.html` (roster: "make host" for the host, "take the controls" for others after the grace; a 5 s client tick re-renders the roster while the host is offline)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`, `tests/test_template_js.py`

**Interfaces:**
- Produces: `Game.host_token: str | None` (set by the first `add_to_lobby`); `Game.host_sid` property resolves it (`None` if the seat is offline or gone); `Game.set_online(sid, False)` stamps `entry['offline_since'] = time.time()`, `set_online(sid, True)` and `rebind` pop it; `Game.host_offline_since(now=None) -> float | None` seconds; `Game.take_host(sid, grace, now=None) -> (ok, reason_key)` with reasons `'host_still_here'` (host online or not yet past grace) or `'not_seated'`; `Game.hand_host(from_sid, target_sid) -> (ok, reason_key)` with `'only_host'`, `'not_seated'`, `'target_offline'`.
- Produces: events `take_host {}` and `hand_host {target_sid}`; `lobby_payload()['host_offline_since']` (seconds or null); `HOST_GRACE = 60.0`.

- [ ] **Step 1: Write the failing tests**

`tests/test_lobby.py`, new `StickyHostTest`:
- `test_host_is_the_first_seat_and_stays_while_offline`: two seats; `set_online('s1', False)`; `host_sid is None`; `set_online('s1', True)`; `host_sid == 's1'`.
- `test_take_host_needs_the_grace`: `take_host('s2', grace=60, now=t0+30) == (False, 'host_still_here')`; `take_host('s2', grace=60, now=t0+61) == (True, '')`; then `host_sid == 's2'` and after `set_online('s1', True)` it is still `'s2'`.
- `test_hand_host`: `hand_host('s1', 's2') == (True, '')`; `hand_host('s1', 's2')` again `== (False, 'only_host')`; handing to an offline seat is `'target_offline'`.
- `test_rematch_keeps_host` and `test_reclaim_carries_host` (reclaiming the host's seat on a new sid makes the new sid host).

`tests/test_app_lobby.py`: replace `test_host_passes_to_next_online_player_while_host_is_away` with `test_host_controls_do_not_pass_on_their_own` (host disconnects; `lobby_updated.host_sid is None`; the other client's `start_game` is `action_rejected` — Review Focus 1) and `test_take_host_after_grace` (with `appmod.HOST_GRACE = 0`: other client emits `take_host`; `you_joined`/`lobby_updated` show it as host; the old host reconnecting via `rejoin` gets `is_host: False`). Add `test_hand_host_socket`.

`tests/test_template_js.py`: the roster code references `host_offline_since` and emits `'take_host'` and `'hand_host'`.

- [ ] **Step 2: Run, expect failures** (including the removed first-online fallback breaking the old host test, which is why it is replaced).
- [ ] **Step 3: Implement** as the interfaces say. `is_host()` in `app.py` stays `request.sid == game.host_sid`. `lobby_payload` adds `host_offline_since`. The client shows **make host** (host only, on other online rows) and **take the controls** (non-hosts, on the host's row when `host_offline_since >= 60`), both `sy-btn small ghost`; a `setInterval` of 5 s calls `renderLobby(lastLobby)` while `lastLobby.host_offline_since !== null`, bumping the local age by the elapsed time.
- [ ] **Step 4: Run the suite** — green.
- [ ] **Step 5: Commit** — `feat: the host is sticky; controls pass only when someone takes or is handed them`

---

### Task 5: Host skip

**Files:**
- Modify: `game.py` (`skip_current`)
- Modify: `app.py` (`handle_host_skip`)
- Modify: themes (`skipped_by_host`)
- Modify: `templates/index.html` (host-only Skip button in the turn banner while someone else is to move)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`, `tests/test_template_js.py`

**Interfaces:**
- Produces: `Game.skip_current() -> Player` (records a skip for the current player, increments the turn, returns the skipped player); event `host_skip {}`.

- [ ] **Step 1: Write the failing tests**

`tests/test_lobby.py`: `test_skip_current_records_and_advances` (history gains `{'mode': 'skip'}` for index 0; `current_turn_index` becomes 1).

`tests/test_app_lobby.py`, new `HostToolsSocketTest(LobbySocketTest)`: `test_host_skip_advances_and_announces` (host skips Mr X's turn; the detective gets `your_turn`; everyone gets a `chat` system line `"skipped Yang's turn"` style text built from `skipped_by_host`); `test_non_host_cannot_skip` → `action_rejected`; `test_skip_refused_when_finished`.

`tests/test_template_js.py`: the script emits `'host_skip'`.

- [ ] **Step 2: Run, expect failures.**
- [ ] **Step 3: Implement.** `skipped_by_host: "{host} skipped {name}'s turn"`; the handler posts it through `add_game_system_line` with the skipped player's name/colour and text `theme_string('skipped_by_host', host=<host name>, name=<name>)` minus the leading name (keep `system_line`'s name-prefix convention: pass text `f"was skipped by {host}"`; make the theme string `skipped_by_host: "was skipped by {host}"`). Then `game.skip_current()`, `initiate_turn()`.
- [ ] **Step 4: Run the suite** — green.
- [ ] **Step 5: Commit** — `feat: the host can skip the current turn`

---

### Task 6: Host kick

**Files:**
- Modify: `player.py` (`active = True` on `Player`)
- Modify: `game.py` (`kick(player_index)`, `kick_lobby(sid)`, `increment_turn` skips inactive, `blocked_for` unchanged, `replay_payload` unchanged)
- Modify: `app.py` (`handle_host_kick`, `positions_payload` adds `active`, `initialize_ticket_grid` adds `active`)
- Modify: themes (`kicked_by_host`, `kicked_tag`, `win_kicked_mrx`, `win_no_detectives`, `cannot_kick_self`)
- Modify: `templates/index.html` (dimmed marker for inactive; greyed ledger column with the tag; host-only Kick buttons: roster rows in the lobby, ledger headers in the game; `confirm()` before sending)
- Modify: `static/css/game.css`, `static/css/playerLobby.css` (`.marker.inactive`, `.ledger .out`)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`, `tests/test_template_js.py`

**Interfaces:**
- Produces: `Player.active: bool`; `Game.kick(player_index) -> str` returning `'mrx'` (Mr X kicked), `'no_detectives'` (no active detective left) or `''`; after it the seat is gone from `self.lobby`, `p.active is False`, and if `player_index == current_turn_index` the turn has advanced; `Game.kick_lobby(sid) -> entry | None`; `increment_turn` passes over inactive players (if none are active, it returns without changing anything). Event `host_kick {player_index}` after start, `host_kick {sid}` before.

- [ ] **Step 1: Write the failing tests**

`tests/test_lobby.py`, new `KickTest` (three seats: Mr X + two detectives, started):
- `test_kick_freezes_the_piece`: kick detective index 2; `players[2].active is False`; `players[2].position` unchanged; `_lobby_entry` for their old sid is `None`; `rebind(old_token, 'x') is None`.
- `test_increment_skips_inactive`: with index 2 kicked, from index 1 `increment_turn()` lands on 0.
- `test_kick_current_advances_now` (Review Focus 3): make index 1 current, kick 1, `current_turn_index == 2`.
- `test_kick_mrx_returns_mrx`; `test_kick_last_detective_returns_no_detectives` (Review Focus 3, second half).
- `test_kick_lobby_removes_seat` and `test_kick_lobby_only_mrx_leaves_can_start_false` (Review Focus 5).
- Blocking: `tests/test_app_lobby.py` or `test_lobby.py`: a kicked detective's stop is still in `blocked_for(mrx)`.

`tests/test_app_lobby.py`, `HostToolsSocketTest`: `test_host_kick_announces_and_dims` (positions carry `active: False` for the kicked index; chat system line `kicked_by_host`; the kicked client receives `rejoin_failed`); `test_kick_mrx_ends_the_game` (`game_over` with `result == win_kicked_mrx` formatted); `test_kick_last_detective_ends_the_game`; `test_host_cannot_kick_self` → `action_rejected` with `cannot_kick_self`; `test_non_host_cannot_kick`; `test_lobby_kick_frees_the_character` (Psych: kicked 'Gus' is in `free_names('detective')` again).

`tests/test_template_js.py`: script emits `'host_kick'`, references `p.active === false` (or `active === false`) in `renderMarkers`/`buildLedger`, and calls `confirm(` before the kick emit.

- [ ] **Step 2: Run, expect failures.**
- [ ] **Step 3: Implement** per the interfaces. Theme strings: `kicked_by_host: "was removed from the game by {host}"`, `kicked_tag: "out"`, `win_kicked_mrx: "{name} left the game. The detectives win by default."` (Psych: "the SBPD win by default"), `win_no_detectives: "Nobody is left to chase. Mr X escapes."` (Psych: "The suspect walks."), `cannot_kick_self: "You can't remove yourself"`. The handler: refuse if not host, if finished, if target is self; before start `kick_lobby(sid)`; after start `outcome = game.kick(idx)`; `system_line`; emit `rejoin_failed {reason: ''}` to the kicked sid; `'mrx'` → `end_game(theme_string('win_kicked_mrx', name=...))`; `'no_detectives'` → `end_game(theme_string('win_no_detectives'))`; else `send_positions(); update_tickets(); initiate_turn()` when the current player changed, otherwise just the first two.
- [ ] **Step 4: Run the suite** — green.
- [ ] **Step 5: Commit** — `feat: the host can remove a player; a kicked detective's piece stays put`

---

### Task 7: Reconnecting marker, README

**Files:**
- Modify: `templates/index.html` (socket `disconnect`/`connect` handlers toggle a `.reconnecting` badge in the banner with `THEME.strings.reconnecting`)
- Modify: themes (`reconnecting: "reconnecting…"`)
- Modify: `README.md` (new "### Phones, dropped connections and the host" section: nobody is dropped; waiting banner; same-phone and new-phone reconnect; host never changes on its own, take/hand host; skip and kick, frozen piece)
- Modify: `docs/superpowers/specs/2026-12-24-presence-and-host-design.md` status line → built
- Test: `tests/test_template_js.py` (`socket.on('disconnect'` present and references `reconnecting`); `tests/test_theme.py` (these keys exist in both theme files: `waiting_for, seat_taken, seat_moved, back_new_phone, reclaim_title, only_host, take_host, make_host, host_still_here, not_seated, target_offline, skipped_by_host, kicked_by_host, kicked_tag, win_kicked_mrx, win_no_detectives, cannot_kick_self, reconnecting`)

- [ ] **Step 1: Write the failing tests** (`ThemeFilesTest.test_presence_strings_in_both_themes` with the full key list from the spec, plus the template assertion).
- [ ] **Step 2: Run, expect failures.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the suite** — green; also `node --check` passes via `TemplateJsTest`.
- [ ] **Step 5: Commit** — `docs: presence and host rules; reconnecting marker`
