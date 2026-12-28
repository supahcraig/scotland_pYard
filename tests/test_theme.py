import unittest

import json
import os
import tempfile
from pathlib import Path

from game import Game, THEMES, DEFAULT_THEME, load_themes, read_theme_parts

ROOT = Path(__file__).resolve().parent.parent


class ThemeFilesTest(unittest.TestCase):
    def test_both_themes_load(self):
        self.assertEqual(set(load_themes()), {'scotland_yard', 'psych'})

    def test_a_theme_may_be_a_folder_of_parts(self):
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, 'tiny'); os.mkdir(folder)
            with open(os.path.join(folder, 'theme.json'), 'w') as f:
                json.dump({'id': 'tiny', 'title': 'Tiny'}, f)
            with open(os.path.join(folder, 'cast.json'), 'w') as f:
                json.dump({'names': {'detectives': ['A'], 'mrx': ['B']}}, f)
            with open(os.path.join(folder, 'notes.txt'), 'w') as f:
                f.write('ignored')
            t = read_theme_parts(folder)
            self.assertEqual(t, {'id': 'tiny', 'title': 'Tiny', 'names': {'detectives': ['A'], 'mrx': ['B']}})
            with open(os.path.join(folder, 'dup.json'), 'w') as f:
                json.dump({'title': 'Again'}, f)
            with self.assertRaises(ValueError):
                read_theme_parts(folder)

    def test_psych_is_split_by_what_each_file_is_for(self):
        folder = ROOT / 'themes' / 'psych'
        self.assertFalse((ROOT / 'themes' / 'psych.json').exists())
        parts = {p.name: set(json.loads(p.read_text())) for p in folder.glob('*.json')}
        self.assertEqual(set(parts), {'theme.json', 'cast.json', 'visions.json'})
        self.assertEqual(parts['cast.json'], {'names', 'aliases', 'headshots', 'visionary'})
        self.assertEqual(parts['visions.json'], {'visions'})
        self.assertTrue({'id', 'title', 'strings', 'modes'} <= parts['theme.json'])

    def test_presence_strings_in_both_themes(self):
        keys = ['waiting_for', 'seat_taken', 'seat_moved', 'back_new_phone', 'reclaim_title', 'only_host',
                'take_host', 'make_host', 'host_still_here', 'not_seated', 'target_offline', 'skipped_by_host',
                'kicked_by_host', 'kicked_tag', 'win_kicked_mrx', 'win_no_detectives', 'cannot_kick_self',
                'reconnecting', 'removed_notice', 'table_scan', 'table_waiting',
                'tab_move', 'tab_map', 'direct_title', 'direction_line', 'direction_hide', 'direction_cancel', 'mrx_no_direct', 'win_boxed_in', 'tab_lobby', 'chat_placeholder_mrx', 'recenter', 'tab_tickets', 'tab_log', 'tab_chat', 'reveal_in', 'reveal_in_one', 'reveal_now',
                'install_nudge', 'install_nudge_local', 'host_menu', 'game_over_phone_hint']
        for tid in ('scotland_yard', 'psych'):
            missing = [k for k in keys if k not in THEMES[tid]['strings']]
            self.assertEqual(missing, [], tid)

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
        self.assertEqual(len(p['names']['mrx']), 6)
        self.assertNotIn('Ewan', p['names']['mrx'])
        self.assertGreaterEqual(len(p['visions']), 12)
        self.assertEqual(p['visionary'], 'Shawn')

    def test_missing_keys_fall_back_to_scotland_yard(self):
        merged = load_themes(extra={'tiny': {'id': 'tiny', 'title': 'Tiny'}})['tiny']
        self.assertEqual(merged['tagline'], THEMES['scotland_yard']['tagline'])
        self.assertEqual(merged['strings']['occupied'], THEMES['scotland_yard']['strings']['occupied'])


class ThemeChoiceTest(unittest.TestCase):
    def test_psych_is_the_default(self):
        g = Game()
        self.assertEqual(DEFAULT_THEME, 'psych')
        self.assertEqual(g.theme_id, 'psych')
        self.assertEqual(g.theme['title'], 'psychland yard')

    def test_switch_to_scotland_yard(self):
        g = Game()
        self.assertEqual(g.set_theme('scotland_yard'), (True, ''))
        self.assertEqual(g.theme['title'], 'Scotland Yard')
        # the merge base stays Scotland Yard whatever the default is
        self.assertEqual(g.theme['strings']['occupied'], THEMES['scotland_yard']['strings']['occupied'])

    def test_unknown_theme_refused(self):
        self.assertEqual(Game().set_theme('wes_anderson')[0], False)

    def test_locked_once_anyone_is_seated(self):
        g = Game(); g.add_to_lobby('Shawn', 's1', '#111111')
        ok, reason = g.set_theme('scotland_yard')
        self.assertFalse(ok); self.assertIn('lobby', reason)

    def test_rematch_keeps_theme(self):
        g = Game(); g.set_theme('psych')
        self.assertEqual(g.fresh_for_rematch().theme_id, 'psych')


