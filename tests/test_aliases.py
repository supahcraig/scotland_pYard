"""Gus has many names. The theme lists his aliases; any of them takes the one
Gus seat and is the name everyone sees, while headshots, the free list and
the suspect swap all key on the character behind the name."""
import re
import unittest
from pathlib import Path

from game import Game, THEMES
from tests.test_template_js import inline_script, extract_function

ROOT = Path(__file__).resolve().parent.parent
GUS = ['Bruton Gaster', "Sha'Dynasty", 'Gus T.T. Showbiz', 'Ghee Buttersnaps',
       'Lavender Gooms', 'Magic Head', 'Ovaltine Jenkins', 'Hummingbird Saltalamacchia', 'Galileo Humpkins',
       'Methuselah Honeysuckle', 'Chocolate Columbo', 'Control Alt Delete', 'Longbranch Pennywhistle',
       'Trapezius Milkington', 'Clementine Woollysocks', 'Mc Clap Yo Handz', 'Lemongrass Gogulope',
       'Felicia Fancybottom', 'Jazz Hands']


class AliasThemeTest(unittest.TestCase):
    def test_psych_lists_gus_aliases_and_nobody_else_has_them(self):
        p = THEMES['psych']
        self.assertEqual(p['aliases']['Gus'], GUS)
        listed = set(p['names']['detectives']) | set(p['names']['mrx'])
        self.assertFalse(listed & set(GUS), 'an alias is not also a character')
        self.assertEqual(len(set(GUS)), len(GUS))
        self.assertEqual(THEMES['scotland_yard'].get('aliases'), {}, 'free-entry theme: no aliases')


class AliasGameTest(unittest.TestCase):
    def setUp(self):
        self.g = Game(); self.g.set_theme('psych')

    def test_character_of_resolves_aliases_only(self):
        self.assertEqual(self.g.character_of('Ghee Buttersnaps'), 'Gus')
        self.assertEqual(self.g.character_of('Gus'), 'Gus')
        self.assertEqual(self.g.character_of('Shawn'), 'Shawn')
        self.assertEqual(Game('scotland_yard').character_of('Craig'), 'Craig')

    def test_an_alias_takes_the_gus_seat(self):
        e = self.g.add_to_lobby('Ghee Buttersnaps', 's1', '#111111')
        self.assertIsNotNone(e)
        self.assertEqual(e['name'], 'Ghee Buttersnaps')
        self.assertNotIn('Gus', self.g.free_names('detective'))
        self.assertIsNone(self.g.add_to_lobby('Gus', 's2', '#2244cc'))
        self.assertIsNone(self.g.add_to_lobby('Bruton Gaster', 's3', '#2244cc'))
        self.assertIsNotNone(self.g.add_to_lobby('Shawn', 's4', '#22aa33'))

    def test_gus_may_switch_aliases_but_nobody_else_may_take_one(self):
        self.g.add_to_lobby('Gus', 's1', '#111111'); self.g.add_to_lobby('Jules', 's2', '#2244cc')
        self.assertEqual(self.g.rename('s1', 'Lavender Gooms'), (True, ''))
        self.assertEqual(self.g._lobby_entry('s1')['name'], 'Lavender Gooms')
        self.assertEqual(self.g.rename('s1', 'Gus'), (True, ''))
        self.assertFalse(self.g.rename('s2', 'Magic Head')[0])
        self.assertFalse(self.g.rename('s1', 'Not A Gus')[0])
        self.assertEqual(self.g.rename('s1', 'Shawn'), (True, ''))          # leaving frees the whole group
        self.assertIn('Gus', self.g.free_names('detective'))

    def test_suspect_swap_restores_the_alias(self):
        self.g.add_to_lobby('Ovaltine Jenkins', 's1', '#111111'); self.g.add_to_lobby('Jules', 's2', '#2244cc')
        self.assertEqual(self.g.set_mrx('s1')[1], [('Ovaltine Jenkins', 'Yang')])
        self.assertEqual(sorted(self.g.set_mrx('s2')[1]), [('Jules', 'Yang'), ('Yang', 'Ovaltine Jenkins')])

    def test_visions_come_from_shawn_whatever_gus_is_called(self):
        self.g.add_to_lobby('Yang', 's0', '#111111'); self.g.set_mrx('s0')
        self.g.add_to_lobby('Shawn', 's1', '#2244cc'); self.g.add_to_lobby('Jazz Hands', 's2', '#22aa33')
        self.g.create_players_from_lobby()
        self.assertEqual(self.g._gifted_player().name, 'Shawn')


class AliasClientTest(unittest.TestCase):
    def setUp(self):
        self.src = inline_script()

    def test_character_of_helper_and_its_users(self):
        fn = extract_function(self.src, 'characterOf')
        self.assertIn('THEME.aliases', fn)
        self.assertIn('characterOf(e.name)', extract_function(self.src, 'freeNames'))
        self.assertIn('THEME.headshots[characterOf(p.name)]', extract_function(self.src, 'avatar'))

    def test_long_aliases_never_widen_a_phone_page(self):
        css = (ROOT / 'static' / 'css' / 'playerLobby.css').read_text()
        self.assertRegex(css, r'#joinForm \.sy-input \{[^}]*width: 0; min-width: 0')
        self.assertRegex(css, r'select\.rename \{[^}]*min-width: 0')

    def test_dropdowns_group_aliases_under_the_character(self):
        fn = extract_function(self.src, 'nameOptions')
        self.assertIn("createElement('optgroup')", fn)
        self.assertIn('nameOptions(', extract_function(self.src, 'renderJoinForm'))
        self.assertIn('nameOptions(', extract_function(self.src, 'renderLobby'))


if __name__ == '__main__':
    unittest.main()
