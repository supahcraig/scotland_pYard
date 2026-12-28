"""Wherever a player is pictured, the headshot wins over the colour disc
when the theme has one: the join form's preview and your own roster row
included. The colour stays as the ring, and tapping the picture still
opens the colour picker."""
import json
import re
import unittest
from pathlib import Path

from game import THEMES
from tests.test_template_js import inline_script, extract_function

ROOT = Path(__file__).resolve().parent.parent


class HeadshotFilesTest(unittest.TestCase):
    def test_new_cutouts_are_in_the_theme_and_on_disk(self):
        cast = json.loads((ROOT / 'themes' / 'psych' / 'cast.json').read_text())['headshots']
        for name, fn in (('Lassie', 'lassie.png'), ('Jules', 'juliet.png'), ('Henry', 'henry.png'), ('Despereaux', 'despereaux.png'),
                         ('Allison', 'allison.png'), ('Gus', 'gus.png'), ('Mary Lightly', 'mary_lightly.png'), ('The Mantis', 'the_mantis.png'),
                         ('Uncle Jack', 'uncle_jack.png'), ('Yang', 'yang.png'), ('Yin', 'yin.png'),
                         ('Shawn', 'shawn.png'), ('Buzz', 'buzz.png'), ('Declan', 'declan.png'), ('Mackintosh', 'mackintosh.png'), ('Woody', 'woody.png')):
            self.assertEqual(cast[name], fn)
            path = ROOT / 'static' / 'images' / 'characters' / 'psych' / fn
            self.assertTrue(path.exists(), fn)
            self.assertLess(path.stat().st_size, 400_000, f'{fn} is sized for phones')
        self.assertIn('Despereaux', THEMES['psych']['headshots'])
        self.assertFalse((ROOT / 'static' / 'images' / 'characters' / 'psych' / 'uncle_jack.jpeg').exists(), 'the old still gave way to the cutout')
        self.assertFalse((ROOT / 'static' / 'images' / 'characters' / 'psych' / 'woody.jpg').exists(), 'the old still gave way to the cutout')

    def test_staley_wears_despereaux_face_on_purpose(self):
        # Staley is Despereaux's real name: the same man on both sides of the board.
        shots = THEMES['psych']['headshots']
        self.assertEqual(shots['Staley'], shots['Despereaux'])
        self.assertTrue(shots['Staley'].endswith('/despereaux.png'))


class HeadshotClientTest(unittest.TestCase):
    def setUp(self):
        self.src = inline_script()
        self.html = (ROOT / 'templates' / 'index.html').read_text()

    def test_join_form_previews_the_picked_character(self):
        m = re.search(r'<label for="playerColor" id="joinAvatar" class="avatar-pick"[^>]*>', self.html)
        self.assertIsNotNone(m, 'the join form has a picture that opens the colour picker')
        self.assertRegex(self.html, r'<input type="color" id="playerColor" class="swatch visually-hidden"')
        fn = extract_function(self.src, 'renderJoinAvatar')
        self.assertIn('avatar(', fn)
        self.assertIn('renderJoinAvatar()', extract_function(self.src, 'renderJoinForm'))

    def test_my_roster_row_shows_my_picture_not_a_swatch(self):
        fn = extract_function(self.src, 'renderLobby')
        self.assertNotIn("picker.className = 'swatch'", fn)
        self.assertIn("pick.className = 'avatar-pick'", fn)
        self.assertIn('pick.appendChild(avatar(entry', fn)

    def test_styles_exist(self):
        css = (ROOT / 'static' / 'css' / 'theme.css').read_text()
        self.assertIn('.avatar-pick', css)
        self.assertIn('.visually-hidden', css)


if __name__ == '__main__':
    unittest.main()
