"""The page's inline JavaScript must at least parse, and the pure helpers it
defines are checked under node. Skipped when node is not installed."""
import json
import pathlib
import re
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODE = shutil.which('node')


def inline_script():
    html = (ROOT / 'templates' / 'index.html').read_text()
    body = max(re.findall(r'<script>(.*?)</script>', html, re.S), key=len)
    return re.sub(r'\{\{.*?\}\}', 'null', body)   # Jinja values become null


def extract_function(src, name):
    m = re.search(r'\n        function ' + name + r'\(.*?\n        \}\n', src, re.S)
    if not m:
        raise AssertionError(f'{name} not found in the inline script')
    return m.group(0)


@unittest.skipUnless(NODE, 'node not installed')
class TemplateJsTest(unittest.TestCase):
    def test_inline_script_parses(self):
        r = subprocess.run([NODE, '--check', '-'], input=inline_script(), text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def tokens(self, text):
        js = (extract_function(inline_script(), 'mentionSpans')
              + "\nconst names=[{name:'Dad',color:'#111111'},{name:'Carlton Lassiter',color:'#222222'},{name:'Carl',color:'#333333'}];"
              + f"\nconsole.log(JSON.stringify(mentionSpans({json.dumps(text)}, names)));")
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_banner_shows_reconnecting_while_the_socket_is_down(self):
        src = inline_script()
        self.assertIn("socket.on('disconnect'", src)
        self.assertIn('THEME.strings.reconnecting', src)

    def test_host_kick_is_confirmed_and_kicked_players_are_dimmed(self):
        src = inline_script()
        self.assertIn("'host_kick'", src)
        kick = src[:src.index("'host_kick'")]
        self.assertIn('confirm(', kick[-600:])
        self.assertIn('active === false', src)

    def test_host_can_skip_from_the_banner(self):
        self.assertIn("'host_skip'", inline_script())

    def test_roster_has_host_handover_controls(self):
        src = inline_script()
        self.assertIn('host_offline_since', src)
        self.assertIn("'take_host'", src)
        self.assertIn("'hand_host'", src)

    def test_game_view_has_host_handover_controls(self):
        html = (ROOT / 'templates' / 'index.html').read_text()
        self.assertIn('id="takeHostBtn"', html)
        src = inline_script()
        self.assertIn("'hand_host'", extract_function(src, 'renderLedgerHostTools'))
        self.assertIn('takeHostBtn', extract_function(src, 'showHostTools'))
        self.assertIn('showHostTools()', extract_function(src, 'renderLobby'))

    def test_rejoin_failed_leaves_the_game_view(self):
        src = inline_script()
        handler = re.search(r"socket\.on\('rejoin_failed'.*?\n            \}\);", src, re.S).group(0)
        self.assertIn('leaveGameView()', handler)
        self.assertIn("classList.remove('in-game'", extract_function(src, 'leaveGameView'))

    def test_avatar_helper_renders_disc_or_photo(self):
        src = inline_script()
        js = (extract_function(src, 'characterOf') + extract_function(src, 'avatar') + """
const THEME = { headshots: { Dad: '/static/x.jpg' }, aliases: { Dad: ['Pops'] } };
function el(tag) {
    const classes = new Set();
    return { tag, children: [], vars: {}, attrs: {},
             style: { setProperty(k, v) { this[k] = v; } },
             classList: { add(...c) { c.forEach(x => classes.add(x)); }, contains(c) { return classes.has(c); } },
             set className(v) { v.split(' ').forEach(x => classes.add(x)); },
             appendChild(c) { this.children.push(c); },
             setAttribute(k, v) { this.attrs[k] = v; } };
}
const document = { createElement: el };
const dad = avatar({ name: 'Dad', color: '#123456' }, 'md');
const mum = avatar({ name: 'Mum', color: '#abcdef' }, 'sm');
const pops = avatar({ name: 'Pops', color: '#123456' }, 'md');
console.log(JSON.stringify({
    popsPhoto: pops.classList.contains('photo'),
    dadPhoto: dad.classList.contains('photo'), dadImg: dad.children.map(c => c.src),
    dadSize: dad.classList.contains('avatar-md'), dadColor: dad.style['--c'],
    mumPhoto: mum.classList.contains('photo'), mumKids: mum.children.length, mumColor: mum.style['--c'],
    both: dad.classList.contains('avatar') && mum.classList.contains('avatar') }));
""")
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out, {'popsPhoto': True, 'dadPhoto': True, 'dadImg': ['/static/x.jpg'], 'dadSize': True, 'dadColor': '#123456',
                               'mumPhoto': False, 'mumKids': 0, 'mumColor': '#abcdef', 'both': True})

    def test_every_surface_uses_avatar(self):
        src = inline_script()
        self.assertIn('avatar(', extract_function(src, 'buildLedger'))
        self.assertIn('avatar(', extract_function(src, 'renderMarkers'))
        self.assertIn('avatar(', extract_function(src, 'renderLobby'))
        self.assertGreaterEqual(src.count('avatar('), 7)   # six surfaces and the definition
        self.assertNotIn("className = 'chip'", src)
        self.assertNotIn("dot.className = 'dot'", src)

    def test_reveal_x_is_layered_over_the_face(self):
        fn = extract_function(inline_script(), 'renderMarkers')
        self.assertNotIn('innerHTML = REVEAL_X', fn)       # would delete the headshot img
        self.assertIn("insertAdjacentHTML('beforeend', REVEAL_X)", fn)

    def test_table_mode_never_touches_the_token(self):
        src = inline_script()
        names = ('readToken', 'saveToken', 'clearToken', 'nudgeDismissed', 'saveNudgeDismissed')
        helpers = ''.join(extract_function(src, n) for n in names)
        self.assertEqual(src.count('localStorage'), helpers.count('localStorage'))
        self.assertEqual(helpers.count('if (TABLE) return'), len(names))

    def test_table_mode_watches_on_connect(self):
        src = inline_script()
        handler = re.search(r"socket\.on\('connect'.*?\n            \}\);", src, re.S).group(0)
        self.assertIn("if (TABLE) socket.emit('watch_table', {})", handler)

    def test_table_shows_the_share_block_and_enters_the_game(self):
        src = inline_script()
        self.assertIn('(TABLE || isHost)', extract_function(src, 'renderLobby'))
        handler = re.search(r"socket\.on\('positions'.*?\n            \}\);", src, re.S).group(0)
        self.assertIn('enterTableGame(data)', handler)
        self.assertIn("classList.add('in-game')", extract_function(src, 'enterTableGame'))

    def test_table_css_is_linked_and_banner_carries_the_title(self):
        html = (ROOT / 'templates' / 'index.html').read_text()
        self.assertIn("css/table.css", html)
        self.assertIn('class="turn-banner" data-title="{{ theme.title }}"', html)
        self.assertTrue((ROOT / 'static' / 'css' / 'table.css').exists())

    def test_table_builds_its_travel_log_and_resets_a_stale_board(self):
        src = inline_script()
        self.assertIn('buildTray()', extract_function(src, 'enterTableGame'))
        self.assertIn('resetBoard()', extract_function(src, 'renderLobby'))
        self.assertIn("socket.on('new_game', resetBoard)", src)
        self.assertIn("classList.remove('in-game'", extract_function(src, 'resetBoard'))

    def test_page_is_installable(self):
        html = (ROOT / 'templates' / 'index.html').read_text()
        for needle in ('rel="manifest"', 'apple-mobile-web-app-capable', 'viewport-fit=cover', 'rel="apple-touch-icon"', 'name="theme-color"'):
            self.assertIn(needle, html)
        manifest = json.loads((ROOT / 'static' / 'manifest.webmanifest').read_text())
        self.assertEqual(manifest['display'], 'standalone')
        self.assertEqual(manifest['start_url'], '/')
        for icon in manifest['icons']:
            self.assertTrue((ROOT / 'static' / icon['src'].replace('/static/', '', 1)).exists(), icon['src'])
        self.assertTrue((ROOT / 'static' / 'images' / 'icon-192.png').exists())
        self.assertTrue((ROOT / 'static' / 'images' / 'icon-512.png').exists())

    def test_phone_mode_markup_and_query(self):
        html = (ROOT / 'templates' / 'index.html').read_text()
        src = inline_script()
        self.assertIn("const PHONE_QUERY = '(max-width: 700px), (max-height: 500px) and (pointer: coarse)'", src)
        for tab in ('move', 'map', 'tickets', 'log', 'chat'):
            self.assertIn(f'id="tab{tab.capitalize()}" data-tab="{tab}"', html)
        for needle in ('id="hostSheet"', 'id="hostBtn"', 'id="installNudge"', 'id="chatBadge"', 'css/phone.css',
                       'id="ledgerPanel"', 'id="logPanel"'):
            self.assertIn(needle, html)
        self.assertIn('document.body.dataset.tab = name', extract_function(src, 'setTab'))
        self.assertIn('install_nudge_local', extract_function(src, 'renderInstallNudge'))
        self.assertIn("'hand_host'", extract_function(src, 'renderHostSheet'))

    def test_join_form_offers_offline_seats_after_start(self):
        src = inline_script()
        body = src[src.index('function renderJoinForm('):]
        body = body[:body.index('\n        }\n')]
        self.assertIn('data.started', body)
        self.assertIn('offlineSeats(', body)
        self.assertIn('online === false', src)
        self.assertIn("'reclaim'", src)
        handler = src[src.index("socket.on('rejoin_failed'"):]
        self.assertIn('data.reason', handler[:600])

    def test_game_chat_renders_system_lines(self):
        src = inline_script()
        body = src[src.index('function appendChat('):]
        body = body[:body.index('\n        }\n')]
        self.assertIn('msg.system', body)

    def test_banner_uses_waiting_for(self):
        src = inline_script()
        self.assertIn('data.waiting_for', src)
        self.assertIn('THEME.strings.waiting_for', src)

    def test_longest_name_wins_and_keeps_spaces(self):
        self.assertEqual(self.tokens('hey @Carlton Lassiter go'),
                         [{'text': 'hey ', 'color': None},
                          {'text': '@Carlton Lassiter', 'color': '#222222'},
                          {'text': ' go', 'color': None}])

    def test_case_insensitive(self):
        self.assertEqual(self.tokens('@dad?')[0], {'text': '@Dad', 'color': '#111111'})

    def test_unknown_mention_is_plain(self):
        self.assertEqual(self.tokens('@nobody hi'), [{'text': '@nobody hi', 'color': None}])

    def test_prefix_of_a_longer_name_is_not_a_match(self):
        # "@Carlx" is nobody, even though Carl is a prefix of it
        self.assertEqual(self.tokens('@Carlx')[0]['color'], None)