class ThemeLeakTest(unittest.TestCase):
    """Nothing outside the theme files may hard-code a setting word."""

    def test_css_content_strings_are_themed(self):
        import pathlib, re
        css = ''.join(p.read_text() for p in (pathlib.Path(__file__).resolve().parents[1] / 'static' / 'css').glob('*.css'))
        bare = [m for m in re.findall(r"content:\s*([^;]+);", css) if 'Mr X' in m and 'var(' not in m]
        self.assertEqual(bare, [], 'CSS content with a hard-coded role word')

    def test_psych_sets_the_whole_display_face(self):
        # every uppercase rule goes through --caps so Psych can flip them all to lowercase Dateline
        import pathlib, re
        css_dir = pathlib.Path(__file__).resolve().parents[1] / 'static' / 'css'
        css = ''.join(p.read_text() for p in css_dir.glob('*.css'))
        self.assertNotRegex(css, r'text-transform:\s*uppercase', 'uppercase hard-coded outside --caps')
        psych = re.search(r'html\[data-theme="psych"\]\s*\{([^}]*)\}', css).group(1)
        self.assertIn("--display: 'Courier Prime'", psych)
        self.assertIn('--caps: lowercase', psych)

    def test_the_title_face_is_openly_licensed_and_shipped_with_its_license(self):
        # Dateline (SWFTE, all rights reserved) and the dafont demos are not ours to redistribute;
        # Courier Prime is SIL OFL, so the files and OFL.txt travel together in static/fonts.
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        fonts = root / 'static' / 'fonts'
        self.assertEqual(sorted(p.name for p in fonts.iterdir()), ['CourierPrime-Bold.ttf', 'CourierPrime-Regular.ttf', 'OFL.txt'])
        self.assertIn('SIL Open Font License', (fonts / 'OFL.txt').read_text())
        css = (root / 'static' / 'css' / 'theme.css').read_text()
        self.assertIn("url('../fonts/CourierPrime-Bold.ttf')", css)
        self.assertIn("url('../fonts/CourierPrime-Regular.ttf')", css)
        for f in list((root / 'static' / 'css').glob('*.css')) + [root / 'README.md', root / 'docs' / 'themes.md', root / 'templates' / 'index.html']:
            self.assertNotIn('Dateline', f.read_text(), f.name)

    def test_visions_carry_no_information(self):
        import re
        for line in THEMES['psych']['visions']:
            self.assertIsNone(re.search(r'\b\d{1,3}\b', line), line)
            for word in ('close', 'north', 'south', 'east', 'west', 'river', 'nearby', 'stop '):
                self.assertNotIn(word, line.lower(), line)


class HeadshotTest(unittest.TestCase):
    """A theme may name a headshot file per character; only files that exist reach the page."""
    def setUp(self):
        import tempfile, os
        import game as gamemod
        self.gamemod = gamemod
        self.old_static = gamemod.STATIC_DIR
        self.tmp = tempfile.mkdtemp()
        d = os.path.join(self.tmp, 'images', 'characters', 'scotland_yard')
        os.makedirs(d)
        open(os.path.join(d, 'dad.jpg'), 'wb').close()
        gamemod.STATIC_DIR = self.tmp

    def tearDown(self):
        import shutil
        self.gamemod.STATIC_DIR = self.old_static
        shutil.rmtree(self.tmp)

    def test_missing_files_are_dropped_and_faces_are_not_inherited(self):
        base = dict(THEMES['scotland_yard'], headshots={'Dad': 'dad.jpg', 'Mum': 'mum.jpg'})
        themes = load_themes(extra={'scotland_yard': base})
        self.assertEqual(themes['scotland_yard']['headshots'],
                         {'Dad': '/static/images/characters/scotland_yard/dad.jpg'})
        self.assertEqual(themes['psych']['headshots'], {})

    def test_shipped_themes_carry_an_empty_map(self):
        self.assertEqual(THEMES['scotland_yard']['headshots'], {})
        psych = THEMES["psych"]
        self.assertEqual(set(psych["headshots"]), set(psych["names"]["detectives"]) | set(psych["names"]["mrx"]), "every Psych character has a headshot")
