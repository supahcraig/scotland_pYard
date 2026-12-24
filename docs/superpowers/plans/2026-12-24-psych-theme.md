# Psych Theme Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A data-driven theme system with two themes, Scotland Yard (unchanged look) and Psychland Yard (character dropdowns, renamed transport, Dateline green title, Shawn's visions).

**Architecture:** Theme JSON files in `themes/` merged over the Scotland Yard base at import; `Game.theme_id` chosen while the lobby is empty and carried in `lobby_payload` and the Jinja render. The template reads every setting word from `THEME`; the server formats its few strings from `game.theme['strings']`. Name lists, role renames and visions are server-side.

**Tech Stack:** Flask-SocketIO, `unittest`, vanilla JS, Jinja, one TTF.

**Spec:** `docs/superpowers/specs/2026-12-24-psych-theme-design.md`

## Global Constraints

- Theme ids: `scotland_yard` (default) and `psych`. Unknown id → rejected.
- Detective names: Shawn, Gus, Lassie, Jules, Chief Vick, Henry, Woody, Buzz, Declan, Mary Lightly, Mackintosh, Staley. Suspect names: Yang, Despereaux, Yin, Allison, The Mantis, Ewan, Uncle Jack.
- Modes (long / short): taxi On Foot / Foot; bus The Blueberry / Blueberry; underground Lassie's Cruiser / Cruiser; ferry Henry's Fishing Boat / Boat; incognito Pineapple / Pineapple; 2xMove Double Shot / 2x.
- Psych green `#7ac142`, dark `#5a9a2e`. Font family `Dateline`, file `static/fonts/Dateline Bold.ttf`, copied from `/Users/cnelson/Library/Fonts/Dateline Bold.ttf`.
- `shawns_gift` default True; 3 vision round-starts from `range(1, rounds)`; a vision is a `chat` entry with `vision: True`, `to_mrx: False`.
- Scotland Yard must render exactly today's words.
- Tests: `/Users/cnelson/sandbox/scotland_pYard/venv/bin/python -m unittest discover -s tests -t .` from the worktree.

## Review Focus