@unittest.skipUnless(NODE, 'node not installed')
class LocalNotesTest(unittest.TestCase):
    """Notes only this screen sees ("your colour was adjusted") must survive
    the lobby chat being redrawn from the shared history."""

    def merged(self, messages, notes):
        js = (extract_function(inline_script(), 'mergeLocalNotes')
              + f"\nconsole.log(JSON.stringify(mergeLocalNotes({json.dumps(messages)}, {json.dumps(notes)})));")
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_note_lands_after_the_message_it_followed(self):
        msgs = [{'n': 1, 'text': 'a'}, {'n': 2, 'text': 'b'}, {'n': 3, 'text': 'c'}]
        out = self.merged(msgs, [{'after': 2, 'text': 'note'}])
        self.assertEqual([m['text'] for m in out], ['a', 'b', 'note', 'c'])
        self.assertTrue(out[2]['system'] and out[2]['local'])

    def test_note_with_no_history_comes_first(self):
        out = self.merged([{'n': 1, 'text': 'a'}], [{'after': 0, 'text': 'note'}])
        self.assertEqual([m['text'] for m in out], ['note', 'a'])

    def test_note_whose_message_was_trimmed_comes_first(self):
        out = self.merged([{'n': 50, 'text': 'a'}], [{'after': 7, 'text': 'note'}])
        self.assertEqual([m['text'] for m in out], ['note', 'a'])


