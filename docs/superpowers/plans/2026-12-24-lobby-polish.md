# Lobby and Chat Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** System lines in the lobby chat, a red/green readiness Start button, server-side colour nudging so no two players look alike, @mentions and typing dots in both chats.

**Architecture:** Server-authoritative colour and system lines in `game.py` / `app.py`; chat text stays plain on the wire and the client renders mentions. Typing is a stateless relay that reuses the chat recipient rules. All UI is vanilla JS in `templates/index.html` plus CSS.

**Tech Stack:** Flask-SocketIO, Python `unittest`, vanilla JS, `node --check` for the template.

**Spec:** `docs/superpowers/specs/2026-12-24-lobby-polish-design.md`

## Global Constraints

- Delta-E threshold `TOO_CLOSE = 45.0` (CIE76), same as the page's `revealXColor`.
- Hue walk step 15°, alternating +/-; low-saturation (< 0.15) picks get S = 0.6 first; lightness fallbacks 0.35 then 0.65.
- Lobby chat keeps the last `LOBBY_CHAT_KEEP = 100` entries, system lines included; carried into rematch.
- `OFFLINE_GRACE = 5.0` seconds before "went offline".
- Chat text ≤ `CHAT_MAX = 280`, plain on the wire.
- Typing events: client sends at most one per 2 s; indicator expires 3 s after the last one.
- Mr X never receives `typing` for the game chat.
- Tests run from the worktree: `./venv/bin/python -m unittest discover -s tests -t .` (venv is at `../scotland_pYard/venv`; use `/Users/cnelson/sandbox/scotland_pYard/venv/bin/python`).

## Review Focus

1. A player who picks the exact colour of another seat must end up visibly different (Task 1 test: identical colour ≥ 45 apart after nudge).
2. A page refresh must not produce "went offline" / "is back" lines (Task 3 test: rejoin before the grace check → no lines).
3. Mr X must never receive detectives' typing (Task 6 test).
4. A mention of a name with a space ("Carlton Lassiter") must colour the whole name (Task 5 node test).
5. An `@word` that matches no player must render as plain text, not break the message (Task 5 node test).

---

### Task 1: Colour distance and nudge functions

**Files:**
- Modify: `game.py` (module level, near `copy_options`)
- Test: `tests/test_lobby.py`

**Interfaces:**
- Produces: `color_distance(a: str, b: str) -> float` (CIE76 delta-E of two `#rrggbb` strings), `TOO_CLOSE: float = 45.0`, `distinct_color(wanted: str, taken: list[str]) -> str` (returns lowercase `#rrggbb`).

- [ ] **Step 1: Write the failing tests** in `tests/test_lobby.py`:

```python
from game import color_distance, distinct_color, TOO_CLOSE

class ColorNudgeTest(unittest.TestCase):
    def test_distance_matches_the_page(self):
        self.assertAlmostEqual(color_distance('#000000', '#ffffff'), 100.0, places=0)
        self.assertEqual(color_distance('#e3b23c', '#e3b23c'), 0.0)

    def test_distinct_colour_is_left_alone(self):
        self.assertEqual(distinct_color('#e3b23c', ['#1144cc']), '#e3b23c')

    def test_identical_colour_is_moved_far_enough(self):
        got = distinct_color('#e3b23c', ['#e3b23c'])
        self.assertNotEqual(got, '#e3b23c')
        self.assertGreaterEqual(color_distance(got, '#e3b23c'), TOO_CLOSE)

    def test_result_clears_every_taken_colour(self):
        taken = ['#e3b23c', '#ff0000', '#00aa00', '#0000ff', '#ff00ff']
        got = distinct_color('#ff2200', taken)
        for t in taken:
            self.assertGreaterEqual(color_distance(got, t), TOO_CLOSE)

    def test_grey_pick_becomes_a_colour(self):
        got = distinct_color('#808080', ['#808080'])
        self.assertGreaterEqual(color_distance(got, '#808080'), TOO_CLOSE)

    def test_empty_taken_list(self):
        self.assertEqual(distinct_color('#ABCDEF', []), '#abcdef')
```