1. A Scotland Yard game must read exactly as before (Task 1 test compares the theme file to today's literals; Task 5 screenshot).
2. Two players must never hold the same character (Task 3 tests on join and rename).
3. A demoted suspect must get a detective name, preferably the one they had (Task 3 test).
4. A vision must never reach the suspect and must never fire at the very start of the game (Task 4 tests).
5. A Psych page must not flash London on load (Task 5: Jinja render carries `data-theme`, title, h1).

---

### Task 1: Theme files and loader

**Files:**
- Create: `themes/scotland_yard.json`, `themes/psych.json`
- Modify: `game.py` (module level + `Game.__init__`, `fresh_for_rematch`)
- Test: `tests/test_theme.py`

**Interfaces:**
- Produces: `THEMES: dict[str, dict]`, `DEFAULT_THEME = 'scotland_yard'`, `load_themes() -> dict`, `Game.theme_id: str`, `Game.theme` (property), `Game.set_theme(theme_id) -> (bool, str)` (refused when `self.lobby` non-empty or id unknown), `fresh_for_rematch` copies `theme_id`.

Theme keys (both files; Psych values from the spec, Scotland Yard values from today's template and server):
`id, title, tagline, city, roles{mrx, mrx_short, detective, detectives}, modes{6}, modes_short{6}, names{detectives, mrx} | null, strings{...}, visions[] (psych only), options{shawns_gift{label, player}} (psych only)`.
`strings` keys, with the Scotland Yard value: `join_placeholder` "Your name"; `roster_empty` "Nobody here yet. Enter a name to join."; `claim_mrx` "Play Mr X"; `make_mrx` "Make Mr X"; `mrx_badge` "Mr X"; `detective_badge` "Detective"; `you_are_mrx` "You are Mr X"; `detective_tickets` "Detective tickets"; `mrx_tickets` "Mr X tickets"; `revealed_on` "Mr X revealed on moves"; `travel_log` "Mr X travel log"; `chat_title` "Detectives"; `chat_title_mrx` "From the detectives"; `chat_placeholder` "Message the other detectives"; `also_tell` "Also tell Mr X"; `also_tell_title` "Off by default: Mr X will not see this message"; `seen_by` "seen by Mr X"; `chat_empty` "Nothing yet. Mr X cannot read this unless you tick the box."; `lobby_chat_empty` "Nothing yet. Everyone in the lobby sees this."; `marker_revealed` "{name} (Mr X) revealed"; `you_revealed` "You (Mr X), revealed to the detectives"; `you_mrx` "You (Mr X)"; `mrx_suffix` " (Mr X)"; `is_now_mrx` "is now Mr X"; `map_alt` "Map of London"; `how_to` [4 paragraphs, HTML allowed, today's text]; `win_caught` "Mr. X has been apprehended!"; `win_escaped` "Mr. X has eluded the authorities!"; `nobody_mrx` "Nobody has claimed Mr X yet"; `mrx_offline` "Mr X ({name}) is offline"; `need_detective` "Need at least one detective"; `only_host_mrx` "Only the host can assign Mr X to someone else"; `mrx_no_chat` "Mr X does not get to join the detectives' chat"; `occupied` "Stop {stop} is occupied by a detective."
Psych `visions`: 16 lines of 80s pop-culture psychic nonsense, none naming a stop, mode or direction.

- [ ] **Step 1: Write the failing tests** `tests/test_theme.py`:

```python
import unittest
from game import Game, THEMES, DEFAULT_THEME, load_themes

class ThemeFilesTest(unittest.TestCase):
    def test_both_themes_load(self):
        self.assertEqual(set(load_themes()), {'scotland_yard', 'psych'})

    def test_scotland_yard_reads_as_today(self):
        t = THEMES['scotland_yard']
        self.assertEqual(t['title'], 'Scotland Yard')
        self.assertEqual(t['tagline'], 'The hunt for Mr X across London')
        self.assertEqual(t['modes'], {'taxi': 'Taxi', 'bus': 'Bus', 'underground': 'Tube',
                                      'ferry': 'Ferry', 'incognito': 'Incognito', '2xMove': '2x'})
        self.assertIsNone(t['names'])
        self.assertEqual(t['strings']['win_caught'], 'Mr. X has been apprehended!')

    def test_psych_fills_every_key_and_adds_visions(self):
        sy, p = THEMES['scotland_yard'], THEMES['psych']
        self.assertEqual(set(p['strings']), set(sy['strings']))
        self.assertEqual(p['modes']['ferry'], "Henry's Fishing Boat")
        self.assertEqual(p['modes_short']['underground'], 'Cruiser')
        self.assertEqual(len(p['names']['detectives']), 12)
        self.assertEqual(len(p['names']['mrx']), 7)
        self.assertGreaterEqual(len(p['visions']), 12)
        self.assertEqual(p['options']['shawns_gift']['player'], 'Shawn')

    def test_missing_keys_fall_back_to_scotland_yard(self):
        merged = load_themes(extra={'tiny': {'id': 'tiny', 'title': 'Tiny'}})['tiny']
        self.assertEqual(merged['tagline'], THEMES['scotland_yard']['tagline'])
        self.assertEqual(merged['strings']['occupied'], THEMES['scotland_yard']['strings']['occupied'])

class ThemeChoiceTest(unittest.TestCase):
    def test_default_and_switch(self):
        g = Game()
        self.assertEqual(g.theme_id, DEFAULT_THEME)
        self.assertEqual(g.set_theme('psych'), (True, ''))
        self.assertEqual(g.theme['title'], 'psychland yard')

    def test_unknown_theme_refused(self):
        self.assertEqual(Game().set_theme('wes_anderson')[0], False)

    def test_locked_once_anyone_is_seated(self):
        g = Game(); g.add_to_lobby('Craig', 's1', '#111111')
        ok, reason = g.set_theme('psych')
        self.assertFalse(ok); self.assertIn('lobby', reason)

    def test_rematch_keeps_theme(self):
        g = Game(); g.set_theme('psych')
        self.assertEqual(g.fresh_for_rematch().theme_id, 'psych')
```

- [ ] **Step 2: Run** `tests.test_theme` → FAIL (ImportError).
- [ ] **Step 3: Implement.** Write both JSON files. In `game.py`: `THEME_DIR = os.path.join(os.path.dirname(__file__), 'themes')`; `_merge(base, over)` deep-merges dicts (lists and scalars replace); `load_themes(extra=None)` reads every `*.json`, merges each over `scotland_yard`, adds `extra` the same way; `THEMES = load_themes()`; `Game.__init__`: `self.theme_id = DEFAULT_THEME`; `theme` property; `set_theme`; `fresh_for_rematch`: `fresh.theme_id = self.theme_id`.
- [ ] **Step 4: Run** → PASS; full suite → PASS.
- [ ] **Step 5: Commit** `feat: theme files and loader`.

### Task 2: Server speaks the theme; theme chosen over the socket; first paint themed

**Files:**
- Modify: `app.py` (`socket()` route, `lobby_payload`, new `set_theme` handler, `reset_game`, `handle_claim_mrx`, `handle_chat`, `handle_typing`, `handle_move` occupied message, `end_game` callers), `game.py` (`can_start`), `templates/index.html` (Jinja: `<html data-theme>`, `<title>`, `h1`, `.tagline`, `const THEME = {{ theme|tojson }}`)
- Test: `tests/test_app_lobby.py`, `tests/test_lobby.py`

**Interfaces:**
- Produces: socket in `set_theme {theme}`; `lobby_payload()['theme']` = full theme dict; `Game.can_start()` reasons from `self.theme['strings']`; `app.theme_string(key, **fmt)` → `game.theme['strings'][key].format(**fmt)`.

- [ ] **Step 1: Tests.** `tests/test_lobby.py`:

```python
class ThemedStringsTest(unittest.TestCase):
    def test_can_start_reason_uses_theme_words(self):
        g = Game(); g.set_theme('psych')
        g.add_to_lobby('Shawn', 's1', '#111111')
        self.assertEqual(g.can_start()[1], 'Nobody has claimed the suspect yet')
```

`tests/test_app_lobby.py`, `class ThemeSocketTest(LobbySocketTest)`:

```python
    def test_theme_in_payload_and_switch_reskins_everyone(self):
        c1, c2 = self.connect(), self.connect()
        c1.emit('set_theme', {'theme': 'psych'})
        self.assertEqual(events(c2.get_received(), 'lobby_updated')[-1]['theme']['id'], 'psych')

    def test_theme_locks_after_first_join(self):
        c1 = self.connect(); self.join(c1, 'Craig')
        c1.emit('set_theme', {'theme': 'psych'})
        self.assertTrue(events(c1.get_received(), 'action_rejected'))
        self.assertEqual(appmod.game.theme_id, 'scotland_yard')

    def test_reset_keeps_theme(self):
        c1 = self.connect(); c1.emit('set_theme', {'theme': 'psych'}); self.join(c1, 'Shawn')
        c1.emit('reset_game', {}); c1.get_received()
        self.assertEqual(appmod.game.theme_id, 'psych')

    def test_index_is_rendered_in_the_theme(self):
        appmod.game.set_theme('psych')
        html = app.test_client().get('/').get_data(as_text=True)
        self.assertIn('data-theme="psych"', html)
        self.assertIn('<title>psychland yard</title>', html)
        self.assertIn('"Henry\'s Fishing Boat"', html)   # THEME json embedded
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Route: `render_template('index.html', stops=..., edges=..., theme=game.theme)`. Template: `<html lang="en" data-theme="{{ theme.id }}">`, `<title>{{ theme.title }}</title>`, `<h1>{{ theme.title }}</h1>`, tagline, `alt="{{ theme.strings.map_alt }}"`, `const THEME = {{ theme|tojson }};`. `lobby_payload`: `'theme': game.theme`. Handler `set_theme`: `ok, reason = game.set_theme(...)`; reject or `broadcast_lobby()`. `reset_game`: `fresh = Game(); fresh.theme_id = game.theme_id; game = fresh`. Replace literals: `can_start` three reasons; `only_host_mrx`; `mrx_no_chat` (chat and typing); `occupied`; `end_game(theme_string('win_caught'))` / `win_escaped`.
- [ ] **Step 4: Run** suite → PASS.
- [ ] **Step 5: Commit** `feat: theme chosen over the socket, server strings themed, first paint themed`.

### Task 3: Character names

**Files:**
- Modify: `game.py` (`free_names`, `add_to_lobby`, `set_mrx`, `rename`), `app.py` (`handle_join_lobby`, `handle_claim_mrx`, new `rename` handler)
- Test: `tests/test_lobby.py`, `tests/test_app_lobby.py`

**Interfaces:**
- Produces: `Game.free_names(role) -> list[str]` (`[]` when `theme['names']` is None); `Game.add_to_lobby(...)` returns `None` when the name is not free in a names theme (free-entry unchanged); `Game.set_mrx(sid) -> (changed: bool, renames: list[tuple[str,str]])`; `Game.rename(sid, name) -> (ok, reason)`; socket in `rename {name}`; system lines "`<old>` is now `<new>`" per rename, and `is_now_mrx` uses the new name. Lobby entry gains `was` (detective name held before promotion).

- [ ] **Step 1: Tests.** `tests/test_lobby.py`:

```python
class CharacterNamesTest(unittest.TestCase):
    def setUp(self):
        self.g = Game(); self.g.set_theme('psych')

    def test_free_names_shrink_as_people_join(self):
        self.g.add_to_lobby('Shawn', 's1', '#111111')
        self.assertNotIn('Shawn', self.g.free_names('detective'))
        self.assertEqual(self.g.free_names('mrx')[0], 'Yang')

    def test_join_needs_a_free_listed_name(self):
        self.g.add_to_lobby('Shawn', 's1', '#111111')
        self.assertIsNone(self.g.add_to_lobby('Shawn', 's2', '#2244cc'))
        self.assertIsNone(self.g.add_to_lobby('Craig', 's3', '#2244cc'))
        self.assertIsNotNone(self.g.add_to_lobby('Gus', 's4', '#22aa33'))

    def test_scotland_yard_still_takes_any_name(self):
        g = Game()
        self.assertEqual(g.free_names('detective'), [])
        self.assertIsNotNone(g.add_to_lobby('Craig', 's1', '#111111'))

    def test_becoming_suspect_takes_a_suspect_name_and_demotion_restores(self):
        self.g.add_to_lobby('Gus', 's1', '#111111'); self.g.add_to_lobby('Jules', 's2', '#2244cc')
        changed, renames = self.g.set_mrx('s1')
        self.assertTrue(changed); self.assertEqual(renames, [('Gus', 'Yang')])
        changed, renames = self.g.set_mrx('s2')
        self.assertEqual(sorted(renames), [('Jules', 'Yang'), ('Yang', 'Gus')])
        self.assertEqual(self.g._lobby_entry('s1')['name'], 'Gus')

    def test_set_mrx_again_changes_nothing(self):
        self.g.add_to_lobby('Gus', 's1', '#111111'); self.g.set_mrx('s1')
        self.assertEqual(self.g.set_mrx('s1'), (False, []))

    def test_scotland_yard_set_mrx_keeps_names(self):
        g = Game(); g.add_to_lobby('Craig', 's1', '#111111')
        self.assertEqual(g.set_mrx('s1'), (True, []))

    def test_rename_rules(self):
        self.g.add_to_lobby('Gus', 's1', '#111111'); self.g.add_to_lobby('Jules', 's2', '#2244cc')
        self.assertEqual(self.g.rename('s1', 'Shawn'), (True, ''))
        self.assertFalse(self.g.rename('s2', 'Shawn')[0])      # taken
        self.assertFalse(self.g.rename('s2', 'Yang')[0])       # wrong role list
        self.assertFalse(Game().rename('s1', 'Bob')[0])        # free-entry theme: no rename
```

`tests/test_app_lobby.py`, `class CharacterSocketTest(LobbySocketTest)` (each test first `appmod.game.set_theme('psych')`):

```python
    def test_taken_name_is_rejected_with_reason(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Shawn')
        c2.emit('join_lobby', {'name': 'Shawn', 'color': '#2244cc'})
        self.assertIn('taken', events(c2.get_received(), 'action_rejected')[0]['reason'].lower())

    def test_claiming_suspect_renames_and_announces(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Gus'); self.join(c2, 'Jules')
        c1.emit('claim_mrx', {})
        lines = [(m['name'], m['text']) for m in events(c2.get_received(), 'lobby_chat') if m.get('system')]
        self.assertIn(('Gus', 'is now Yang'), lines)
        self.assertIn(('Yang', 'is now the suspect'), lines)

    def test_rename_event(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Gus'); self.join(c2, 'Jules')
        c1.emit('rename', {'name': 'Shawn'})
        self.assertEqual(events(c2.get_received(), 'lobby_updated')[-1]['lobby'][0]['name'], 'Shawn')
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `free_names(role)`: list from `theme['names'][...]` minus `{e['name'] for e in self.lobby}`; `[]` if names is None. `add_to_lobby`: if `theme['names']` and name not in `free_names('detective')` → return None. `set_mrx`: compute `changed` as before; if names theme: release the new suspect's detective name (store in `e['was']`), assign `free_names('mrx')[0]`; for the demoted entry: `e.pop('was', None)` if free else `free_names('detective')[0]` if any else keep; collect renames. `rename`: lobby only, names theme, role list, free → set name. Handlers: join rejects with `f"{name} is taken or not on the list"`; `claim_mrx` emits `system_line(entry, theme_string('is_now_mrx'))` plus one `system_line({'name': old, 'color': e['color']}, f'is now {new}')` per rename (the rename lines first); `rename` handler: started → reject; `ok, reason = game.rename(...)`; broadcast + system line.
- [ ] **Step 4: Run** suite → PASS.
- [ ] **Step 5: Commit** `feat: Psych character names from the theme lists`.

### Task 4: Shawn's Gift

**Files:**
- Modify: `game.py` (`DEFAULT_OPTIONS`, `set_options`, `plan_visions`, `round_starts`, `vision_rounds`, `next_vision`), `app.py` (`start_game`, `initiate_turn`)
- Test: `tests/test_lobby.py` (`OptionsTest` addition), new `tests/test_visions.py`

**Interfaces:**
- Produces: `DEFAULT_OPTIONS['shawns_gift'] = True`; `Game.plan_visions() -> list[int]` sets `self.vision_rounds` (sorted, 3 distinct from `range(1, rounds)`, `[]` when theme has no visions / option off / no detective named `theme.options.shawns_gift.player`); `Game.round_starts: int` (0 at start); `Game.begin_round() -> dict | None`: increments `round_starts`; if `round_starts - 1 in vision_rounds` and unfired → `add_chat(shawn_player, line, to_mrx=False)` with `msg['vision'] = True`, returns msg; else None. Lines drawn without repetition.

- [ ] **Step 1: Tests.** `tests/test_lobby.py` in `OptionsTest`: `set_options` with `shawns_gift: 'yes'` is refused; omitted → stays True. `tests/test_visions.py`:

```python
import unittest
from game import Game

def psych_game(names=('Shawn', 'Gus'), gift=True):
    g = Game(); g.set_theme('psych')
    g.add_to_lobby('Yang', 's0', '#111111'); g.set_mrx('s0')
    for i, n in enumerate(names, 1):
        g.add_to_lobby(n, f's{i}', '#%02x44cc' % (i * 40))
    g.options['shawns_gift'] = gift
    g.create_players_from_lobby()
    return g

class VisionTest(unittest.TestCase):
    def test_three_rounds_never_the_first(self):
        g = psych_game()
        rounds = g.plan_visions()
        self.assertEqual(len(rounds), 3); self.assertEqual(len(set(rounds)), 3)
        self.assertTrue(all(1 <= r < g.options['rounds'] for r in rounds))

    def test_none_without_shawn_or_with_gift_off_or_in_scotland_yard(self):
        self.assertEqual(psych_game(names=('Gus',)).plan_visions(), [])
        self.assertEqual(psych_game(gift=False).plan_visions(), [])
        g = Game(); g.add_to_lobby('X', 's0', '#111111'); g.set_mrx('s0'); g.add_to_lobby('Shawn', 's1', '#2244cc')
        g.create_players_from_lobby(); self.assertEqual(g.plan_visions(), [])

    def test_begin_round_fires_once_per_planned_round(self):
        g = psych_game(); g.plan_visions(); g.vision_rounds = [1, 2]
        self.assertIsNone(g.begin_round())            # round start 0: the game start
        m = g.begin_round()
        self.assertTrue(m['vision']); self.assertFalse(m['to_mrx']); self.assertEqual(m['from'], 'Shawn')
        m2 = g.begin_round(); self.assertNotEqual(m['text'], m2['text'])
        self.assertIsNone(g.begin_round())
        self.assertEqual([x for x in g.chat if x.get('vision')], [m, m2])
        self.assertEqual(g.chat_for(g.players[0]), [])   # the suspect never sees them
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** in `game.py` as the interfaces say (`random.sample`, `self._vision_lines = random.sample(visions, k)`); `set_options` validates the bool with default True. In `app.py` `start_game`: `game.plan_visions()` after `create_players_from_lobby()`. `initiate_turn`: at the top, `if game.current_turn_index == 0: msg = game.begin_round(); if msg: for r in game.chat_recipients(msg): emit('chat', msg, room=r.sid)` — before the skip branch.
- [ ] **Step 4: Run** suite → PASS.
- [ ] **Step 5: Commit** `feat: Shawn's Gift visions`.

### Task 5: The page wears the theme

**Files:**
- Create: `static/fonts/Dateline Bold.ttf` (copy)
- Modify: `templates/index.html`, `static/css/theme.css`, `static/css/playerLobby.css`, `static/css/game.css`
- Test: `tests/test_template_js.py` (parse), screenshots

**Interfaces:**
- Consumes: `THEME` (Jinja), `lobby_updated.theme`, `lobby_updated.lobby[].name`, `set_theme`, `rename`, `chat` msgs with `vision`.

- [ ] **Step 1: Implement.**
  - `applyTheme(theme)`: `window.THEME = theme`; `document.documentElement.dataset.theme = theme.id`; set `title`, `h1`, `.tagline`, map alt; give ids to every labelled element from the Task 1 key list and set them (`#optTitleDet`, `#optTitleMrx`, option labels Taxi/Bus/Tube/Incognito text nodes, `#revealedOnLabel`, `#travelLogTitle`, ledger row labels (short modes), `#chatTitle` default, chat placeholder, also-tell label + title, how-to `<div id="howTo">` paragraphs (innerHTML from `theme.strings.how_to`), join placeholder); `MODE_LABEL = theme.modes`, `MODE_SHORT = theme.modes_short` (tray chips use short; buttons/picker/rings use long). Replace every JS literal from the inventory (`'Play Mr X'`, badges, marker titles, `'seen by Mr X'`, `'From the detectives'`, `'You are Mr X'`, roster empty text) with `THEME.strings.*` / `THEME.roles.*`. Call `applyTheme(THEME)` at script start and `applyTheme(data.theme)` in `renderLobby` when `data.theme.id !== THEME.id`.
  - Theme buttons: `<div id="themeRow" class="theme-row">` above `#joinForm` with one `button.sy-btn.ghost.small` per theme (ids and titles hard-coded for the two; marked `.active`), shown only when `!data.started && data.lobby.length === 0`; click → `socket.emit('set_theme', {theme})`.
  - Join form: when `THEME.names`, swap `#usernameInput` for `<select id="usernameSelect" class="sy-input">` of free detective names (computed from `lastLobby.lobby`), re-rendered in `renderLobby`; `joinGame` reads whichever is visible. No free names → Join disabled with message.
  - Roster: in a names theme my row's `.name` becomes a `<select>` of `free + mine` for my role; `change` → `rename`; skip redraw when it is `document.activeElement`.
  - Options: `<label class="check" id="shawnsGiftRow"><input type="checkbox" data-opt="shawns_gift"> Shawn's Gift</label>` in the Game column; hidden unless `THEME.options && THEME.options.shawns_gift`; label text from theme; `sendOptions` already sends every `[data-opt]`.
  - Chat: `appendChat` adds class `vision` and a tag "vision" when `msg.vision`.
  - CSS: `@font-face Dateline` in `theme.css`; `html[data-theme="psych"]` block: `--mustard`, `--mustard-dark`, `h1 { font-family: 'Dateline', var(--display); font-weight: normal; text-transform: lowercase; letter-spacing: .02em; } .tagline { text-transform: lowercase; }`; `.theme-row` layout; `.sy-input` select styling; `.msg.vision` italic with a faint green left border.
- [ ] **Step 2: Verify.** `tests.test_template_js` parses. Harness screenshots (scratchpad `mkharness.py`, pass `theme` into the Jinja substitution): Scotland Yard lobby identical to `shot6_lobbyhost.png`; Psych empty lobby with theme buttons and name dropdown; Psych lobby with roster, Shawn's Gift box, system lines "Gus is now Yang"; Psych in-game detective view with renamed ledger, travel log chips, and a vision line.
- [ ] **Step 3: Commit** `feat: Psychland Yard skin on the page`.

### Task 6: Docs

**Files:**
- Modify: `README.md`

- [ ] **Step 1:** Add a "Themes" section: how to pick one, that it locks on first join, the Psych name lists and transport names, Shawn's Gift, how to add a third theme (copy `themes/psych.json`, change what differs). Note the font file and its origin.
- [ ] **Step 2:** Full suite green; `git log --oneline main..HEAD` one commit per task.
- [ ] **Step 3: Commit** `docs: themes`.