@unittest.skipUnless(NODE, 'node not installed')
class PickerGuardTest(unittest.TestCase):
    """A lobby redraw must not snap shut a character picker someone is using."""

    def test_join_select_and_rename_select_are_guarded(self):
        src = inline_script()
        join = extract_function(src, 'renderJoinForm')
        self.assertIn('document.activeElement', join)
        roster = re.search(r"function renderLobby\(data\) \{.*?\n        \}\n", src, re.S).group(0)
        self.assertIn("activeElement", roster)
        self.assertIn("renameSelect", roster)


@unittest.skipUnless(NODE, 'node not installed')
class MapViewportTest(unittest.TestCase):
    """The phone's move tab zooms the board to every reachable stop; the map
    tab shows the whole board. fitStops is pure, so node checks the numbers."""

    VIEW = {'w': 390, 'h': 600}
    STAGE = {'w': 390, 'h': 292}

    def fit(self, stops, pad=30):
        src = inline_script()
        consts = ''.join(m.group(0) for m in re.finditer(r'const (?:MAX_SCALE|SINGLE_SCALE|FRAME_X|FRAME_Y) = [\d.]+;', src))
        js = (consts + ''.join(extract_function(src, n) for n in ('fitWhole', 'clampView', 'fitStops'))
              + f"\nconsole.log(JSON.stringify(fitStops({json.dumps(stops)}, {json.dumps(self.VIEW)}, {json.dumps(self.STAGE)}, {pad})));")
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def on_screen(self, v, gx, gy):
        px = gx / 24 * self.STAGE['w'] * v['scale'] + v['x']
        py = (17 - gy) / 18 * self.STAGE['h'] * v['scale'] + v['y']
        return px, py

    def test_single_stop_is_centred_at_two_point_two(self):
        v = self.fit([[12, 8]])
        self.assertAlmostEqual(v['scale'], 2.2)
        px, py = self.on_screen(v, 12, 8)
        self.assertAlmostEqual(px, 195, delta=0.5)
        self.assertAlmostEqual(py, 300, delta=0.5)

    def frame(self):
        src = inline_script()
        fx = float(re.search(r'const FRAME_X = ([\d.]+);', src).group(1))
        fy = float(re.search(r'const FRAME_Y = ([\d.]+);', src).group(1))
        return fx, fy

    def test_stops_across_the_board_fit_the_whole_board(self):
        fx, fy = self.frame()
        v = self.fit([[0, 0], [23, 17]])
        scale = 390 / (390 * (1 - 2 * fx))                 # fitWhole: the width is the limit, frame excluded
        self.assertAlmostEqual(v['scale'], scale, places=4)
        self.assertAlmostEqual(v['x'], -fx * 390 * scale, delta=0.5)      # the dark frame hangs off the edge
        content_h = 292 * scale * (1 - 2 * fy)
        self.assertAlmostEqual(v['y'], (600 - content_h) / 2 - fy * 292 * scale, delta=0.5)   # centred vertically

    def test_single_stop_fills_a_tall_viewport(self):
        # a phone's viewport is taller than 2.2 x the board: zoom until the board covers it
        src = inline_script()
        consts = ''.join(m.group(0) for m in re.finditer(r'const (?:MAX_SCALE|SINGLE_SCALE|FRAME_X|FRAME_Y) = [\d.]+;', src))
        js = (consts + ''.join(extract_function(src, n) for n in ('fitWhole', 'clampView', 'fitStops'))
              + "\nconsole.log(JSON.stringify(fitStops([[12, 8]], {w: 390, h: 724}, {w: 390, h: 292}, 30)));")
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        v = json.loads(r.stdout)
        fx, fy = self.frame()
        self.assertAlmostEqual(v['scale'], 724 / (292 * (1 - 2 * fy)), places=4)

    def test_tight_cluster_is_clamped_to_four_and_centred(self):
        v = self.fit([[10, 10], [11, 10]])
        self.assertAlmostEqual(v['scale'], 4.0)
        px, py = self.on_screen(v, 10.5, 10)
        self.assertAlmostEqual(px, 195, delta=0.5)
        self.assertAlmostEqual(py, 300, delta=0.5)

    def test_view_never_shows_past_the_board_edge(self):
        fx, fy = self.frame()
        v = self.fit([[0, 0]])           # bottom-left corner at 2.2: clamp pins the edges, frame hidden
        self.assertAlmostEqual(v['x'], -fx * 390 * v['scale'], delta=0.5)
        self.assertAlmostEqual(v['y'], 600 - 292 * v['scale'] * (1 - fy), delta=0.5)

    def test_viewport_markup_and_hooks(self):
        page = (ROOT / 'templates' / 'index.html').read_text()
        self.assertIn('id="mapViewport"', page)
        src = inline_script()
        self.assertIn("'--inv'", extract_function(src, 'applyView'))
        turn = re.search(r"socket\.on\('your_turn'.*?\n            \}\);", src, re.S).group(0)
        self.assertIn('navigator.vibrate', turn)
        self.assertIn("setTab('move')", turn)
        self.assertIn('userPanned', extract_function(src, 'refitMove'))