- [ ] **Step 2: Run** `./venv/bin/python -m unittest tests.test_lobby.ColorNudgeTest -v` → FAIL (ImportError).
- [ ] **Step 3: Implement** in `game.py`: `_lab(hex) -> (L, a, b)` porting the page's `labOf` (sRGB → XYZ with D65 whitepoint 0.95047/1/1.08883, `f(v) = cbrt(v) if v > 0.008856 else 7.787*v + 16/116`), `color_distance`, and `distinct_color` using `colorsys.rgb_to_hls` / `hls_to_rgb`: candidates = wanted, then for k in 1..12: hue ± 15°·k at (S', L), then the same walk at L = 0.35, then L = 0.65; return the first candidate ≥ `TOO_CLOSE` from all of `taken`, else the candidate with the largest minimum distance.
- [ ] **Step 4: Run** the test → PASS. Run the full suite → all pass.
- [ ] **Step 5: Commit** `feat: colour distance and nudge`.

### Task 2: Nudge on join and on colour change

**Files:**
- Modify: `game.py` (`add_to_lobby`, `set_color`), `app.py` (`handle_join_lobby`, `handle_color_change`)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`

**Interfaces:**
- Consumes: `distinct_color` (Task 1).
- Produces: `Game.set_color(sid, color) -> str` (colour stored); `add_to_lobby` stores the nudged colour; socket event `color_adjusted {color}` to the requester, emitted after `lobby_updated`.

- [ ] **Step 1: Tests.** In `tests/test_lobby.py` add to `ColorNudgeTest`:

```python
    def test_join_with_a_taken_colour_is_nudged(self):
        g = Game()
        g.add_to_lobby('Craig', 's1', '#e3b23c')
        e = g.add_to_lobby('Dana', 's2', '#e3b23c')
        self.assertGreaterEqual(color_distance(e['color'], '#e3b23c'), TOO_CLOSE)

    def test_set_color_returns_the_stored_colour(self):
        g = Game()
        g.add_to_lobby('Craig', 's1', '#e3b23c')
        g.add_to_lobby('Dana', 's2', '#1144cc')
        got = g.set_color('s2', '#e3b23c')
        self.assertEqual(got, g._lobby_entry('s2')['color'])
        self.assertGreaterEqual(color_distance(got, '#e3b23c'), TOO_CLOSE)

    def test_own_colour_does_not_count_as_taken(self):
        g = Game()
        g.add_to_lobby('Craig', 's1', '#e3b23c')
        self.assertEqual(g.set_color('s1', '#e3b23c'), '#e3b23c')

    def test_offline_seats_still_count(self):
        g = Game()
        g.add_to_lobby('Craig', 's1', '#e3b23c')
        g.set_online('s1', False)
        e = g.add_to_lobby('Dana', 's2', '#e3b23c')
        self.assertNotEqual(e['color'], '#e3b23c')
