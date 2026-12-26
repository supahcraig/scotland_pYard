"""Directions: a detective points another detective at a stop. The suspect
is told nothing."""
import unittest

import app as appmod
from game import Game
from tests import test_app_lobby as base

events = base.events


class DirectionModelTest(unittest.TestCase):
    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111')
        self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.add_to_lobby('Sam', 's3', '#22aa33')
        self.game.set_mrx('s1')
        self.mrx, self.dana, self.sam = self.game.create_players_from_lobby()

    def test_direction_is_stored_and_numbered(self):
        d = self.game.add_direction(self.dana, self.sam.player_index, 163)
        self.assertEqual(d, {'id': 1, 'from': 1, 'to': 2, 'stop': 163})
        self.assertEqual(self.game.directions, [d])

    def test_same_director_same_target_replaces(self):
        self.game.add_direction(self.dana, self.sam.player_index, 163)
        d2 = self.game.add_direction(self.dana, self.sam.player_index, 89)
        self.assertEqual([x['stop'] for x in self.game.directions], [89])
        self.assertEqual(d2['id'], 2)

    def test_two_directors_may_point_the_same_detective(self):
        self.game.add_direction(self.dana, self.sam.player_index, 163)
        self.game.add_direction(self.sam, self.sam.player_index, 89)      # and you may direct yourself
        self.assertEqual(len(self.game.directions), 2)

    def test_suspect_neither_directs_nor_is_directed(self):
        self.assertIsNone(self.game.add_direction(self.mrx, self.sam.player_index, 163))
        self.assertIsNone(self.game.add_direction(self.dana, self.mrx.player_index, 163))
        self.assertIsNone(self.game.add_direction(self.dana, 9, 163))
        self.assertIsNone(self.game.add_direction(self.dana, self.sam.player_index, 999))
        self.assertEqual(self.game.directions, [])

    def test_only_the_director_cancels(self):
        d = self.game.add_direction(self.dana, self.sam.player_index, 163)
        self.assertFalse(self.game.cancel_direction(self.sam, d['id']))
        self.assertTrue(self.game.cancel_direction(self.dana, d['id']))
        self.assertFalse(self.game.cancel_direction(self.dana, d['id']))
        self.assertEqual(self.game.directions, [])

    def test_the_targets_move_drops_their_directions(self):
        self.game.add_direction(self.dana, self.sam.player_index, 163)
        self.game.add_direction(self.sam, self.dana.player_index, 89)
        self.assertTrue(self.game.drop_directions_for(self.sam))
        self.assertEqual([x['to'] for x in self.game.directions], [1])
        self.assertFalse(self.game.drop_directions_for(self.sam))

    def test_detective_line_never_reaches_the_suspect(self):
        msg = self.game.add_detective_line('Dana', '#2244cc', '→ Sam: stop 163')
        self.assertTrue(msg['system'])
        self.assertTrue(msg['direction'])          # the phone badge lights for it, unlike a plain system line
        self.assertFalse(msg['to_mrx'])
        self.assertEqual(self.game.chat_for(self.mrx), [])
        self.assertEqual(self.game.chat_for(self.sam), [msg])
        self.assertNotIn(self.mrx, self.game.chat_recipients(msg))


class DirectionSocketTest(base.LobbySocketTest):
    def start_three(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana'); self.join(c3, 'Sam')
        c1.emit('claim_mrx', {})
        c1.emit('start_game', {})
        for c in (c1, c2, c3):
            c.get_received()
        return c1, c2, c3       # c1 is Mr X, Dana is 1, Sam is 2

    def test_direction_reaches_the_detectives_and_not_the_suspect(self):
        mrx, dana, sam = self.start_three()
        tv = self.connect(); tv.emit('watch_table', {}); tv.get_received()
        dana.emit('direct', {'target_index': 2, 'stop': 163})
        for c in (dana, sam):
            rec = c.get_received()
            self.assertEqual(events(rec, 'directions')[0]['list'], [{'id': 1, 'from': 1, 'to': 2, 'stop': 163}])
            line = events(rec, 'chat')[0]
            self.assertTrue(line['system'])
            self.assertTrue(line['direction'])
            self.assertEqual(line['name'], 'Dana')                 # the director, in their colour
            self.assertEqual(line['text'], '→ Sam: stop 163')      # the text no longer repeats the name
        for c in (mrx, tv):
            rec = c.get_received()
            self.assertEqual(events(rec, 'directions'), [])
            self.assertEqual(events(rec, 'chat'), [])

    def test_suspect_may_not_direct(self):
        mrx, dana, sam = self.start_three()
        mrx.emit('direct', {'target_index': 2, 'stop': 163})
        self.assertTrue(events(mrx.get_received(), 'action_rejected'))
        self.assertEqual(events(sam.get_received(), 'directions'), [])

    def test_director_cancels_for_everyone_and_others_cannot(self):
        mrx, dana, sam = self.start_three()
        dana.emit('direct', {'target_index': 2, 'stop': 163})
        dana.get_received(); sam.get_received()
        sam.emit('cancel_direction', {'id': 1})
        self.assertTrue(events(sam.get_received(), 'action_rejected'))
        dana.emit('cancel_direction', {'id': 1})
        self.assertEqual(events(sam.get_received(), 'directions')[0]['list'], [])
        self.assertEqual(events(dana.get_received(), 'directions')[0]['list'], [])

    def test_targets_move_clears_the_direction(self):
        mrx, dana, sam = self.start_three()
        g = appmod.game
        dana.emit('direct', {'target_index': 2, 'stop': 163})
        dana.get_received(); sam.get_received()
        # Mr X moves, then Dana, then Sam: his move drops the arrow
        for c, p in ((mrx, g.players[0]), (dana, g.players[1]), (sam, g.players[2])):
            move = p.potential_destinations(g.G, blocked=appmod.blocked_for(p))[0]
            c.emit('player_move', move)
            mrx.get_received()
            if c is sam:
                lists = [e['list'] for e in events(dana.get_received(), 'directions')]
                self.assertEqual(lists[-1], [])
            else:
                dana.get_received(); sam.get_received()

    def test_rejoin_resends_directions(self):
        mrx, dana, sam = self.start_three()
        dana.emit('direct', {'target_index': 2, 'stop': 163})
        token = [e for e in events(sam.get_received(), 'you_joined')]
        rec = self.connect()
        rec.emit('rejoin', {'token': appmod.game.players[2].token})
        got = events(rec.get_received(), 'directions')
        self.assertEqual(got[-1]['list'][0]['stop'], 163)


if __name__ == '__main__':
    unittest.main()