@unittest.skipUnless(NODE, 'node not installed')
class PhoneTabsTest(unittest.TestCase):
    """The suspect's countdown to the next reveal, and the chat tab's unread badge."""

    def node(self, js):
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def until(self, log_len, reveals):
        src = inline_script()
        return self.node(extract_function(src, 'movesUntilReveal')
                         + f"\nconsole.log(JSON.stringify(movesUntilReveal({log_len}, {json.dumps(reveals)})));")

    def test_moves_until_reveal(self):
        self.assertEqual(self.until(2, [3, 8]), 0)       # the move about to be made is the reveal
        self.assertEqual(self.until(1, [3, 8]), 1)
        self.assertEqual(self.until(3, [3, 8]), 4)
        self.assertIsNone(self.until(8, [3, 8]))         # no reveal left
        self.assertEqual(self.until(0, [3]), 2)

    def test_unread_counts_only_off_the_chat_tab(self):
        src = inline_script()
        stub = "const document = { getElementById: () => ({ textContent: '', scrollTop: 0, scrollHeight: 0 }) };\n"
        self.assertIn('let unread = 0;', src)
        js = (stub + 'let unread = 0;' + ''.join(extract_function(src, n) for n in ('renderChatBadge', 'noteIncoming', 'openChat', 'unreadCount'))
              + """
const out = [];
noteIncoming('move'); noteIncoming('log'); noteIncoming('move'); out.push(unreadCount());
openChat(); out.push(unreadCount());
noteIncoming('chat'); out.push(unreadCount());
console.log(JSON.stringify(out));""")
        self.assertEqual(self.node(js), [3, 0, 0])

    def test_phone_tab_wiring(self):
        src = inline_script()
        self.assertIn("noteIncoming(activeTab())", extract_function(src, 'appendChat'))
        self.assertNotIn("'has-chat'", extract_function(src, 'showChatPanel'))   # the suspect always has the chat tab
        self.assertIn("'--tray-rows'", extract_function(src, 'buildTray'))
        self.assertIn('movesUntilReveal', extract_function(src, 'suspectHint'))
        self.assertIn("'typing-chat'", src)
        css = (ROOT / 'static' / 'css' / 'phone.css').read_text()
        self.assertIn('repeat(2, 1fr)', css)
        self.assertIn('var(--tray-rows', css)

    def test_phone_polish_after_the_visual_check(self):
        src = inline_script()
        css = (ROOT / 'static' / 'css' / 'phone.css').read_text()
        # the chat panel's inline display must not leak into the tickets and log tabs
        self.assertIn('body.phone .side > .panel { display: none !important; }', css)
        self.assertIn('#ledgerPanel { display: block !important; }', css)
        # the nudge is a lobby thing: never behind the game's banner
        self.assertIn("'in-game'", extract_function(src, 'renderInstallNudge'))
        self.assertIn('body.phone.in-game .install-nudge { display: none !important; }', css)
        # "1 move", not "1 moves"
        self.assertIn('reveal_in_one', extract_function(src, 'suspectHint'))