```

In `tests/test_app_lobby.py` add `class ColorAdjustSocketTest(LobbySocketTest)`:

```python
    def test_colliding_join_gets_color_adjusted_after_lobby(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig', '#e3b23c')
        c2.emit('join_lobby', {'name': 'Dana', 'color': '#e3b23c'})
        names = [e['name'] for e in c2.get_received()]
        self.assertIn('color_adjusted', names)
        self.assertLess(names.index('lobby_updated'), names.index('color_adjusted'))

    def test_distinct_join_gets_no_adjustment(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig', '#e3b23c')
        c2.emit('join_lobby', {'name': 'Dana', 'color': '#1144cc'})
        self.assertEqual(events(c2.get_received(), 'color_adjusted'), [])

    def test_color_change_mid_game_updates_the_player_with_the_stored_colour(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig', '#e3b23c'); self.join(c2, 'Dana', '#1144cc')
        c1.emit('claim_mrx', {}); c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        c2.emit('color_change', {'color': '#e3b23c'})
        adj = events(c2.get_received(), 'color_adjusted')[0]['color']
        self.assertEqual(appmod.game.players[1].color, adj)
        self.assertNotEqual(adj, '#e3b23c')
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `add_to_lobby`: `color = distinct_color(color, [e['color'] for e in self.lobby])`. `set_color`: taken = other entries' colours; store and return `distinct_color(...)`; return `color` unchanged if no entry. `handle_join_lobby`: after `broadcast_lobby()`, if `entry['color'] != data['color'].lower()` emit `color_adjusted {'color': entry['color']}` to the sid. `handle_color_change`: `stored = game.set_color(...)`; `p.color = stored`; `broadcast_lobby()`; emit `color_adjusted` if `stored != data['color'].lower()`.
- [ ] **Step 4: Run** suite → PASS.
- [ ] **Step 5: Commit** `feat: nudge colliding colours on join and change`.

### Task 3: System lines in the lobby chat

**Files:**
- Modify: `game.py` (`add_system_chat`, `ready_summary`), `app.py` (`handle_join_lobby`, `handle_claim_mrx`, `handle_disconnect`, `handle_rejoin`, new `announce_offline_if_still`, `OFFLINE_GRACE`)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`

**Interfaces:**
- Produces: `Game.add_system_chat(name: str, color: str, text: str) -> dict` returning `{'n', 'system': True, 'name', 'color', 'text'}`; `Game.set_mrx(sid) -> bool` (True if the role changed); `Game.ready_summary()` counts online seats only; `app.OFFLINE_GRACE: float`; `app.announce_offline_if_still(token: str) -> None`.

- [ ] **Step 1: Tests.** `tests/test_lobby.py`:

```python
class SystemChatTest(unittest.TestCase):
    def test_entry_shape(self):
        g = Game()
        msg = g.add_system_chat('Craig', '#111111', 'joined the lobby')
        self.assertEqual(msg, {'n': 1, 'system': True, 'name': 'Craig', 'color': '#111111', 'text': 'joined the lobby'})
        self.assertEqual(g.lobby_chat, [msg])

    def test_system_lines_share_the_cap_and_rematch(self):
        g = Game()
        g.add_to_lobby('Craig', 's1', '#111111')
        g.add_system_chat('Craig', '#111111', 'joined the lobby')
        g.add_lobby_chat('s1', 'hi')
        self.assertEqual(len(g.fresh_for_rematch().lobby_chat), 2)

    def test_set_mrx_reports_whether_anything_changed(self):
        g = Game()
        g.add_to_lobby('Craig', 's1', '#111111')
        self.assertTrue(g.set_mrx('s1'))
        self.assertFalse(g.set_mrx('s1'))

class ReadySummaryTest(unittest.TestCase):
    def test_offline_seats_are_not_counted(self):
        g = Game()
        g.add_to_lobby('Craig', 's1', '#111111'); g.add_to_lobby('Dana', 's2', '#222222')
        g.set_ready('s1', True); g.set_online('s2', False)
        self.assertEqual(g.ready_summary(), (1, 1))
```

`tests/test_app_lobby.py`, `class SystemChatSocketTest(LobbySocketTest)` with `setUp` also setting `appmod.OFFLINE_GRACE = 0` and `tearDown` restoring 5.0:

```python
    def sys_lines(self, received):
        return [(m['name'], m['text']) for m in events(received, 'lobby_chat') if m.get('system')]

    def test_join_announces(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        c2.emit('join_lobby', {'name': 'Dana', 'color': '#1144cc'})
        self.assertIn(('Dana', 'joined the lobby'), self.sys_lines(c1.get_received()))

    def test_claiming_mrx_announces_once(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c1.emit('claim_mrx', {}); c1.emit('claim_mrx', {})
        self.assertEqual(self.sys_lines(c2.get_received()), [('Craig', 'is now Mr X')])

    def test_offline_then_back(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); rec = self.join(c2, 'Dana')
        token = events(rec, 'you_joined')[0]['token']
        c2.disconnect()
        self.assertIn(('Dana', 'went offline'), self.sys_lines(c1.get_received()))
        c3 = self.connect(); c3.emit('rejoin', {'token': token})
        self.assertIn(('Dana', 'is back'), self.sys_lines(c1.get_received()))

    def test_quick_refresh_says_nothing(self):
        appmod.OFFLINE_GRACE = 5.0
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); rec = self.join(c2, 'Dana')
        token = events(rec, 'you_joined')[0]['token']
        c2.disconnect()
        c3 = self.connect(); c3.emit('rejoin', {'token': token})
        appmod.announce_offline_if_still(token)      # the grace timer firing late
        self.assertEqual(self.sys_lines(c1.get_received()), [])
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `game.py`: `add_system_chat` appends and trims like `add_lobby_chat`; `set_mrx` returns whether any entry's role changed; `ready_summary` filters `e['online']`. `app.py`: `OFFLINE_GRACE = 5.0`; `def system_line(entry, text)`: `socketio.emit('lobby_chat', game.add_system_chat(entry['name'], entry['color'], text))` (works outside a request too). `announce_offline_if_still(token)`: `e = game.entry_for_token(token)`; if `e` and not `e['online']` and not `game.started` and not `e.get('offline_announced')`: set the flag and `system_line(e, 'went offline')`. `handle_disconnect`: after `set_online(False)`, if not started: if `OFFLINE_GRACE <= 0` call directly, else `socketio.start_background_task(_delayed_offline, token)` where `_delayed_offline` does `socketio.sleep(OFFLINE_GRACE)` then the call. `handle_rejoin`: capture `entry = game.entry_for_token(token)` before `rebind`; after a successful rebind, if not started and `entry.pop('offline_announced', None)`: `system_line(entry, 'is back')`. `handle_join_lobby`: `system_line(entry, 'joined the lobby')` after `broadcast_lobby()`. `handle_claim_mrx`: `if game.set_mrx(target): system_line(game._lobby_entry(target), 'is now Mr X')`.
- [ ] **Step 4: Run** suite → PASS.
- [ ] **Step 5: Commit** `feat: lobby chat narrates joins, Mr X and presence`.

### Task 4: Client: system lines, colour notice, start button colour

**Files:**
- Modify: `templates/index.html` (`appendLobbyChat`, `renderLobby`, new `socket.on('color_adjusted')`, `addLocalSystemLine`), `static/css/game.css`, `static/css/playerLobby.css`

**Interfaces:**
- Consumes: `lobby_chat` events with `system: true`, `color_adjusted {color}`, `lobby_updated.ready = [n_ready_online, n_online]`.

- [ ] **Step 1: Implement.** `appendLobbyChat(msg)`: if `msg.system`, build `div.msg.system` with `span.who` (name, `style.color = msg.color`) and `span.text` (` ` + msg.text); return. `addLocalSystemLine(text)`: appends a `div.msg.system.local` with just the text to `#lobbyChatLog` (not stored). `socket.on('color_adjusted', d => { player_color = d.color; set `#playerColor` and the lobby picker (if present) to d.color; applyMyColor(d.color); if (document.body.classList.contains('in-game')) set `#moveHint` text else addLocalSystemLine('Your colour was adjusted to stay distinct from the others'); })`. In `renderLobby`: `startBtn.classList.toggle('all-ready', !!data.ready && data.ready[1] > 0 && data.ready[0] === data.ready[1])`.
  CSS: `.msg.system { font-style: italic; opacity: .8; background: transparent; }`, `.msg.system .who { font-weight: 600; }`; `#startGameButton:not(:disabled) { background: <red from theme>; }` `#startGameButton.all-ready:not(:disabled) { background: <green>; }` using existing theme tokens where available (check `theme.css` for `--` reds/greens; else `#b3261e` / `#2e7d32`).
- [ ] **Step 2: Verify.** Extract the inline script and `node --check` it (see Task 5's test; run it manually here). Headless screenshot via the existing stub harness in the scratchpad (`shot_lobbyhost2` pattern) showing a system line, the red button, then the green button.
- [ ] **Step 3: Commit** `feat: system lines, colour notice and readiness colour in the lobby`.

### Task 5: @mentions in both chats

**Files:**
- Modify: `templates/index.html` (new `renderChatText`, `attachMentions`, popup markup), `static/css/game.css`
- Create: `tests/test_template_js.py`

**Interfaces:**
- Produces (JS): `renderChatText(text, names)` → `DocumentFragment`, where `names = [{name, color}]`; `mentionSpans(text, names)` → `[{text, color|null}]` (pure tokenizer the test exercises); `attachMentions(inputEl, namesFn)`.

- [ ] **Step 1: Write the failing test** `tests/test_template_js.py`:

```python
import re, shutil, subprocess, unittest, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
NODE = shutil.which('node')

def inline_script():
    html = (ROOT / 'templates' / 'index.html').read_text()
    body = max(re.findall(r'<script>(.*?)</script>', html, re.S), key=len)
    return re.sub(r'\{\{.*?\}\}', 'null', body)   # Jinja values become null

@unittest.skipUnless(NODE, 'node not installed')
class TemplateJsTest(unittest.TestCase):
    def test_inline_script_parses(self):
        r = subprocess.run([NODE, '--check', '-'], input=inline_script(), text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def tokens(self, text):
        src = inline_script()
        fn = re.search(r'function mentionSpans\(.*?\n        \}\n', src, re.S).group(0)
        js = fn + "\nconst names=[{name:'Dad',color:'#111111'},{name:'Carlton Lassiter',color:'#222222'},{name:'Carl',color:'#333333'}];" \
             + f"\nconsole.log(JSON.stringify(mentionSpans({text!r}, names)));"
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        import json; return json.loads(r.stdout)

    def test_longest_name_wins_and_keeps_spaces(self):
        self.assertEqual(self.tokens('hey @Carlton Lassiter go'),
                         [{'text': 'hey ', 'color': None}, {'text': '@Carlton Lassiter', 'color': '#222222'}, {'text': ' go', 'color': None}])

    def test_case_insensitive(self):
        self.assertEqual(self.tokens('@dad?')[0], {'text': '@Dad', 'color': '#111111'})

    def test_unknown_mention_is_plain(self):
        self.assertEqual(self.tokens('@nobody hi'), [{'text': '@nobody hi', 'color': None}])
```

- [ ] **Step 2: Run** `./venv/bin/python -m unittest tests.test_template_js -v` → the parse test passes, the tokenizer tests FAIL (function missing).
- [ ] **Step 3: Implement** in the template. `mentionSpans(text, names)`: sort names longest first; scan; at each `@`, find the first name such that `text.substr(i+1, name.length).toLowerCase() === name.toLowerCase()` and the following char is end, space or punctuation; emit the canonical `@Name` with its colour; merge adjacent plain runs. `renderChatText` turns spans into text nodes / `span.mention` (bold, `style.color`). Use it in `appendChat` and `appendLobbyChat` for the `.text` span. `attachMentions(input, namesFn)`: one shared `div#mentionPopup` (position absolute, `ul`); on `input`/`keyup`, take text up to `selectionStart`, match `/@([^@]*)$/`, filter names by case-insensitive prefix of the partial, show up to 8 with a colour dot; ArrowUp/Down move, Enter/Tab pick (preventDefault), Escape/blur hide; picking splices `@Name ` in place of `@partial` and moves the caret after it. Wire: lobby input with `() => lastLobby.lobby.map(e => ({name: e.name, color: e.color}))`, game input with `() => Object.values(players)`.
  CSS: `.mention { font-weight: 700; }`, `#mentionPopup` dark card, `li.active` highlighted, `.dot` 10px circle.
- [ ] **Step 4: Run** `tests.test_template_js` → PASS; full suite → PASS.
- [ ] **Step 5: Verify** with a headless screenshot of the popup open and a rendered mention.
- [ ] **Step 6: Commit** `feat: @mentions with a name popup in both chats`.

### Task 6: Typing relay (server)

**Files:**
- Modify: `app.py` (new `handle_typing`), `game.py` (`typing_recipients`)
- Test: `tests/test_app_lobby.py`

**Interfaces:**
- Produces: socket event `typing` in: `{chat: 'lobby'|'game'}`; out: `{name, color, chat}`. `Game.typing_recipients(player) -> list[Player]` = every detective except `player`.

- [ ] **Step 1: Tests**, `class TypingSocketTest(ChatSocketTest)`:

```python
    def test_lobby_typing_reaches_everyone_but_the_typist(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('typing', {'chat': 'lobby'})
        self.assertEqual(events(c1.get_received(), 'typing'), [{'name': 'Dana', 'color': '#ff0000', 'chat': 'lobby'}])
        self.assertEqual(events(c2.get_received(), 'typing'), [])
        self.assertEqual(events(c3.get_received(), 'typing')[0]['name'], 'Dana')   # spectator hears, like lobby chat

    def test_game_typing_reaches_detectives_never_mrx(self):
        mrx, dana, sam = self.start_three()
        dana.emit('typing', {'chat': 'game'})
        self.assertEqual(events(sam.get_received(), 'typing')[0]['chat'], 'game')
        self.assertEqual(events(mrx.get_received(), 'typing'), [])
        self.assertEqual(events(dana.get_received(), 'typing'), [])

    def test_mrx_typing_in_game_chat_is_rejected(self):
        mrx, dana, sam = self.start_three()
        mrx.emit('typing', {'chat': 'game'})
        self.assertTrue(events(mrx.get_received(), 'action_rejected'))
        self.assertEqual(events(dana.get_received(), 'typing'), [])

    def test_unseated_or_wrong_phase_typing_is_ignored(self):
        c1 = self.connect()
        c1.emit('typing', {'chat': 'lobby'})
        self.assertEqual(events(c1.get_received(), 'typing'), [])
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `handle_typing(data)`: `chat = (data or {}).get('chat')`. Lobby: require seated and not started, else return silently; `emit('typing', {...}, broadcast=True, include_self=False)`. Game: `p = game.player_for_sid(...)`; if not started or p None → return; if `p.mrx` → `reject(...)`; else emit to each of `game.typing_recipients(p)`.
- [ ] **Step 4: Run** suite → PASS.
- [ ] **Step 5: Commit** `feat: typing relay for both chats`.

### Task 7: Typing dots (client)

**Files:**
- Modify: `templates/index.html` (`attachTyping`, `socket.on('typing')`, markup `div.typing` under each log), `static/css/game.css`

- [ ] **Step 1: Implement.** Markup: `<div id="lobbyTyping" class="typing"></div>` after `#lobbyChatLog`, `<div id="chatTyping" class="typing"></div>` after `#chatLog`. `attachTyping(input, chat)`: on `input`, if value non-empty and `Date.now() - lastSent[chat] > 2000`, emit `typing {chat}`. `typers = {lobby: {}, game: {}}`; `socket.on('typing', d => { typers[d.chat][d.name] = {color: d.color, until: Date.now() + 3000}; renderTyping(d.chat); })`; `setInterval(sweepTyping, 500)` drops expired and re-renders. `renderTyping(chat)`: names sorted; 0 → empty; 1 → "Dad is typing"; 2 → "Dad and Sam are typing"; ≥3 → "3 people are typing"; each name a coloured `span.who`; trailing `span.dots` with three `i` elements. CSS: `.typing { min-height: 1.2em; font-size: .85em; opacity: .8; font-style: italic; }`, dots animate with `@keyframes blink` staggered 0/.2/.4 s.
- [ ] **Step 2: Verify** `node --check` via `tests.test_template_js`; headless screenshot with a fake `typing` event showing "Dad is typing…".
- [ ] **Step 3: Commit** `feat: typing dots in both chats`.

### Task 8: Docs and wrap-up

**Files:**
- Modify: `README.md` (lobby chat section: system lines, mentions, typing; colours: nudge)

- [ ] **Step 1:** Add the four behaviours to the README in the existing lobby/chat sections.
- [ ] **Step 2:** Run the full suite → all pass; `git log --oneline main..lobby-polish` shows one commit per task.
- [ ] **Step 3: Commit** `docs: lobby polish`.
