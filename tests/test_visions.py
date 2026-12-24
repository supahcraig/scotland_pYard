import unittest

from game import Game


def psych_game(names=('Shawn', 'Gus'), gift=True):
    g = Game(); g.set_theme('psych')
    assert g.add_to_lobby('Lassie', 's0', '#111111') is not None
    for i, n in enumerate(names, 1):
        assert g.add_to_lobby(n, f's{i}', '#%02x44cc' % (i * 40)) is not None
    g.set_mrx('s0')          # Lassie becomes Yang
    assert g.lobby[0]['name'] == 'Yang'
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
        g = Game('scotland_yard'); g.add_to_lobby('X', 's0', '#111111'); g.set_mrx('s0'); g.add_to_lobby('Shawn', 's1', '#2244cc')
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