@unittest.skipUnless(NODE, 'node not installed')
class PhoneReviewFixesTest(unittest.TestCase):
    """What the branch review found: fixes pinned here."""

    def test_replayed_chat_history_does_not_count_as_unread(self):
        src = inline_script()
        handler = re.search(r"socket\.on\('chat_history'.*?\n            \}\);", src, re.S).group(0)
        self.assertIn('replayingChat = true', handler)
        self.assertIn('replayingChat = false', handler)
        append = extract_function(src, 'appendChat')
        self.assertIn('!replayingChat && phoneMode()', append)

    def test_slow_drag_counts_total_travel_from_the_touch_down(self):
        src = inline_script()
        gestures = extract_function(src, 'setupViewportGestures')
        self.assertIn('const DRAG_PX = 10;', src)
        self.assertIn('Math.hypot(cur.x - prev.sx, cur.y - prev.sy) > DRAG_PX', gestures)

    def test_leaving_phone_mode_resets_the_board_and_the_sheet(self):
        src = inline_script()
        apply = extract_function(src, 'applyPhoneMode')
        self.assertIn('resetView()', apply)
        self.assertIn('toggleHostSheet(false)', apply)
        css = (ROOT / 'static' / 'css' / 'phone.css').read_text()
        self.assertIn('body:not(.phone) #mapStage { transform: none !important; }', css)

    def test_old_safari_media_query_listener(self):
        src = inline_script()
        self.assertIn("phoneMedia.addListener(applyPhoneMode)", src)

    def test_a_tap_on_a_ring_or_picker_is_not_half_a_double_tap(self):
        src = inline_script()
        gestures = extract_function(src, 'setupViewportGestures')
        self.assertIn("closest('.dest, .picker')", gestures)


