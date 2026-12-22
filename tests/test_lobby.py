import unittest

from game import Game
from player import Detective, MrX


class LobbyTest(unittest.TestCase):
    def setUp(self):
        self.game = Game()

    def join(self, name, sid, color='#ff0000'):
        return self.game.add_to_lobby(name, sid, color)

    def test_first_joiner_is_host(self):
        self.join('Craig', 's1')
        self.join('Dana', 's2')
        self.assertEqual(self.game.host_sid, 's1')

    def test_empty_lobby_has_no_host(self):
        self.assertIsNone(self.game.host_sid)

    def test_new_entries_default_to_detective(self):
        entry = self.join('Craig', 's1')
        self.assertEqual(entry['role'], 'detective')

    def test_remove_from_lobby(self):
        self.join('Craig', 's1')
        self.join('Dana', 's2')
        self.game.remove_from_lobby('s1')
        self.assertEqual([e['sid'] for e in self.game.lobby], ['s2'])
        self.assertEqual(self.game.host_sid, 's2')

    def test_set_mrx_replaces_previous_holder(self):
        self.join('Craig', 's1')
        self.join('Dana', 's2')
        self.game.set_mrx('s1')
        self.game.set_mrx('s2')
        roles = {e['sid']: e['role'] for e in self.game.lobby}
        self.assertEqual(roles, {'s1': 'detective', 's2': 'mrx'})

    def test_removing_mrx_holder_leaves_role_unheld(self):
        self.join('Craig', 's1')
        self.join('Dana', 's2')
        self.game.set_mrx('s1')
        self.game.remove_from_lobby('s1')
        self.assertFalse(any(e['role'] == 'mrx' for e in self.game.lobby))

    def test_set_color(self):
        self.join('Craig', 's1')
        self.game.set_color('s1', '#123456')
        self.assertEqual(self.game.lobby[0]['color'], '#123456')

    def test_duplicate_names_are_distinct_entries(self):
        self.join('Craig', 's1')
        self.join('Craig', 's2')
        self.game.set_mrx('s2')
        roles = {e['sid']: e['role'] for e in self.game.lobby}
        self.assertEqual(roles, {'s1': 'detective', 's2': 'mrx'})

    def test_cannot_start_without_mrx(self):
        self.join('Craig', 's1')
        self.join('Dana', 's2')
        ok, reason = self.game.can_start()
        self.assertFalse(ok)
        self.assertEqual(reason, 'Nobody has claimed Mr X yet')

    def test_cannot_start_without_detective(self):
        self.join('Craig', 's1')
        self.game.set_mrx('s1')
        ok, reason = self.game.can_start()
        self.assertFalse(ok)
        self.assertEqual(reason, 'Need at least one detective')

    def test_can_start_with_one_mrx_and_a_detective(self):
        self.join('Craig', 's1')
        self.join('Dana', 's2')
        self.game.set_mrx('s2')
        self.assertEqual(self.game.can_start(), (True, ''))

    def test_lobby_state_is_a_copy(self):
        self.join('Craig', 's1')
        state = self.game.lobby_state()
        state[0]['name'] = 'Nope'
        self.assertEqual(self.game.lobby[0]['name'], 'Craig')


class CreatePlayersFromLobbyTest(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.game.add_to_lobby('Craig', 's1', '#111111')
        self.game.add_to_lobby('Dana', 's2', '#222222')
        self.game.add_to_lobby('Dee', 's3', '#333333')
        self.game.set_mrx('s2')
        self.players = self.game.create_players_from_lobby()

    def test_mrx_is_player_zero(self):
        self.assertIsInstance(self.players[0], MrX)
        self.assertEqual(self.players[0].name, 'Dana')

    def test_detectives_follow_in_join_order(self):
        self.assertEqual([p.name for p in self.players[1:]], ['Craig', 'Dee'])
        self.assertTrue(all(isinstance(p, Detective) for p in self.players[1:]))

    def test_colours_sids_and_indexes_carry_over(self):
        self.assertEqual([p.sid for p in self.players], ['s2', 's1', 's3'])
        self.assertEqual([p.color for p in self.players], ['#222222', '#111111', '#333333'])
        self.assertEqual([p.player_index for p in self.players], [0, 1, 2])

    def test_players_have_distinct_starting_positions(self):
        self.assertEqual(len({p.position for p in self.players}), 3)

    def test_roles_and_turn_flags_are_set(self):
        self.assertEqual([p.role for p in self.players], ['Mr. X', 'Detective', 'Detective'])
        self.assertEqual([p.my_turn for p in self.players], [True, False, False])

    def test_game_is_marked_started(self):
        self.assertTrue(self.game.started)
        self.assertIs(self.game.players, self.players)

    def test_player_for_sid(self):
        self.assertEqual(self.game.player_for_sid('s3').name, 'Dee')
        self.assertIsNone(self.game.player_for_sid('nope'))


if __name__ == '__main__':
    unittest.main()
