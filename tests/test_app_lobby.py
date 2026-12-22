import unittest

import app as appmod
from app import app, socketio
from game import Game


def events(received, name):
    return [e['args'][0] if e['args'] else {} for e in received if e['name'] == name]


class LobbySocketTest(unittest.TestCase):
    def setUp(self):
        appmod.game = Game()
        self.clients = []

    def tearDown(self):
        for c in self.clients:
            if c.is_connected():
                c.disconnect()

    def connect(self):
        c = socketio.test_client(app)
        c.get_received()
        self.clients.append(c)
        return c

    def join(self, client, name, color='#ff0000'):
        client.emit('join_lobby', {'name': name, 'color': color})
        rec = client.get_received()
        for other in self.clients:
            if other is not client:
                other.get_received()
        return rec

    def test_connect_sends_lobby_state(self):
        c = self.connect()
        # get_received was drained in connect(); reconnect to observe
        c2 = socketio.test_client(app)
        self.clients.append(c2)
        self.assertTrue(events(c2.get_received(), 'lobby_updated'))

    def test_join_replies_you_joined_and_broadcasts_lobby(self):
        c = self.connect()
        rec = self.join(c, 'Craig')
        joined = events(rec, 'you_joined')[0]
        self.assertTrue(joined['is_host'])
        self.assertTrue(joined['sid'])
        lobby = events(rec, 'lobby_updated')[0]
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Craig'])
        self.assertEqual(lobby['host_sid'], joined['sid'])
        self.assertFalse(lobby['can_start'])

    def test_second_joiner_is_not_host(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        rec = self.join(c2, 'Dana')
        self.assertFalse(events(rec, 'you_joined')[0]['is_host'])

    def test_claim_mrx_for_self(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        lobby = events(c1.get_received(), 'lobby_updated')[-1]
        roles = {e['name']: e['role'] for e in lobby['lobby']}
        self.assertEqual(roles, {'Craig': 'detective', 'Dana': 'mrx'})
        self.assertTrue(lobby['can_start'])

    def test_non_host_cannot_assign_mrx_to_someone_else(self):
        c1, c2 = self.connect(), self.connect()
        host_sid = events(self.join(c1, 'Craig'), 'you_joined')[0]['sid']
        self.join(c2, 'Dana')
        c2.emit('claim_mrx', {'target_sid': host_sid})
        rec = c2.get_received()
        self.assertTrue(events(rec, 'action_rejected'))
        self.assertFalse(any(e['role'] == 'mrx' for e in appmod.game.lobby))

    def test_host_can_assign_mrx_to_someone_else(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        dana_sid = events(self.join(c2, 'Dana'), 'you_joined')[0]['sid']
        c1.emit('claim_mrx', {'target_sid': dana_sid})
        c1.get_received()
        roles = {e['name']: e['role'] for e in appmod.game.lobby}
        self.assertEqual(roles['Dana'], 'mrx')

    def test_color_change_updates_lobby_entry(self):
        c1 = self.connect()
        self.join(c1, 'Craig')
        c1.emit('color_change', {'color': '#abcdef'})
        lobby = events(c1.get_received(), 'lobby_updated')[-1]
        self.assertEqual(lobby['lobby'][0]['color'], '#abcdef')

    def test_non_host_cannot_start(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        c1.get_received(); c2.get_received()
        c2.emit('start_game', {})
        self.assertTrue(events(c2.get_received(), 'action_rejected'))
        self.assertFalse(appmod.game.started)

    def test_host_cannot_start_without_mrx(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c1.emit('start_game', {})
        rejected = events(c1.get_received(), 'action_rejected')
        self.assertEqual(rejected[0]['reason'], 'Nobody has claimed Mr X yet')
        self.assertFalse(appmod.game.started)

    def test_host_starts_and_mrx_gets_first_turn(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        c1.get_received(); c2.get_received()
        c1.emit('start_game', {})
        rec1, rec2 = c1.get_received(), c2.get_received()
        self.assertTrue(appmod.game.started)
        self.assertEqual(appmod.game.players[0].name, 'Dana')
        self.assertEqual(events(rec2, 'initial_player_state')[0]['role'], 'Mr. X')
        self.assertEqual(events(rec1, 'initial_player_state')[0]['role'], 'Detective')
        self.assertTrue(events(rec2, 'your_turn'))
        self.assertTrue(events(rec1, 'waiting'))

    def test_join_after_start_is_rejected(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        c3 = self.connect()
        rec = self.join(c3, 'Late')
        self.assertTrue(events(rec, 'action_rejected'))
        self.assertEqual(len(appmod.game.lobby), 2)

    def test_non_host_cannot_reset(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        before = appmod.game
        c2.emit('reset_game', {})
        self.assertTrue(events(c2.get_received(), 'action_rejected'))
        self.assertIs(appmod.game, before)

    def test_host_reset_broadcasts_game_reset(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        before = appmod.game
        c1.emit('reset_game', {})
        self.assertTrue(events(c2.get_received(), 'game_reset'))
        self.assertIsNot(appmod.game, before)
        self.assertEqual(appmod.game.lobby, [])

    def test_disconnect_before_start_removes_entry(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        c1.get_received()
        c2.disconnect()
        lobby = events(c1.get_received(), 'lobby_updated')[-1]
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Craig'])
        self.assertFalse(lobby['can_start'])


if __name__ == '__main__':
    unittest.main()