@unittest.skipUnless(NODE, 'node not installed')
class PhoneFeedbackTest(unittest.TestCase):
    """The first real-phone session: lobby tabs, the suspect talks back, a
    recentre button, and the page sized by the visual viewport."""

    def test_lobby_has_its_own_two_tabs(self):
        page = (ROOT / 'templates' / 'index.html').read_text()
        self.assertIn('id="tabLobby" data-tab="lobby"', page)
        self.assertIn('id="tabLobbyChat" data-tab="lobbychat"', page)
        self.assertIn('id="lobbyChatBadge"', page)
        css = (ROOT / 'static' / 'css' / 'phone.css').read_text()
        self.assertIn('body.phone:not(.in-game) #tabBar button:not([data-tab^="lobby"]) { display: none; }', css)
        self.assertNotIn('has-chat', css)
        src = inline_script()
        init = re.search(r"socket\.on\('initialize'.*?\n            \}\);", src, re.S).group(0)
        self.assertIn("setTab('move')", init)
        self.assertIn("setTab('lobby')", extract_function(src, 'leaveGameView'))
        self.assertIn("setTab('lobby')", extract_function(src, 'resetBoard'))

    def test_lobby_chat_unread_counts_off_its_tab(self):
        src = inline_script()
        self.assertIn('noteLobbyIncoming(activeTab())', extract_function(src, 'appendLobbyChat'))
        stub = "const document = { getElementById: () => ({ textContent: '', scrollTop: 0, scrollHeight: 0 }) };\nlet lobbyUnread = 0;\n"
        js = (stub + ''.join(extract_function(src, n) for n in ('renderLobbyChatBadge', 'noteLobbyIncoming', 'openLobbyChat'))
              + """
const out = [];
noteLobbyIncoming('lobby'); noteLobbyIncoming('lobby'); out.push(lobbyUnread);
openLobbyChat(); out.push(lobbyUnread);
noteLobbyIncoming('lobbychat'); out.push(lobbyUnread);
console.log(JSON.stringify(out));""")
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), [2, 0, 0])

    def test_suspect_gets_the_chat_form(self):
        src = inline_script()
        show = extract_function(src, 'showChatPanel')
        self.assertIn('chat_placeholder_mrx', show)
        self.assertNotIn("form.style.display = 'none'", show)
        append = extract_function(src, 'appendChat')
        self.assertIn('from_mrx', append)
        self.assertIn("msg.to_mrx && !msg.from_mrx && role !== 'mrx'", append)   # his own words carry no "seen by" tag

    def test_recentre_button_and_visual_viewport(self):
        page = (ROOT / 'templates' / 'index.html').read_text()
        self.assertIn('id="recenterBtn"', page)
        src = inline_script()
        self.assertIn('userPanned = false', extract_function(src, 'recenter'))
        self.assertIn('visualViewport', extract_function(src, 'layoutPhone'))
        css = (ROOT / 'static' / 'css' / 'phone.css').read_text()
        self.assertIn('var(--page-h', css)


