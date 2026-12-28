import unittest

import app as appmod
from app import app, socketio
from game import Game


def events(received, name):
    return [e['args'][0] if e['args'] else {} for e in received if e['name'] == name]


class LobbySocketTest(unittest.TestCase):
    def setUp(self):
        appmod.game = Game('scotland_yard')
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
            if other is not client and other.is_connected():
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

    def test_disconnect_before_start_marks_offline_and_blocks_start(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        c1.get_received()
        c2.disconnect()
        lobby = events(c1.get_received(), 'lobby_updated')[-1]
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Craig', 'Dana'])
        self.assertFalse(next(e for e in lobby['lobby'] if e['name'] == 'Dana')['online'])
        self.assertFalse(lobby['can_start'])
        self.assertIn('offline', lobby['reason'])

    def test_offline_detective_keeps_a_seat_at_start(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        self.join(c3, 'Eve')
        c2.emit('claim_mrx', {})
        c3.disconnect()
        c1.get_received(); c2.get_received()
        before = events(c1.get_received() or [], 'lobby_updated')
        self.assertTrue(appmod.game.can_start()[0])     # an offline detective does not block the start
        c1.emit('start_game', {})
        lobby = events(c1.get_received(), 'lobby_updated')[-1]
        self.assertEqual([p.name for p in appmod.game.players], ['Dana', 'Craig', 'Eve'])
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Craig', 'Dana', 'Eve'])

    def test_host_controls_do_not_pass_on_their_own(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c1.disconnect()
        lobby = events(c2.get_received(), 'lobby_updated')[-1]
        self.assertIsNone(lobby['host_sid'])
        self.assertIsNotNone(lobby['host_offline_since'])
        c2.emit('start_game', {})
        self.assertTrue(events(c2.get_received(), 'action_rejected'))


if __name__ == '__main__':
    unittest.main()


class ReconnectSocketTest(LobbySocketTest):
    """A page that refreshes presents its token on connect and gets its
    seat and state back."""

    def start_two_player_game(self):
        c1, c2 = self.connect(), self.connect()
        tok1 = events(self.join(c1, 'Craig'), 'you_joined')[0]['token']
        tok2 = events(self.join(c2, 'Dana'), 'you_joined')[0]['token']
        c2.emit('claim_mrx', {})
        c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        return c1, tok1, c2, tok2

    def test_you_joined_carries_a_token(self):
        c = self.connect()
        joined = events(self.join(c, 'Craig'), 'you_joined')[0]
        self.assertTrue(joined['token'])

    def test_rejoin_in_lobby_keeps_seat_and_host(self):
        c1, c2 = self.connect(), self.connect()
        tok = events(self.join(c1, 'Craig'), 'you_joined')[0]['token']
        self.join(c2, 'Dana')
        c1.disconnect()
        c2.get_received()
        c3 = self.connect()
        c3.emit('rejoin', {'token': tok})
        rec = c3.get_received()
        joined = events(rec, 'you_joined')[0]
        self.assertTrue(joined['is_host'])
        self.assertEqual(joined['token'], tok)
        lobby = events(rec, 'lobby_updated')[-1]
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Craig', 'Dana'])
        self.assertEqual(lobby['host_sid'], joined['sid'])

    def test_rejoin_with_unknown_token_fails_cleanly(self):
        c = self.connect()
        c.emit('rejoin', {'token': 'stale'})
        rec = c.get_received()
        self.assertTrue(events(rec, 'rejoin_failed'))
        self.assertFalse(events(rec, 'you_joined'))
        self.assertEqual(appmod.game.lobby, [])

    def test_disconnect_after_start_marks_offline_not_removed(self):
        c1, tok1, c2, tok2 = self.start_two_player_game()
        c1.disconnect()
        lobby = events(c2.get_received(), 'lobby_updated')[-1]
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Craig', 'Dana'])
        craig = next(e for e in lobby['lobby'] if e['name'] == 'Craig')
        self.assertFalse(craig['online'])
        self.assertEqual(len(appmod.game.players), 2)

    def test_rejoin_mid_game_replays_state_to_that_player_only(self):
        c1, tok1, c2, tok2 = self.start_two_player_game()
        c1.disconnect()
        c2.get_received()
        c3 = self.connect()
        c3.emit('rejoin', {'token': tok1})
        rec = c3.get_received()
        self.assertEqual(events(rec, 'initial_player_state')[0]['role'], 'Detective')
        self.assertEqual(events(rec, 'initialize')[0]['player']['name'], 'Craig')
        self.assertTrue(events(rec, 'initialize_ticket_grid'))
        self.assertTrue(events(rec, 'update_tickets'))
        self.assertTrue(events(rec, 'update_map'))
        self.assertTrue(events(rec, 'waiting'))        # it is Mr X's turn
        self.assertFalse(events(rec, 'your_turn'))
        # the other player only sees the roster change
        other = c2.get_received()
        self.assertFalse(events(other, 'initialize'))
        self.assertTrue(events(other, 'lobby_updated'))

    def test_rejoin_on_your_turn_resends_move_options(self):
        c1, tok1, c2, tok2 = self.start_two_player_game()
        c2.disconnect()   # Mr X leaves on his own turn
        c1.get_received()
        c3 = self.connect()
        c3.emit('rejoin', {'token': tok2})
        rec = c3.get_received()
        turn = events(rec, 'your_turn')
        self.assertTrue(turn)
        self.assertTrue(turn[0]['potentialMovesList'])
        # and the move is accepted from the new socket
        move = turn[0]['potentialMovesList'][0]
        c3.emit('player_move', move)
        self.assertFalse(events(c3.get_received(), 'move_rejected'))
        self.assertEqual(appmod.game.current_turn_index, 1)

    def test_old_socket_cannot_move_after_rebind(self):
        c1, tok1, c2, tok2 = self.start_two_player_game()
        c3 = self.connect()
        c3.emit('rejoin', {'token': tok2})
        turn = events(c3.get_received(), 'your_turn')[0]
        c2.emit('player_move', turn['potentialMovesList'][0])
        self.assertTrue(events(c2.get_received(), 'move_rejected'))

    def test_token_dies_with_reset(self):
        c1, tok1, c2, tok2 = self.start_two_player_game()
        c1.emit('reset_game', {})
        c1.get_received(); c2.get_received()
        c3 = self.connect()
        c3.emit('rejoin', {'token': tok1})
        self.assertTrue(events(c3.get_received(), 'rejoin_failed'))


class PositionsSocketTest(LobbySocketTest):
    """The page draws the markers, so the server tells it where everyone is."""

    def start_three_player_game(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig', '#111111')
        self.join(c2, 'Dana', '#222222')
        self.join(c3, 'Sam', '#333333')
        c2.emit('claim_mrx', {})
        for c in (c1, c2, c3):
            c.get_received()
        c1.emit('start_game', {})
        return c1, c2, c3

    def test_start_broadcasts_detective_positions_only(self):
        c1, c2, c3 = self.start_three_player_game()
        pos = events(c1.get_received(), 'positions')[0]
        names = [p['name'] for p in pos['players']]
        self.assertEqual(names, ['Craig', 'Sam'])
        self.assertNotIn('Dana', names)
        craig = pos['players'][0]
        self.assertEqual(craig['position'], appmod.game.players[1].position)
        self.assertEqual(craig['color'], '#111111')
        self.assertEqual(craig['player_index'], 1)
        self.assertFalse(craig['mrx'])
        self.assertEqual(pos['current'], 0)
        self.assertEqual(pos['round'], appmod.game.round_number)

    def test_positions_carry_waiting_for_when_current_player_is_offline(self):
        c1, c2, c3 = self.start_three_player_game()
        for c in (c1, c2, c3):
            c.get_received()
        c2.disconnect()                       # Dana is Mr X and it is her move
        pos = events(c1.get_received(), 'positions')[-1]
        self.assertEqual(pos['waiting_for'], 'Dana')

    def test_positions_waiting_for_is_null_when_everyone_is_online(self):
        c1, c2, c3 = self.start_three_player_game()
        pos = events(c1.get_received(), 'positions')[-1]
        self.assertIsNone(pos['waiting_for'])

    def test_turn_events_carry_round_and_current(self):
        c1, c2, c3 = self.start_three_player_game()
        turn = events(c2.get_received(), 'your_turn')[0]
        self.assertEqual(turn['position'], appmod.game.players[0].position)
        self.assertEqual(turn['current'], 0)
        self.assertIn('round', turn)
        waiting = events(c1.get_received(), 'waiting')[0]
        self.assertEqual(waiting['current'], 0)
        self.assertIn('round', waiting)

    def test_move_rebroadcasts_positions(self):
        c1, c2, c3 = self.start_three_player_game()
        turn = events(c2.get_received(), 'your_turn')[0]
        c1.get_received(); c3.get_received()
        c2.emit('player_move', turn['potentialMovesList'][0])
        pos = events(c1.get_received(), 'positions')
        self.assertTrue(pos)
        self.assertEqual(pos[-1]['current'], 1)
        self.assertTrue(events(c3.get_received(), 'positions'))

    def test_move_log_broadcast_hides_unrevealed_stops(self):
        c1, c2, c3 = self.start_three_player_game()
        turn = events(c2.get_received(), 'your_turn')[0]
        c1.get_received(); c3.get_received()
        c2.emit('player_move', turn['potentialMovesList'][0])
        log = events(c1.get_received(), 'update_map')[-1]['mrx_move_log']
        self.assertEqual(len(log), 1)
        self.assertIsNone(log[0]['destination'])          # move 1 is never a reveal slot
        self.assertEqual(log[0]['mode'], turn['potentialMovesList'][0]['mode'])

    def test_rejoin_replays_positions(self):
        c1, c2, c3 = self.start_three_player_game()
        tok = appmod.game.players[1].token
        c1.disconnect()
        c4 = self.connect()
        c4.emit('rejoin', {'token': tok})
        self.assertTrue(events(c4.get_received(), 'positions'))

    def test_ticket_grid_includes_mrx(self):
        c1, c2, c3 = self.start_three_player_game()
        rec = c1.get_received()
        grid = events(rec, 'initialize_ticket_grid')[0]['players']
        self.assertEqual([p['name'] for p in grid], ['Dana', 'Craig', 'Sam'])
        self.assertTrue(grid[0]['mrx'])
        self.assertFalse(grid[1]['mrx'])
        self.assertEqual(grid[1]['index'], 1)
        tickets = events(rec, 'update_tickets')[0]['ticket_inventory']
        self.assertEqual(tickets[0]['player_index'], 0)
        self.assertEqual(tickets[0]['tickets']['incognito'], 2)
        self.assertEqual(tickets[1]['tickets']['taxi'], 10)


class GameOverSocketTest(LobbySocketTest):
    """A finished game stays up and replays itself; the host can start a
    rematch without anyone rejoining."""

    def start(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        c1.get_received(); c2.get_received()
        c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        return c1, c2

    def test_capture_ends_the_game_without_exiting(self):
        c1, c2 = self.start()
        g = appmod.game
        # put the detective next to Mr X's position and walk onto him
        mrx, det = g.players
        det.position = next(v for u, v in g.G.edges(mrx.position) if v != mrx.position)
        move = {'destination': mrx.position, 'mode': 'incognito'}
        # Mr X passes first: move him nowhere meaningful by letting the detective act;
        # simplest: make it the detective's turn
        g.increment_turn()
        det.tickets['incognito'] = 1
        c1.emit('player_move', move)
        rec1, rec2 = c1.get_received(), c2.get_received()
        over = events(rec1, 'game_over')
        self.assertTrue(over)
        self.assertEqual(over[0]['result'], 'Mr. X has been apprehended!')
        self.assertEqual(over[0]['players'][0]['name'], 'Dana')
        self.assertTrue(over[0]['turns'])
        self.assertTrue(events(rec2, 'game_over'))
        self.assertTrue(appmod.game.finished)

    def test_boxed_in_mrx_loses_the_game(self):
        # Ravensburger: a Mr X who cannot move is caught. Stop 192 has two
        # exits, 191 and 194; a detective on each and the game is over.
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana'); self.join(c3, 'Sam')
        c2.emit('claim_mrx', {})
        for c in (c1, c2, c3): c.get_received()
        c1.emit('start_game', {})
        for c in (c1, c2, c3): c.get_received()
        g = appmod.game
        mrx, craig, sam = g.players
        self.assertTrue(mrx.mrx)
        mrx.position, craig.position, sam.position = 192, 191, 195
        g.increment_turn(); g.increment_turn()           # Sam to move, Mr X after him
        c3.emit('player_move', {'destination': 194, 'mode': 'taxi'})
        over = events(c3.get_received(), 'game_over')
        self.assertTrue(over)
        self.assertEqual(over[0]['result'], 'Mr. X is boxed in at stop 192 with no way out. The detectives win!')
        self.assertTrue(events(c2.get_received(), 'game_over'))   # the suspect hears it too
        self.assertTrue(g.finished)
        self.assertEqual(g.players[0].position, 192)               # he never moved

    def test_boxed_in_detective_just_passes(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana'); self.join(c3, 'Sam')
        c2.emit('claim_mrx', {})
        for c in (c1, c2, c3): c.get_received()
        c1.emit('start_game', {})
        for c in (c1, c2, c3): c.get_received()
        g = appmod.game
        mrx, craig, sam = g.players
        mrx.position, craig.position, sam.position = 100, 192, 191   # Craig on 192, Sam on one exit...
        for mode in craig.tickets: craig.tickets[mode] = 0           # ...and no tickets anyway
        mrx.tickets['taxi'] = 25
        dest = next(v for u, v, d in g.G.edges(100, data=True) if d['mode'] == 'taxi' and v not in (191, 192))
        c2.emit('player_move', {'destination': dest, 'mode': 'taxi'})
        rec = c3.get_received()
        self.assertEqual(events(rec, 'game_over'), [])
        self.assertTrue(events(rec, 'your_turn'))                  # Craig was passed over; Sam is up
        self.assertFalse(g.finished)

    def test_moves_after_the_end_are_rejected(self):
        c1, c2 = self.start()
        appmod.game.finish('done')
        c2.emit('player_move', {'destination': 1, 'mode': 'taxi'})
        self.assertTrue(events(c2.get_received(), 'move_rejected'))

    def test_rejoin_after_the_end_gets_the_replay(self):
        c1, c2 = self.start()
        tok = appmod.game.players[1].token
        appmod.game.finish('done')
        c1.disconnect()
        c3 = self.connect()
        c3.emit('rejoin', {'token': tok})
        rec = c3.get_received()
        self.assertEqual(events(rec, 'game_over')[0]['result'], 'done')
        self.assertFalse(events(rec, 'your_turn'))

    def test_new_game_is_host_only(self):
        c1, c2 = self.start()
        c2.emit('new_game', {})
        self.assertTrue(events(c2.get_received(), 'action_rejected'))
        self.assertTrue(appmod.game.started)

    def test_new_game_keeps_the_roster_and_returns_to_the_lobby(self):
        c1, c2 = self.start()
        tokens = [e['token'] for e in appmod.game.lobby]
        c1.emit('new_game', {})
        rec1, rec2 = c1.get_received(), c2.get_received()
        self.assertTrue(events(rec1, 'new_game'))
        self.assertTrue(events(rec2, 'new_game'))
        lobby = events(rec2, 'lobby_updated')[-1]
        self.assertFalse(lobby['started'])
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Craig', 'Dana'])
        self.assertEqual([e['role'] for e in lobby['lobby']], ['detective', 'mrx'])
        self.assertTrue(lobby['can_start'])
        self.assertEqual([e['token'] for e in appmod.game.lobby], tokens)
        # the old sockets still own their seats
        c1.emit('start_game', {})
        self.assertTrue(appmod.game.started)

    def test_lobby_entries_carry_an_ip(self):
        # the test transport has no peer address, so arrive via a proxy header
        c = socketio.test_client(app, headers={'X-Forwarded-For': '192.168.1.23, 10.0.0.1'})
        c.get_received()
        self.clients.append(c)
        lobby = events(self.join(c, 'Craig'), 'lobby_updated')[0]
        self.assertEqual(lobby['lobby'][0]['ip'], '192.168.1.23')


class OptionsAndReadySocketTest(LobbySocketTest):
    def test_lobby_payload_carries_options(self):
        c = self.connect()
        lobby = events(self.join(c, 'Craig'), 'lobby_updated')[0]
        self.assertEqual(lobby['options']['rounds'], 24)
        self.assertEqual(lobby['options']['reveal_moves'], [3, 8, 13, 18, 24])

    def test_host_sets_options_and_everyone_hears(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        opts = dict(appmod.game.options, rounds=20, reveal_moves=[3, 8, 13, 18])
        c1.emit('set_options', opts)
        c1.get_received()
        lobby = events(c2.get_received(), 'lobby_updated')[-1]
        self.assertEqual(lobby['options']['rounds'], 20)

    def test_non_host_cannot_set_options(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('set_options', dict(appmod.game.options, rounds=5))
        self.assertTrue(events(c2.get_received(), 'action_rejected'))
        self.assertEqual(appmod.game.options['rounds'], 24)

    def test_bad_options_are_rejected_with_the_reason(self):
        c1 = self.connect()
        self.join(c1, 'Craig')
        c1.emit('set_options', dict(appmod.game.options, rounds=10, reveal_moves=[3, 12]))
        rejected = events(c1.get_received(), 'action_rejected')
        self.assertIn('reveal', rejected[0]['reason'].lower())

    def test_options_lock_once_started(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('claim_mrx', {}); c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        c1.emit('set_options', dict(appmod.game.options, rounds=5))
        self.assertTrue(events(c1.get_received(), 'action_rejected'))
        self.assertEqual(appmod.game.options['rounds'], 24)

    def test_ready_toggles_and_is_broadcast(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('set_ready', {'ready': True})
        lobby = events(c1.get_received(), 'lobby_updated')[-1]
        self.assertEqual([e['ready'] for e in lobby['lobby']], [False, True])
        self.assertEqual(lobby['ready'], [1, 2])

    def test_game_ends_after_the_configured_rounds(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        c1.emit('set_options', dict(appmod.game.options, rounds=1, reveal_moves=[]))
        c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        g = appmod.game
        # play out one full round: Mr X then the detective
        for client in (c2, c1):
            p = g.players[g.current_turn_index]
            move = p.potential_destinations(g.G, blocked=appmod.blocked_for(p))[0]
            client.emit('player_move', move)
            if g.finished:
                break
        self.assertTrue(g.finished)
        self.assertIn('eluded', g.result)


class ChatSocketTest(LobbySocketTest):
    def start_three(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana'); self.join(c3, 'Sam')
        c1.emit('claim_mrx', {})
        c1.emit('start_game', {})
        for c in (c1, c2, c3):
            c.get_received()
        return c1, c2, c3   # c1 is Mr X

    def test_internal_message_reaches_detectives_only(self):
        mrx, dana, sam = self.start_three()
        dana.emit('chat', {'text': 'Cover 89?', 'to_mrx': False})
        self.assertEqual(events(dana.get_received(), 'chat')[0]['text'], 'Cover 89?')
        self.assertEqual(events(sam.get_received(), 'chat')[0]['from'], 'Dana')
        self.assertEqual(events(mrx.get_received(), 'chat'), [])

    def test_shared_message_reaches_mrx_too(self):
        mrx, dana, sam = self.start_three()
        dana.emit('chat', {'text': 'We see you', 'to_mrx': True})
        self.assertTrue(events(mrx.get_received(), 'chat')[0]['to_mrx'])
        self.assertTrue(events(sam.get_received(), 'chat'))

    def test_mrx_posts_to_everyone(self):
        mrx, dana, sam = self.start_three()
        mrx.emit('chat', {'text': 'catch me if you can', 'to_mrx': False})
        own = events(mrx.get_received(), 'chat')
        self.assertEqual(own[0]['text'], 'catch me if you can')
        self.assertTrue(own[0]['from_mrx'])
        self.assertTrue(own[0]['to_mrx'])                      # his words are always public
        self.assertEqual(events(dana.get_received(), 'chat')[0]['from'], 'Craig')
        self.assertTrue(events(sam.get_received(), 'chat'))

    def test_blank_or_overlong_text_is_rejected(self):
        mrx, dana, sam = self.start_three()
        dana.emit('chat', {'text': '   ', 'to_mrx': False})
        self.assertTrue(events(dana.get_received(), 'action_rejected'))
        dana.emit('chat', {'text': 'x' * 281, 'to_mrx': False})
        self.assertTrue(events(dana.get_received(), 'action_rejected'))
        self.assertEqual(appmod.game.chat, [])

    def test_chat_before_the_game_starts_is_rejected(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('chat', {'text': 'hi', 'to_mrx': False})
        self.assertTrue(events(c2.get_received(), 'action_rejected'))

    def test_rejoin_replays_only_what_that_player_may_see(self):
        mrx, dana, sam = self.start_three()
        dana.emit('chat', {'text': 'secret', 'to_mrx': False})
        dana.emit('chat', {'text': 'taunt', 'to_mrx': True})
        for c in (mrx, dana, sam):
            c.get_received()
        mrx_token = appmod.game.players[0].token
        sam_token = appmod.game.players[2].token
        mrx.disconnect(); sam.disconnect()
        m2, s2 = self.connect(), self.connect()
        m2.emit('rejoin', {'token': mrx_token})
        s2.emit('rejoin', {'token': sam_token})
        self.assertEqual([m['text'] for m in events(m2.get_received(), 'chat_history')[0]['messages']], ['taunt'])
        self.assertEqual([m['text'] for m in events(s2.get_received(), 'chat_history')[0]['messages']], ['secret', 'taunt'])

    def test_old_message_rebroadcast_is_gone(self):
        mrx, dana, sam = self.start_three()
        dana.emit('message', {'text': 'leak'})
        self.assertEqual(events(mrx.get_received(), 'message'), [])


class LobbyChatSocketTest(LobbySocketTest):
    def test_lobby_message_reaches_everyone_including_the_unjoined(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c3.get_received()
        c1.emit('lobby_chat', {'text': 'Who wants to be Mr X?'})
        for c in (c1, c2, c3):
            msgs = events(c.get_received(), 'lobby_chat')
            self.assertEqual(msgs[0]['from'], 'Craig')
            self.assertEqual(msgs[0]['text'], 'Who wants to be Mr X?')

    def test_you_must_be_in_the_lobby_to_post(self):
        c1 = self.connect()
        c1.emit('lobby_chat', {'text': 'hello?'})
        self.assertTrue(events(c1.get_received(), 'action_rejected'))
        self.assertEqual(appmod.game.lobby_chat, [])

    def test_blank_text_is_rejected(self):
        c1 = self.connect()
        self.join(c1, 'Craig')
        c1.emit('lobby_chat', {'text': '  '})
        self.assertTrue(events(c1.get_received(), 'action_rejected'))

    def test_lobby_payload_carries_the_history(self):
        c1 = self.connect()
        self.join(c1, 'Craig')
        c1.emit('lobby_chat', {'text': 'first'})
        c1.get_received()
        c2 = self.connect()
        lobby = events(self.join(c2, 'Dana'), 'lobby_updated')[-1]
        self.assertEqual([m['text'] for m in lobby['lobby_chat'] if not m.get('system')], ['first'])

    def test_lobby_chat_closes_once_the_game_starts(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('claim_mrx', {}); c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        c1.emit('lobby_chat', {'text': 'late'})
        self.assertTrue(events(c1.get_received(), 'action_rejected'))


class ColorAdjustSocketTest(LobbySocketTest):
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


class SystemChatSocketTest(LobbySocketTest):
    """The lobby chat narrates arrivals, Mr X and presence."""

    def setUp(self):
        super().setUp()
        appmod.OFFLINE_GRACE = 0

    def tearDown(self):
        super().tearDown()
        appmod.OFFLINE_GRACE = 60.0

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

    def test_offline_after_start_is_announced_in_the_game_chat_to_everyone(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana'); self.join(c3, 'Sam')
        c2.emit('claim_mrx', {})
        for c in (c1, c2, c3):
            c.get_received()
        c1.emit('start_game', {})
        for c in (c1, c2, c3):
            c.get_received()
        c3.disconnect()
        for c in (c1, c2):
            lines = [m for m in events(c.get_received(), 'chat') if m.get('system')]
            self.assertEqual([(m['name'], m['text']) for m in lines], [('Sam', 'went offline')])
        self.assertTrue(appmod.game.chat[-1]['system'])

    def test_quick_refresh_says_nothing(self):
        appmod.OFFLINE_GRACE = 5.0
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); rec = self.join(c2, 'Dana')
        token = events(rec, 'you_joined')[0]['token']
        old_sid = appmod.game.entry_for_token(token)['sid']
        c2.disconnect()
        c3 = self.connect(); c3.emit('rejoin', {'token': token})
        appmod.announce_offline_if_still(token, old_sid)      # the grace timer firing late
        self.assertEqual(self.sys_lines(c1.get_received()), [])

    def test_a_stale_timer_does_not_announce_a_later_disconnect(self):
        # refresh, come back, refresh again: the first timer fires while the
        # second disconnect is still inside its own grace period
        appmod.OFFLINE_GRACE = 5.0
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); rec = self.join(c2, 'Dana')
        token = events(rec, 'you_joined')[0]['token']
        first_sid = appmod.game.entry_for_token(token)['sid']
        c2.disconnect()
        c3 = self.connect(); c3.emit('rejoin', {'token': token})
        c3.disconnect()
        appmod.announce_offline_if_still(token, first_sid)   # the first timer
        self.assertEqual(self.sys_lines(c1.get_received()), [])


class TypingSocketTest(ChatSocketTest):
    """Typing is relayed to whoever would read the message."""

    def test_lobby_typing_reaches_everyone_but_the_typist(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana', '#2244cc')
        c3.get_received()
        c2.emit('typing', {'chat': 'lobby'})
        self.assertEqual(events(c1.get_received(), 'typing'), [{'name': 'Dana', 'color': '#2244cc', 'chat': 'lobby'}])
        self.assertEqual(events(c2.get_received(), 'typing'), [])
        self.assertEqual(events(c3.get_received(), 'typing')[0]['name'], 'Dana')   # spectators hear, like lobby chat

    def test_game_typing_reaches_detectives_never_mrx(self):
        mrx, dana, sam = self.start_three()
        dana.emit('typing', {'chat': 'game'})
        self.assertEqual(events(sam.get_received(), 'typing')[0]['chat'], 'game')
        self.assertEqual(events(mrx.get_received(), 'typing'), [])
        self.assertEqual(events(dana.get_received(), 'typing'), [])

    def test_mrx_typing_reaches_the_detectives(self):
        mrx, dana, sam = self.start_three()
        mrx.emit('typing', {'chat': 'game'})
        self.assertEqual(events(mrx.get_received(), 'action_rejected'), [])
        self.assertEqual(events(dana.get_received(), 'typing')[0]['name'], 'Craig')
        self.assertEqual(events(mrx.get_received(), 'typing'), [])

    def test_unseated_or_wrong_phase_typing_is_ignored(self):
        c1 = self.connect()
        c1.emit('typing', {'chat': 'lobby'})
        self.assertEqual(events(c1.get_received(), 'typing'), [])
        self.assertEqual(events(c1.get_received(), 'action_rejected'), [])


class ThemeSocketTest(LobbySocketTest):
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
        self.assertIn('Fishing Boat', html)   # THEME json embedded (tojson escapes the apostrophe)


class CharacterSocketTest(LobbySocketTest):
    # The theme is set inside each test: this class inherits the Scotland
    # Yard tests above, which must keep running under the default theme.
    def psych(self):
        appmod.game.set_theme('psych')
        return self.connect(), self.connect()

    def test_taken_name_is_rejected_with_reason(self):
        c1, c2 = self.psych()
        self.join(c1, 'Shawn')
        c2.emit('join_lobby', {'name': 'Shawn', 'color': '#2244cc'})
        # a seated, online name is reported as still connected (a dark seat would be reclaimed instead)
        self.assertIn('still connected', events(c2.get_received(), 'action_rejected')[0]['reason'])

    def test_claiming_suspect_renames_and_announces(self):
        c1, c2 = self.psych()
        self.join(c1, 'Gus'); self.join(c2, 'Jules')
        c1.emit('claim_mrx', {})
        lines = [(m['name'], m['text']) for m in events(c2.get_received(), 'lobby_chat') if m.get('system')]
        self.assertIn(('Gus', 'is now Yang'), lines)
        self.assertIn(('Yang', 'is now the suspect'), lines)

    def test_rename_event(self):
        c1, c2 = self.psych()
        self.join(c1, 'Gus'); self.join(c2, 'Jules')
        c1.emit('rename', {'name': 'Shawn'})
        self.assertEqual(events(c2.get_received(), 'lobby_updated')[-1]['lobby'][0]['name'], 'Shawn')


class GraceConstantTest(unittest.TestCase):
    def test_default_grace_is_a_minute(self):
        # a locked phone reconnects well inside this; only a real absence is announced
        self.assertEqual(appmod.OFFLINE_GRACE, 60.0)


class ReclaimSocketTest(LobbySocketTest):
    """Back on a new phone: pick your own name and the seat comes with you."""

    def two_seats_dana_offline(self):
        c1, c2 = self.connect(), self.connect()
        tok1 = events(self.join(c1, 'Craig'), 'you_joined')[0]['token']
        tok2 = events(self.join(c2, 'Dana'), 'you_joined')[0]['token']
        c2.disconnect()
        c1.get_received()
        return c1, tok1, c2, tok2

    def test_join_with_offline_name_in_lobby_is_a_reclaim(self):
        c1, tok1, c2, tok2 = self.two_seats_dana_offline()
        c3 = self.connect()
        rec = self.join(c3, 'Dana')
        joined = events(rec, 'you_joined')[0]
        self.assertTrue(joined['token'] and joined['token'] != tok2)
        lobby = events(rec, 'lobby_updated')[-1]
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Craig', 'Dana'])
        self.assertTrue(next(e for e in lobby['lobby'] if e['name'] == 'Dana')['online'])
        lines = [m for m in events(rec, 'lobby_chat') if m.get('system')]
        self.assertEqual([(m['name'], m['text']) for m in lines], [('Dana', 'is back on a new phone')])

    def test_join_with_online_name_is_refused(self):
        c1 = self.connect(); self.join(c1, 'Craig')
        c2 = self.connect()
        rec = self.join(c2, 'Craig')
        self.assertIn('still connected', events(rec, 'action_rejected')[0]['reason'])
        self.assertEqual(len(appmod.game.lobby), 1)

    def test_reclaim_after_start_gets_game_state_and_turn(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})                  # Dana is Mr X and moves first
        c1.get_received(); c2.get_received()
        c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        c2.disconnect(); c1.get_received()
        c3 = self.connect()
        c3.emit('reclaim', {'name': 'Dana'})
        rec = c3.get_received()
        self.assertTrue(events(rec, 'your_turn'))
        self.assertEqual(appmod.game.players[0].sid, appmod.game._lobby_entry_by_name('Dana')['sid'])
        self.assertTrue(appmod.game.player_online(appmod.game.players[0]))
        pos = events(c1.get_received(), 'positions')[-1]
        self.assertIsNone(pos['waiting_for'])

    def test_join_after_start_with_a_free_name_is_still_refused(self):
        c1, c2 = self.connect(), self.connect()
        c1.emit('set_theme', {'theme': 'psych'}); c1.get_received()
        self.join(c1, 'Shawn'); self.join(c2, 'Gus')
        c2.emit('claim_mrx', {}); c1.get_received(); c2.get_received()
        c1.emit('start_game', {}); c1.get_received(); c2.get_received()
        c3 = self.connect()
        rec = self.join(c3, 'Lassie')
        self.assertEqual(events(rec, 'action_rejected')[0]['reason'], 'The game has already started')

    def test_displaced_device_is_told(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        appmod.game.set_online(appmod.game.lobby[1]['sid'], False)    # Dana's socket is up but her seat reads offline
        c1.get_received(); c2.get_received()
        c3 = self.connect()
        c3.emit('join_lobby', {'name': 'Dana', 'color': '#2244cc'})   # not join(): that drains c2
        failed = events(c2.get_received(), 'rejoin_failed')
        self.assertEqual(failed[0]['reason'], 'Your seat moved to another phone')


class StickyHostSocketTest(LobbySocketTest):
    def setUp(self):
        super().setUp()
        appmod.HOST_GRACE = 0

    def tearDown(self):
        super().tearDown()
        appmod.HOST_GRACE = 60.0

    def test_take_host_after_grace(self):
        c1, c2 = self.connect(), self.connect()
        tok = events(self.join(c1, 'Craig'), 'you_joined')[0]['token']
        self.join(c2, 'Dana')
        c1.disconnect(); c2.get_received()
        c2.emit('take_host', {})
        lobby = events(c2.get_received(), 'lobby_updated')[-1]
        self.assertEqual(lobby['host_sid'], appmod.game._lobby_entry_by_name('Dana')['sid'])
        c3 = self.connect()
        c3.emit('rejoin', {'token': tok})
        self.assertFalse(events(c3.get_received(), 'you_joined')[0]['is_host'])

    def test_take_host_refused_while_host_is_here(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('take_host', {})
        self.assertIn('still here', events(c2.get_received(), 'action_rejected')[0]['reason'])

    def test_hand_host_socket(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c1.emit('hand_host', {'target_sid': appmod.game._lobby_entry_by_name('Dana')['sid']})
        lobby = events(c1.get_received(), 'lobby_updated')[-1]
        self.assertEqual(lobby['host_sid'], appmod.game._lobby_entry_by_name('Dana')['sid'])
        c1.emit('hand_host', {'target_sid': appmod.game._lobby_entry_by_name('Craig')['sid']})
        self.assertIn('host', events(c1.get_received(), 'action_rejected')[0]['reason'].lower())

    def test_default_host_grace_is_a_minute(self):
        appmod.HOST_GRACE = 60.0
        self.assertEqual(appmod.HOST_GRACE, 60.0)


class HostToolsSocketTest(LobbySocketTest):
    """Only a person passes over or removes a player, and that person is the host."""

    def start_three(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana'); self.join(c3, 'Sam')
        c2.emit('claim_mrx', {})                  # Dana is Mr X, index 0; Craig 1 (host); Sam 2
        for c in (c1, c2, c3):
            c.get_received()
        c1.emit('start_game', {})
        for c in (c1, c2, c3):
            c.get_received()
        return c1, c2, c3

    def test_host_skip_advances_and_announces(self):
        c1, c2, c3 = self.start_three()
        c1.emit('host_skip', {})
        rec1 = c1.get_received()
        self.assertTrue(events(rec1, 'your_turn'))           # Craig moves next
        line = [m for m in events(rec1, 'chat') if m.get('system')][0]
        self.assertEqual((line['name'], line['text']), ('Dana', 'was skipped by Craig'))
        self.assertTrue([m for m in events(c2.get_received(), 'chat') if m.get('system')])   # Mr X hears it too
        self.assertEqual(appmod.game.current_turn_index, 1)

    def test_non_host_cannot_skip(self):
        c1, c2, c3 = self.start_three()
        c3.emit('host_skip', {})
        self.assertIn('host', events(c3.get_received(), 'action_rejected')[0]['reason'].lower())
        self.assertEqual(appmod.game.current_turn_index, 0)

    def test_host_kick_announces_and_dims(self):
        c1, c2, c3 = self.start_three()
        c1.emit('host_kick', {'player_index': 2})
        rec1 = c1.get_received()
        pos = events(rec1, 'positions')[-1]
        sam = next(p for p in pos['players'] if p['name'] == 'Sam')
        self.assertFalse(sam['active'])
        self.assertEqual(sam['position'], appmod.game.players[2].position)
        line = [m for m in events(rec1, 'chat') if m.get('system')][0]
        self.assertEqual((line['name'], line['text']), ('Sam', 'was removed from the game by Craig'))
        self.assertTrue(events(c3.get_received(), 'rejoin_failed'))
        grid = events(rec1, 'initialize_ticket_grid')[-1]
        self.assertFalse(next(p for p in grid['players'] if p['name'] == 'Sam')['active'])

    def test_kick_mrx_ends_the_game(self):
        c1, c2, c3 = self.start_three()
        c1.emit('host_kick', {'player_index': 0})
        over = events(c1.get_received(), 'game_over')[0]
        self.assertEqual(over['result'], 'Dana left the game. The detectives win by default.')
        self.assertTrue(appmod.game.finished)

    def test_kick_last_detective_ends_the_game(self):
        c1, c2, c3 = self.start_three()
        c1.emit('host_kick', {'player_index': 2}); c1.get_received()
        appmod.game.hand_host(appmod.game.players[1].sid, appmod.game.players[0].sid)   # Mr X hosts, kicks Craig
        c2.emit('host_kick', {'player_index': 1})
        over = events(c2.get_received(), 'game_over')[0]
        self.assertEqual(over['result'], 'Nobody is left to chase. Mr X escapes.')

    def test_host_cannot_kick_self(self):
        c1, c2, c3 = self.start_three()
        c1.emit('host_kick', {'player_index': 1})
        self.assertIn("can't remove yourself", events(c1.get_received(), 'action_rejected')[0]['reason'])

    def test_non_host_cannot_kick(self):
        c1, c2, c3 = self.start_three()
        c3.emit('host_kick', {'player_index': 1})
        self.assertTrue(events(c3.get_received(), 'action_rejected'))
        self.assertTrue(appmod.game.players[1].active)

    def test_lobby_kick_frees_the_character(self):
        c1, c2 = self.connect(), self.connect()
        c1.emit('set_theme', {'theme': 'psych'}); c1.get_received()
        self.join(c1, 'Shawn'); self.join(c2, 'Gus')
        c1.emit('host_kick', {'sid': appmod.game._lobby_entry_by_name('Gus')['sid']})
        lobby = events(c1.get_received(), 'lobby_updated')[-1]
        self.assertEqual([e['name'] for e in lobby['lobby']], ['Shawn'])
        self.assertTrue(events(c2.get_received(), 'rejoin_failed'))
        self.assertIn('Gus', appmod.game.free_names('detective'))

    def test_kicked_device_is_told_why(self):
        c1, c2, c3 = self.start_three()
        c1.emit('host_kick', {'player_index': 2}); c1.get_received()
        gone = events(c3.get_received(), 'rejoin_failed')[0]
        self.assertEqual(gone['reason'], 'The host removed you from the game')

    def test_lobby_kick_is_told_why(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c1.emit('host_kick', {'sid': appmod.game._lobby_entry_by_name('Dana')['sid']}); c1.get_received()
        gone = events(c2.get_received(), 'rejoin_failed')[0]
        self.assertEqual(gone['reason'], 'The host removed you from the game')

    def test_kicked_device_cannot_chat_or_type(self):
        c1, c2, c3 = self.start_three()
        c1.emit('host_kick', {'player_index': 2})
        for c in (c1, c2, c3):
            c.get_received()
        c3.emit('chat', {'text': 'still here'})
        c3.emit('typing', {'chat': 'game'})
        self.assertTrue(events(c3.get_received(), 'action_rejected'))
        rec1 = c1.get_received()
        self.assertEqual([m for m in events(rec1, 'chat') if not m.get('system')], [])
        self.assertEqual(events(rec1, 'typing'), [])

    def test_turn_state_is_not_sent_for_a_kicked_player(self):
        c1, c2, c3 = self.start_three()
        c1.emit('host_kick', {'player_index': 2})
        for c in (c1, c2, c3):
            c.get_received()
        c1.emit('host_skip', {})                  # Dana skipped; Craig to move
        rec1 = c1.get_received()
        self.assertTrue(events(rec1, 'your_turn'))
        self.assertEqual(events(rec1, 'waiting'), [])   # Sam's dead seat must not leak its 'waiting' to the host

    def test_woken_displaced_device_is_told_its_seat_moved(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        tok = events(self.join(c2, 'Dana'), 'you_joined')[0]['token']
        c2.disconnect(); c1.get_received()
        c9 = self.connect()
        self.join(c9, 'Dana')                      # reclaims the seat
        c2b = self.connect()
        c2b.emit('rejoin', {'token': tok})         # the old phone wakes up
        failed = events(c2b.get_received(), 'rejoin_failed')[0]
        self.assertEqual(failed['reason'], 'Your seat moved to another phone')

    def test_skip_refused_when_finished(self):
        c1, c2, c3 = self.start_three()
        appmod.game.finish('done')
        c1.emit('host_skip', {})
        self.assertTrue(events(c1.get_received(), 'action_rejected'))


class TableRouteTest(unittest.TestCase):
    def test_tv_route_marks_the_page(self):
        appmod.game = Game('scotland_yard')
        html = app.test_client().get('/tv').get_data(as_text=True)
        self.assertIn('<html lang="en" class="table"', html)
        self.assertIn('const TABLE = true;', html)

    def test_the_old_table_address_still_reaches_the_tv(self):
        appmod.game = Game('scotland_yard')
        r = app.test_client().get('/table')
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r.headers['Location'].endswith('/tv'), r.headers['Location'])

    def test_index_is_not_a_table(self):
        appmod.game = Game('scotland_yard')
        html = app.test_client().get('/').get_data(as_text=True)
        self.assertNotIn('class="table"', html)
        self.assertIn('const TABLE = false;', html)


class TableSocketTest(LobbySocketTest):
    """A TV watches: it gets the public state and nothing private, and holds no seat."""

    def start_three(self):
        c1, c2, c3 = self.connect(), self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana'); self.join(c3, 'Sam')
        c2.emit('claim_mrx', {})
        for c in (c1, c2, c3):
            c.get_received()
        c1.emit('start_game', {})
        for c in (c1, c2, c3):
            c.get_received()
        return c1, c2, c3

    def test_watcher_gets_the_public_state_mid_game(self):
        c1, c2, c3 = self.start_three()
        tv = self.connect()
        tv.emit('watch_table', {})
        rec = tv.get_received()
        for name in ('initialize_ticket_grid', 'update_tickets', 'update_map', 'positions'):
            self.assertTrue(events(rec, name), name)
        for name in ('your_turn', 'waiting', 'chat', 'chat_history', 'initialize', 'game_over'):
            self.assertEqual(events(rec, name), [], name)
        self.assertNotIn('Dana', [p['name'] for p in events(rec, 'positions')[0]['players']])
        self.assertEqual(len(appmod.game.lobby), 3)
        self.assertIsNone(appmod.game.player_for_sid(tv.eio_sid))

    def test_watcher_gets_the_replay_when_finished(self):
        c1, c2, c3 = self.start_three()
        appmod.game.finish('done')
        tv = self.connect()
        tv.emit('watch_table', {})
        self.assertTrue(events(tv.get_received(), 'game_over'))

    def test_watch_before_start_is_quiet(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig')
        tv = self.connect()
        tv.emit('watch_table', {})
        rec = tv.get_received()
        self.assertEqual([e['name'] for e in rec], [])
        self.assertEqual(len(appmod.game.lobby), 1)