@unittest.skipUnless(NODE, 'node not installed')
class PhoneKeyboardTest(unittest.TestCase):
    """Typing in the chat on a phone: the form stays in view above the
    keyboard, and one tap sends."""

    def test_return_key_sends(self):
        page = (ROOT / 'templates' / 'index.html').read_text()
        self.assertEqual(page.count('enterkeyhint="send"'), 2)      # the game chat and the lobby chat

    def test_send_button_does_not_drop_the_keyboard(self):
        src = inline_script()
        keep = extract_function(src, 'keepKeyboardUp')
        self.assertIn("'pointerdown'", keep)
        self.assertIn("'mousedown'", keep)          # Chrome and Safari both move focus on mousedown
        self.assertIn('preventDefault()', keep)
        self.assertIn("keepKeyboardUp(document.getElementById('chatForm'))", src)
        self.assertIn("keepKeyboardUp(document.getElementById('lobbyChatForm'))", src)

    def test_page_follows_the_visual_viewport_offset(self):
        src = inline_script()
        layout = extract_function(src, 'layoutPhone')
        self.assertIn("'--page-top'", layout)
        self.assertIn('offsetTop', layout)
        self.assertIn("window.visualViewport.addEventListener('scroll', layoutPhone)", src)
        css = (ROOT / 'static' / 'css' / 'phone.css').read_text()
        self.assertEqual(css.count('top: var(--page-top, 0px);'), 2)   # the page and the banner
        self.assertIn('openChat()', re.search(r"chatText\.addEventListener\('focus'.*", src).group(0))


@unittest.skipUnless(NODE, 'node not installed')
class DirectionsClientTest(unittest.TestCase):
    """Tap a stop when it is not your turn, pick a detective, an arrow with
    their name sits over the stop on every detective's board."""

    def nearest(self, fx, fy):
        src = inline_script()
        stops = {'1': [2, 15], '2': [3, 15], '50': [12, 8]}
        js = (extract_function(src, 'nearestStop')
              + f"\nconsole.log(JSON.stringify(nearestStop({fx}, {fy}, {json.dumps(stops)})));")
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_nearest_stop_within_half_a_cell(self):
        # stop 50 sits at grid (12, 8): left 12/24, top (17-8)/18
        self.assertEqual(self.nearest(12 / 24, 9 / 18), 50)
        self.assertEqual(self.nearest(12.3 / 24, 9.2 / 18), 50)
        self.assertIsNone(self.nearest(13.5 / 24, 9 / 18))          # a cell and a half away
        self.assertEqual(self.nearest(2.4 / 24, 2 / 18), 1)        # the closer of two neighbours

    def test_board_wiring(self):
        page = (ROOT / 'templates' / 'index.html').read_text()
        self.assertIn('<div id="directions"></div>', page)
        src = inline_script()
        self.assertIn("socket.on('directions'", src)
        click = extract_function(src, 'onStageClick')
        self.assertIn("role !== 'detective'", click)        # not the suspect, and not the TV (role '')
        self.assertNotIn("role === 'mrx'", click)
        self.assertIn('legalMoves.length', click)
        self.assertIn("closest('.dest, .picker, .direction, .direct-popup')", click)
        render = extract_function(src, 'renderDirections')
        self.assertIn("role !== 'detective'", render)
        self.assertIn('hiddenDirections', render)
        self.assertIn("'cancel_direction'", render)
        popup = extract_function(src, 'showDirectPopup')
        self.assertIn("'direct'", popup)
        self.assertIn('target_index: Number(i)', popup)        # the seat index is the key, not a field
        self.assertIn('direct_title', popup)
        self.assertIn('directions = []', extract_function(src, 'resetBoard'))
        css = (ROOT / 'static' / 'css' / 'map.css').read_text()
        self.assertIn('.map-stage.replaying #directions', css)
        phone = (ROOT / 'static' / 'css' / 'phone.css').read_text()
        self.assertIn('body.phone .direction', phone)

    def test_double_tap_zooms_instead_of_directing(self):
        # Each tap of a double tap is a click: the popup waits for a second
        # tap on a phone, and a second tap cancels it. The popup closes on
        # your turn so it never covers the rings, and has its own ×.
        src = inline_script()
        click = extract_function(src, 'onStageClick')
        self.assertIn('directTimer = setTimeout', click)
        self.assertIn('phoneMode()', click)
        self.assertIn('clearTimeout(directTimer)', extract_function(src, 'closeDirectPopup'))
        popup = extract_function(src, 'showDirectPopup')
        self.assertIn("className = 'x'", popup)
        turn = re.search(r"socket\.on\('your_turn'.*?\n            \}\);", src, re.S).group(0)
        self.assertIn('closeDirectPopup()', turn)

    def test_direction_line_lights_the_badge(self):
        src = inline_script()
        chat = extract_function(src, 'appendChat')
        self.assertIn('msg.direction', chat)


class PickerAtTheEdgeTest(unittest.TestCase):
    """A picker (or the direct popup) over a stop in the top row would open
    off the top of the screen: it flips below the stop instead."""

    def test_picker_flips_below_when_clipped(self):
        src = inline_script()
        flip = extract_function(src, 'flipIfClipped')
        self.assertIn("getElementById('mapViewport').getBoundingClientRect()", flip)
        self.assertIn("classList.add('below')", flip)
        self.assertIn('flipIfClipped(picker)', extract_function(src, 'showPicker'))
        self.assertIn('flipIfClipped(pop)', extract_function(src, 'showDirectPopup'))
        css = (ROOT / 'static' / 'css' / 'map.css').read_text()
        self.assertIn('.picker.below {', css)
        self.assertIn('.picker.below::after {', css)
        phone = (ROOT / 'static' / 'css' / 'phone.css').read_text()
        self.assertIn('body.phone .picker.below {', phone)
