import unittest

from game import Game, color_distance, distinct_color, TOO_CLOSE
from player import Detective, MrX


class LobbyTest(unittest.TestCase):
    def setUp(self):
        self.game = Game('scotland_yard')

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
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111')
        self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.add_to_lobby('Dee', 's3', '#22aa33')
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
        self.assertEqual([p.color for p in self.players], ['#2244cc', '#111111', '#22aa33'])
        self.assertEqual([p.player_index for p in self.players], [0, 1, 2])

    def test_players_have_distinct_starting_positions(self):
        self.assertEqual(len({p.position for p in self.players}), 3)

    def test_roles_and_turn_flags_are_set(self):
        self.assertEqual([p.role for p in self.players], ['Mr. X', 'Detective', 'Detective'])
        self.assertEqual([p.my_turn for p in self.players], [True, False, False])

    def test_game_is_marked_started(self):
        self.assertTrue(self.game.started)

    def test_player_for_sid(self):
        self.assertEqual(self.game.player_for_sid('s3').name, 'Dee')
        self.assertIsNone(self.game.player_for_sid('nope'))

    def test_offline_seats_still_get_a_player(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#111111'); g.add_to_lobby('Dana', 's2', '#2244cc'); g.add_to_lobby('Dee', 's3', '#22aa33')
        g.set_mrx('s2'); g.set_online('s3', False)
        players = g.create_players_from_lobby()
        self.assertEqual(sorted(p.name for p in players), ['Craig', 'Dana', 'Dee'])
        dee = g.player_for_token(g._lobby_entry('s3')['token'])
        self.assertFalse(g.player_online(dee))
        self.assertTrue(g.player_online(players[0]))


class WaitingForTest(unittest.TestCase):
    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111'); self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.set_mrx('s1'); self.game.create_players_from_lobby()

    def test_none_while_everyone_is_online(self):
        self.assertIsNone(self.game.waiting_for())

    def test_names_the_current_player_when_offline(self):
        self.game.set_online('s1', False)          # Mr X moves first
        self.assertEqual(self.game.waiting_for(), 'Craig')

    def test_not_the_other_player(self):
        self.game.set_online('s2', False)
        self.assertIsNone(self.game.waiting_for())

    def test_none_before_start_or_after_finish(self):
        g = Game('scotland_yard'); g.add_to_lobby('Craig', 's1', '#111111'); g.set_online('s1', False)
        self.assertIsNone(g.waiting_for())
        self.game.set_online('s1', False); self.game.finish('done')
        self.assertIsNone(self.game.waiting_for())


if __name__ == '__main__':
    unittest.main()


class ReconnectModelTest(unittest.TestCase):
    """Identity outlives the socket: each lobby entry carries a secret token
    that a returning browser presents to reclaim its seat."""

    def setUp(self):
        self.game = Game('scotland_yard')
        self.craig = self.game.add_to_lobby('Craig', 's1', '#ff0000')
        self.dana = self.game.add_to_lobby('Dana', 's2', '#00ff00')

    def test_entries_get_distinct_tokens_and_are_online(self):
        self.assertTrue(self.craig['token'])
        self.assertNotEqual(self.craig['token'], self.dana['token'])
        self.assertTrue(self.craig['online'])

    def test_lobby_state_does_not_leak_tokens(self):
        for entry in self.game.lobby_state():
            self.assertNotIn('token', entry)
            self.assertIn('online', entry)

    def test_rebind_moves_entry_to_new_sid_and_keeps_host(self):
        entry = self.game.rebind(self.craig['token'], 's9')
        self.assertEqual(entry['sid'], 's9')
        self.assertEqual(self.game.host_sid, 's9')
        self.assertTrue(entry['online'])

    def test_rebind_unknown_token_returns_none(self):
        self.assertIsNone(self.game.rebind('nope', 's9'))

    def test_rebind_after_start_updates_player_sid_too(self):
        self.game.set_mrx('s2')
        self.game.create_players_from_lobby()
        self.game.rebind(self.dana['token'], 's9')
        self.assertEqual(self.game.players[0].sid, 's9')
        self.assertIs(self.game.player_for_token(self.dana['token']), self.game.players[0])

    def test_set_online_marks_entry(self):
        self.game.set_online('s2', False)
        self.assertFalse(self.game._lobby_entry('s2')['online'])


class OfflineLobbyTest(unittest.TestCase):
    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#ff0000')
        self.game.add_to_lobby('Dana', 's2', '#00ff00')
        self.game.set_mrx('s2')

    def test_host_does_not_pass_while_offline(self):
        self.game.set_online('s1', False)
        self.assertIsNone(self.game.host_sid)        # the seat keeps the controls; nobody can use them yet
        self.assertTrue(self.game.lobby_state()[0]['host_seat'])

    def test_no_host_sid_when_everyone_is_offline(self):
        self.game.set_online('s1', False)
        self.game.set_online('s2', False)
        self.assertIsNone(self.game.host_sid)

    def test_offline_mrx_blocks_start_with_a_reason(self):
        self.game.set_online('s2', False)
        ok, reason = self.game.can_start()
        self.assertFalse(ok)
        self.assertEqual(reason, 'Mr X (Dana) is offline')

    def test_offline_detectives_do_not_count_toward_start(self):
        self.game.set_online('s1', False)
        ok, reason = self.game.can_start()
        self.assertFalse(ok)
        self.assertEqual(reason, 'Need at least one detective')

    def test_start_keeps_offline_entries(self):
        self.game.add_to_lobby('Eve', 's3', '#0000ff')
        self.game.set_online('s3', False)
        players = self.game.create_players_from_lobby()
        self.assertEqual([p.name for p in players], ['Dana', 'Craig', 'Eve'])
        self.assertEqual([e['name'] for e in self.game.lobby], ['Craig', 'Dana', 'Eve'])


class HistoryTest(unittest.TestCase):
    """The game keeps a per-turn record so the end-of-game replay can step
    every player at once, skips included."""

    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111')
        self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.set_mrx('s2')
        self.players = self.game.create_players_from_lobby()

    def test_players_remember_where_they_started(self):
        for p in self.players:
            self.assertEqual(p.start_position, p.position)

    def test_a_move_is_recorded_with_from_and_to(self):
        mrx = self.players[0]
        frm = mrx.position
        move = mrx.potential_destinations(self.game.G)[0]
        self.assertTrue(self.game.move_player(0, move['destination'], move['mode']))
        self.assertEqual(self.game.history, [
            {'turn': 0, 'player_index': 0, 'from': frm, 'to': move['destination'], 'mode': move['mode']}])

    def test_a_skipped_turn_is_recorded(self):
        self.game.increment_turn()           # now Craig's turn (turn 1)
        craig = self.players[1]
        self.game.record_skip(craig)
        self.assertEqual(self.game.history[-1],
                         {'turn': 1, 'player_index': 1, 'from': craig.position, 'to': craig.position, 'mode': 'skip'})

    def test_finish_marks_the_game_over(self):
        self.assertFalse(self.game.finished)
        self.game.finish('Mr. X has been apprehended!')
        self.assertTrue(self.game.finished)
        self.assertEqual(self.game.result, 'Mr. X has been apprehended!')

    def test_replay_payload_shape(self):
        self.game.finish('done')
        payload = self.game.replay_payload()
        self.assertEqual(payload['result'], 'done')
        self.assertEqual([p['name'] for p in payload['players']], ['Dana', 'Craig'])
        self.assertTrue(payload['players'][0]['mrx'])
        self.assertEqual(payload['players'][0]['start'], self.players[0].start_position)
        self.assertEqual(payload['players'][1]['color'], '#111111')
        self.assertEqual(payload['turns'], [])

    def test_rematch_keeps_the_lobby_but_not_the_game(self):
        tokens = [e['token'] for e in self.game.lobby]
        self.game.finish('done')
        fresh = self.game.fresh_for_rematch()
        self.assertFalse(fresh.started)
        self.assertFalse(fresh.finished)
        self.assertEqual(fresh.players, [])
        self.assertEqual(fresh.history, [])
        self.assertEqual([e['name'] for e in fresh.lobby], ['Craig', 'Dana'])
        self.assertEqual([e['token'] for e in fresh.lobby], tokens)
        self.assertEqual([e['role'] for e in fresh.lobby], ['detective', 'mrx'])


class LobbyIpTest(unittest.TestCase):
    def test_entry_carries_the_joiners_ip(self):
        game = Game('scotland_yard')
        e = game.add_to_lobby('Craig', 's1', '#111111', ip='192.168.1.23')
        self.assertEqual(e['ip'], '192.168.1.23')
        self.assertEqual(game.lobby_state()[0]['ip'], '192.168.1.23')

    def test_rebind_updates_the_ip(self):
        game = Game('scotland_yard')
        e = game.add_to_lobby('Craig', 's1', '#111111', ip='192.168.1.23')
        game.rebind(e['token'], 's9', ip='192.168.1.50')
        self.assertEqual(e['ip'], '192.168.1.50')


class OptionsTest(unittest.TestCase):
    """The host tunes the game from the lobby; defaults match the classic rules."""

    def setUp(self):
        self.game = Game('scotland_yard')

    def test_defaults_match_the_classic_game(self):
        self.assertEqual(self.game.options['detective_tickets'], {'taxi': 10, 'bus': 8, 'underground': 4, 'incognito': 0})
        self.assertEqual(self.game.options['mrx_tickets'], {'taxi': 25, 'bus': 25, 'underground': 25, 'incognito': 2})
        self.assertEqual(self.game.options['reveal_moves'], [3, 8, 13, 18, 24])
        self.assertEqual(self.game.options['rounds'], 24)

    def test_set_options_replaces_values(self):
        opts = dict(self.game.options, rounds=20, reveal_moves=[2, 9, 15],
                    detective_tickets={'taxi': 12, 'bus': 9, 'underground': 5})
        ok, reason = self.game.set_options(opts)
        self.assertTrue(ok, reason)
        self.assertEqual(self.game.options['rounds'], 20)
        self.assertEqual(self.game.options['reveal_moves'], [2, 9, 15])
        self.assertEqual(self.game.options['detective_tickets']['taxi'], 12)

    def test_detective_incognito_defaults_to_zero_and_can_be_set(self):
        # an options payload without the key (older page) keeps the default
        ok, reason = self.game.set_options(dict(self.game.options, detective_tickets={'taxi': 12, 'bus': 9, 'underground': 5}))
        self.assertTrue(ok, reason)
        self.assertEqual(self.game.options['detective_tickets']['incognito'], 0)
        ok, reason = self.game.set_options(dict(self.game.options, detective_tickets={'taxi': 12, 'bus': 9, 'underground': 5, 'incognito': 1}))
        self.assertTrue(ok, reason)
        self.assertEqual(self.game.options['detective_tickets']['incognito'], 1)

    def test_a_detective_with_a_black_ticket_may_ride_incognito_edges(self):
        def seated(incognito):
            g = Game('scotland_yard')
            g.set_options(dict(g.options, detective_tickets={'taxi': 5, 'bus': 4, 'underground': 3, 'incognito': incognito}))
            g.add_to_lobby('Craig', 's1', '#111111'); g.add_to_lobby('Dana', 's2', '#2244cc')
            g.set_mrx('s1'); g.create_players_from_lobby()
            return g, g.players[1]
        g, dana = seated(0)
        self.assertEqual(dana.tickets['incognito'], 0)
        self.assertFalse([m for m in dana.potential_destinations(g.G) if m['mode'] == 'incognito'])
        g, dana = seated(1)
        self.assertEqual(dana.tickets['incognito'], 1)
        self.assertTrue([m for m in dana.potential_destinations(g.G) if m['mode'] == 'incognito'])

    def test_reveal_move_past_the_last_round_is_rejected(self):
        ok, reason = self.game.set_options(dict(self.game.options, rounds=10, reveal_moves=[3, 12]))
        self.assertFalse(ok)
        self.assertIn('reveal', reason.lower())
        self.assertEqual(self.game.options['rounds'], 24)

    def test_ticket_counts_must_be_whole_numbers_in_range(self):
        bad = dict(self.game.options, detective_tickets={'taxi': -1, 'bus': 8, 'underground': 4})
        self.assertFalse(self.game.set_options(bad)[0])
        bad = dict(self.game.options, mrx_tickets={'taxi': 'lots', 'bus': 25, 'underground': 25, 'incognito': 2})
        self.assertFalse(self.game.set_options(bad)[0])

    def test_reveal_moves_are_sorted_and_deduplicated(self):
        ok, _ = self.game.set_options(dict(self.game.options, reveal_moves=[8, 3, 3]))
        self.assertTrue(ok)
        self.assertEqual(self.game.options['reveal_moves'], [3, 8])

    def test_players_start_with_the_option_tickets(self):
        self.game.set_options(dict(self.game.options,
                                   detective_tickets={'taxi': 5, 'bus': 4, 'underground': 3},
                                   mrx_tickets={'taxi': 9, 'bus': 9, 'underground': 9, 'incognito': 4}))
        self.game.add_to_lobby('Craig', 's1', '#111111')
        self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.set_mrx('s1')
        mrx, det = self.game.create_players_from_lobby()
        self.assertEqual((mrx.tickets['taxi'], mrx.tickets['incognito']), (9, 4))
        self.assertEqual((det.tickets['taxi'], det.tickets['bus'], det.tickets['underground']), (5, 4, 3))

    def test_reveal_rounds_are_zero_based_moves(self):
        self.game.set_options(dict(self.game.options, reveal_moves=[1, 5]))
        self.assertEqual(self.game.reveal_rounds(), {0, 4})

    def test_mrx_visibility_follows_the_reveal_rounds(self):
        from player import MrX
        x = MrX('X', 1, 's1')
        x.update_visibility(round=4, turn_index=0, reveal_rounds={0, 4})
        self.assertTrue(x.visible_location)
        x.update_visibility(round=2, turn_index=0, reveal_rounds={0, 4})
        self.assertFalse(x.visible_location)
        x.update_visibility(round=4, turn_index=1, reveal_rounds={0, 4})
        self.assertFalse(x.visible_location)

    def test_rematch_keeps_the_options(self):
        self.game.set_options(dict(self.game.options, rounds=12, reveal_moves=[3, 8]))
        fresh = self.game.fresh_for_rematch()
        self.assertEqual(fresh.options['rounds'], 12)
        self.assertEqual(fresh.options['reveal_moves'], [3, 8])


class ReadyTest(unittest.TestCase):
    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111')
        self.game.add_to_lobby('Dana', 's2', '#2244cc')

    def test_new_entries_are_not_ready(self):
        self.assertFalse(self.game.lobby[0]['ready'])

    def test_set_ready_flags_only_that_seat(self):
        self.game.set_ready('s2', True)
        self.assertEqual([e['ready'] for e in self.game.lobby], [False, True])
        self.assertEqual(self.game.ready_summary(), (1, 2))

    def test_rematch_clears_ready(self):
        self.game.set_ready('s1', True)
        fresh = self.game.fresh_for_rematch()
        self.assertEqual([e['ready'] for e in fresh.lobby], [False, False])


class ChatTest(unittest.TestCase):
    """Detectives talk among themselves; Mr X hears only what they choose to share."""

    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111')
        self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.add_to_lobby('Sam', 's3', '#22aa33')
        self.game.set_mrx('s1')
        self.mrx, self.dana, self.sam = self.game.create_players_from_lobby()

    def test_messages_are_numbered_and_carry_the_sender(self):
        msg = self.game.add_chat(self.dana, 'Cover 89?', to_mrx=False)
        self.assertEqual(msg, {'n': 1, 'from': 'Dana', 'player_index': 1, 'color': '#2244cc',
                               'text': 'Cover 89?', 'to_mrx': False, 'from_mrx': False})
        self.assertEqual(self.game.add_chat(self.sam, 'On it', to_mrx=True)['n'], 2)

    def test_detectives_see_everything_mrx_only_what_was_shared(self):
        self.game.add_chat(self.dana, 'secret', to_mrx=False)
        self.game.add_chat(self.sam, 'taunt', to_mrx=True)
        self.assertEqual([m['text'] for m in self.game.chat_for(self.dana)], ['secret', 'taunt'])
        self.assertEqual([m['text'] for m in self.game.chat_for(self.mrx)], ['taunt'])

    def test_rematch_clears_the_chat(self):
        self.game.add_chat(self.dana, 'secret', to_mrx=False)
        self.assertEqual(self.game.fresh_for_rematch().chat, [])


class LobbyChatTest(unittest.TestCase):
    """Everyone in the lobby talks in one open channel."""

    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111')

    def test_messages_carry_the_sender_and_a_number(self):
        msg = self.game.add_lobby_chat('s1', 'Who wants to be Mr X?')
        self.assertEqual(msg, {'n': 1, 'from': 'Craig', 'color': '#111111', 'text': 'Who wants to be Mr X?'})
        self.assertEqual(self.game.lobby_chat, [msg])

    def test_only_the_last_hundred_are_kept(self):
        for i in range(120):
            self.game.add_lobby_chat('s1', f'm{i}')
        self.assertEqual(len(self.game.lobby_chat), 100)
        self.assertEqual(self.game.lobby_chat[0]['text'], 'm20')

    def test_rematch_keeps_the_lobby_chat(self):
        self.game.add_lobby_chat('s1', 'again?')
        self.assertEqual([m['text'] for m in self.game.fresh_for_rematch().lobby_chat], ['again?'])


class UnlimitedOptionTest(unittest.TestCase):
    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111')
        self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.set_mrx('s1')

    def test_default_is_limited(self):
        self.assertFalse(self.game.options['unlimited_detective_tickets'])
        mrx, det = self.game.create_players_from_lobby()
        self.assertFalse(det.unlimited)

    def test_option_makes_detectives_unlimited_but_not_mrx(self):
        ok, reason = self.game.set_options(dict(self.game.options, unlimited_detective_tickets=True))
        self.assertTrue(ok, reason)
        mrx, det = self.game.create_players_from_lobby()
        self.assertTrue(det.unlimited)
        self.assertFalse(mrx.unlimited)

    def test_option_must_be_a_boolean(self):
        ok, _ = self.game.set_options(dict(self.game.options, unlimited_detective_tickets='yes'))
        self.assertFalse(ok)


class ColorNudgeTest(unittest.TestCase):
    def test_distance_matches_the_page(self):
        self.assertAlmostEqual(color_distance('#000000', '#ffffff'), 100.0, places=0)
        self.assertEqual(color_distance('#e3b23c', '#e3b23c'), 0.0)

    def test_distinct_colour_is_left_alone(self):
        self.assertEqual(distinct_color('#e3b23c', ['#1144cc']), '#e3b23c')

    def test_identical_colour_is_moved_far_enough(self):
        got = distinct_color('#e3b23c', ['#e3b23c'])
        self.assertNotEqual(got, '#e3b23c')
        self.assertGreaterEqual(color_distance(got, '#e3b23c'), TOO_CLOSE)

    def test_result_clears_every_taken_colour(self):
        taken = ['#e3b23c', '#ff0000', '#00aa00', '#0000ff', '#ff00ff']
        got = distinct_color('#ff2200', taken)
        for t in taken:
            self.assertGreaterEqual(color_distance(got, t), TOO_CLOSE)

    def test_grey_pick_becomes_a_colour(self):
        got = distinct_color('#808080', ['#808080'])
        self.assertGreaterEqual(color_distance(got, '#808080'), TOO_CLOSE)

    def test_empty_taken_list(self):
        self.assertEqual(distinct_color('#ABCDEF', []), '#abcdef')

    def test_join_with_a_taken_colour_is_nudged(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#e3b23c')
        e = g.add_to_lobby('Dana', 's2', '#e3b23c')
        self.assertGreaterEqual(color_distance(e['color'], '#e3b23c'), TOO_CLOSE)

    def test_set_color_returns_the_stored_colour(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#e3b23c')
        g.add_to_lobby('Dana', 's2', '#1144cc')
        got = g.set_color('s2', '#e3b23c')
        self.assertEqual(got, g._lobby_entry('s2')['color'])
        self.assertGreaterEqual(color_distance(got, '#e3b23c'), TOO_CLOSE)

    def test_own_colour_does_not_count_as_taken(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#e3b23c')
        self.assertEqual(g.set_color('s1', '#e3b23c'), '#e3b23c')

    def test_offline_seats_still_count(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#e3b23c')
        g.set_online('s1', False)
        e = g.add_to_lobby('Dana', 's2', '#e3b23c')
        self.assertNotEqual(e['color'], '#e3b23c')


class SystemChatTest(unittest.TestCase):
    def test_entry_shape(self):
        g = Game('scotland_yard')
        msg = g.add_system_chat('Craig', '#111111', 'joined the lobby')
        self.assertEqual(msg, {'n': 1, 'system': True, 'name': 'Craig', 'color': '#111111', 'text': 'joined the lobby'})
        self.assertEqual(g.lobby_chat, [msg])

    def test_system_lines_share_the_cap_and_rematch(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#111111')
        g.add_system_chat('Craig', '#111111', 'joined the lobby')
        g.add_lobby_chat('s1', 'hi')
        self.assertEqual(len(g.fresh_for_rematch().lobby_chat), 2)

    def test_set_mrx_reports_whether_anything_changed(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#111111')
        self.assertTrue(g.set_mrx('s1')[0])
        self.assertFalse(g.set_mrx('s1')[0])


class GameSystemLineTest(unittest.TestCase):
    """Mid-game, the room's narration goes to everyone, Mr X included."""
    def setUp(self):
        self.game = Game('scotland_yard')
        self.game.add_to_lobby('Craig', 's1', '#111111'); self.game.add_to_lobby('Dana', 's2', '#2244cc')
        self.game.set_mrx('s1'); self.game.create_players_from_lobby()
        self.mrx, self.det = self.game.players
        self.game.add_chat(self.det, 'hello', to_mrx=False)

    def test_line_shape_and_numbering(self):
        line = self.game.add_game_system_line('Dana', '#2244cc', 'went offline')
        self.assertEqual(line, {'n': 2, 'system': True, 'name': 'Dana', 'color': '#2244cc',
                                'text': 'went offline', 'to_mrx': True})

    def test_mrx_sees_it_and_everyone_receives_it(self):
        line = self.game.add_game_system_line('Dana', '#2244cc', 'went offline')
        self.assertIn(line, self.game.chat_for(self.mrx))
        self.assertNotIn(self.game.chat[0], self.game.chat_for(self.mrx))   # the ordinary message stays private
        self.assertEqual(self.game.chat_recipients(line), self.game.players)


class ReclaimTest(unittest.TestCase):
    """A seat whose phone is dark can be taken over from a new device."""
    def setUp(self):
        self.g = Game('scotland_yard')
        self.g.add_to_lobby('Craig', 's1', '#111111'); self.g.add_to_lobby('Dana', 's2', '#2244cc')
        self.old_token = self.g._lobby_entry('s2')['token']
        self.g.set_online('s2', False)

    def test_reclaim_moves_seat_and_rotates_token(self):
        entry, old = self.g.reclaim('Dana', 's9', ip='10.0.0.9')
        self.assertEqual((entry['sid'], entry['online'], entry['ip'], old), ('s9', True, '10.0.0.9', 's2'))
        self.assertNotEqual(entry['token'], self.old_token)
        self.assertIsNone(self.g.entry_for_token(self.old_token))
        self.assertIsNone(self.g.rebind(self.old_token, 'sX'))
        self.assertEqual(len(self.g.lobby), 2)

    def test_reclaim_refused_while_online(self):
        self.assertEqual(self.g.reclaim('Craig', 's9'), (None, 'seat_taken'))

    def test_reclaim_unknown_name(self):
        self.assertEqual(self.g.reclaim('Nobody', 's9'), (None, 'unknown'))

    def test_reclaim_clears_the_offline_age(self):
        import time
        self.g._lobby_entry('s2')['offline_since'] = time.time() - 3600
        entry, _ = self.g.reclaim('Dana', 's9')
        self.assertNotIn('offline_since', entry)
        self.g.set_online('s9', False)
        self.assertLess(time.time() - entry['offline_since'], 5)

    def test_reclaim_remembers_why_the_old_token_is_gone(self):
        self.g.reclaim('Dana', 's9')
        self.assertEqual(self.g.retired_reason(self.old_token), 'seat_moved')
        self.assertIsNone(self.g.retired_reason('never-issued'))

    def test_reclaim_mid_game_follows_the_player(self):
        self.g.set_mrx('s1'); self.g.create_players_from_lobby()
        entry, old = self.g.reclaim('Dana', 's9')
        p = self.g.player_for_sid('s9')
        self.assertEqual((p.name, p.token), ('Dana', entry['token']))
        self.assertIs(self.g.player_for_token(entry['token']), p)
        self.assertIsNone(self.g.player_for_sid('s2'))


class StickyHostTest(unittest.TestCase):
    """The host is a person, not whoever happens to be online."""
    def setUp(self):
        self.g = Game('scotland_yard')
        self.g.add_to_lobby('Craig', 's1', '#111111'); self.g.add_to_lobby('Dana', 's2', '#2244cc')
        self.g.add_to_lobby('Dee', 's3', '#22aa33')

    def test_host_is_the_first_seat_and_stays_while_offline(self):
        self.assertEqual(self.g.host_sid, 's1')
        self.g.set_online('s1', False)
        self.assertIsNone(self.g.host_sid)            # nobody holds the controls for now
        self.g.set_online('s1', True)
        self.assertEqual(self.g.host_sid, 's1')

    def test_offline_since_is_stamped_and_cleared(self):
        self.assertIsNone(self.g.host_offline_since(now=100.0))
        self.g.set_online('s1', False)
        self.g._lobby_entry('s1')['offline_since'] = 100.0
        self.assertEqual(self.g.host_offline_since(now=130.0), 30.0)
        self.g.set_online('s1', True)
        self.assertIsNone(self.g.host_offline_since(now=131.0))
        self.assertNotIn('offline_since', self.g._lobby_entry('s1'))

    def test_take_host_needs_the_grace(self):
        self.assertEqual(self.g.take_host('s2', grace=60, now=100.0), (False, 'host_still_here'))
        self.g.set_online('s1', False); self.g._lobby_entry('s1')['offline_since'] = 100.0
        self.assertEqual(self.g.take_host('s2', grace=60, now=130.0), (False, 'host_still_here'))
        self.assertEqual(self.g.take_host('s2', grace=60, now=161.0), (True, ''))
        self.assertEqual(self.g.host_sid, 's2')
        self.g.set_online('s1', True)
        self.assertEqual(self.g.host_sid, 's2')      # it does not snap back
        self.assertEqual(self.g.take_host('s9', grace=0, now=0), (False, 'not_seated'))

    def test_hand_host(self):
        self.assertEqual(self.g.hand_host('s1', 's2'), (True, ''))
        self.assertEqual(self.g.host_sid, 's2')
        self.assertEqual(self.g.hand_host('s1', 's3'), (False, 'only_host'))
        self.g.set_online('s3', False)
        self.assertEqual(self.g.hand_host('s2', 's3'), (False, 'target_offline'))
        self.assertEqual(self.g.hand_host('s2', 's9'), (False, 'not_seated'))

    def test_rematch_keeps_host(self):
        self.g.hand_host('s1', 's2')
        self.assertEqual(self.g.fresh_for_rematch().host_sid, 's2')

    def test_reclaim_carries_host(self):
        self.g.set_online('s1', False)
        self.g.reclaim('Craig', 's7')
        self.assertEqual(self.g.host_sid, 's7')

    def test_removing_the_host_seat_passes_to_the_first_remaining(self):
        self.g.remove_from_lobby('s1')
        self.assertEqual(self.g.host_sid, 's2')


class HostSkipTest(unittest.TestCase):
    def test_skip_current_records_and_advances(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#111111'); g.add_to_lobby('Dana', 's2', '#2244cc')
        g.set_mrx('s1'); g.create_players_from_lobby()
        skipped = g.skip_current()
        self.assertIs(skipped, g.players[0])
        self.assertEqual(g.history[-1]['mode'], 'skip')
        self.assertEqual(g.history[-1]['player_index'], 0)
        self.assertEqual(g.current_turn_index, 1)
        self.assertTrue(g.players[1].my_turn)


class KickTest(unittest.TestCase):
    """The host removes a player. A detective's piece stays where it stood."""
    def setUp(self):
        self.g = Game('scotland_yard')
        self.g.add_to_lobby('Craig', 's1', '#111111'); self.g.add_to_lobby('Dana', 's2', '#2244cc')
        self.g.add_to_lobby('Dee', 's3', '#22aa33')
        self.g.set_mrx('s2'); self.g.create_players_from_lobby()      # Dana 0, Craig 1, Dee 2
        self.dee_token = self.g.players[2].token

    def test_kick_freezes_the_piece(self):
        where = self.g.players[2].position
        self.assertEqual(self.g.kick(2), '')
        p = self.g.players[2]
        self.assertFalse(p.active)
        self.assertEqual(p.position, where)
        self.assertIsNone(self.g._lobby_entry('s3'))
        self.assertIsNone(self.g.rebind(self.dee_token, 'x'))
        self.assertEqual(len(self.g.players), 3)                       # indexes do not shift

    def test_kick_detaches_the_device(self):
        self.g.kick(2)
        self.assertIsNone(self.g.players[2].sid)
        self.assertIsNone(self.g.player_for_sid('s3'))
        self.assertEqual(self.g.retired_reason(self.dee_token), 'removed_notice')

    def test_kick_lobby_remembers_why(self):
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#111111'); g.add_to_lobby('Dee', 's3', '#22aa33')
        tok = g._lobby_entry('s3')['token']
        g.kick_lobby('s3')
        self.assertEqual(g.retired_reason(tok), 'removed_notice')

    def test_increment_skips_inactive(self):
        self.g.kick(2)
        self.g.current_turn_index = 1; self.g.players[1].my_turn = True
        self.g.increment_turn()
        self.assertEqual(self.g.current_turn_index, 0)

    def test_kick_current_advances_now(self):
        self.g.increment_turn()                                        # Craig (1) to move
        self.assertEqual(self.g.kick(1), '')
        self.assertEqual(self.g.current_turn_index, 2)
        self.assertTrue(self.g.players[2].my_turn)

    def test_kick_mrx_returns_mrx(self):
        self.assertEqual(self.g.kick(0), 'mrx')

    def test_kick_last_detective_returns_no_detectives(self):
        self.assertEqual(self.g.kick(1), '')
        self.assertEqual(self.g.kick(2), 'no_detectives')

    def test_increment_with_nobody_active_does_nothing(self):
        self.g.kick(1); self.g.kick(2); self.g.players[0].active = False
        idx = self.g.current_turn_index
        self.g.increment_turn()
        self.assertEqual(self.g.current_turn_index, idx)

    def test_kicked_stop_still_blocks(self):
        from app import blocked_for
        import app as appmod
        appmod.game = self.g
        self.g.kick(2)
        self.assertIn(self.g.players[2].position, blocked_for(self.g.players[0]))

    def test_kick_lobby_removes_seat(self):
        g = Game('psych'); g.add_to_lobby('Shawn', 's1', '#111111'); g.add_to_lobby('Gus', 's2', '#2244cc')
        self.assertEqual(g.kick_lobby('s2')['name'], 'Gus')
        self.assertEqual([e['name'] for e in g.lobby], ['Shawn'])
        self.assertIn('Gus', g.free_names('detective'))
        self.assertIsNone(g.kick_lobby('nope'))

    def test_kick_lobby_only_mrx_leaves_can_start_false(self):
        g = Game('scotland_yard'); g.add_to_lobby('Craig', 's1', '#111111'); g.add_to_lobby('Dana', 's2', '#2244cc')
        g.set_mrx('s2'); g.kick_lobby('s2')
        self.assertFalse(g.can_start()[0])


class ReadySummaryTest(unittest.TestCase):
    def test_offline_seats_still_count(self):
        # nobody is dropped at the start any more, so every seat is a seat
        g = Game('scotland_yard')
        g.add_to_lobby('Craig', 's1', '#111111'); g.add_to_lobby('Dana', 's2', '#2244cc'); g.add_to_lobby('Dee', 's3', '#22aa33')
        g.set_ready('s1', True); g.set_ready('s2', True); g.set_online('s3', False)
        self.assertEqual(g.ready_summary(), (2, 3))


class ThemedStringsTest(unittest.TestCase):
    def test_can_start_reason_uses_theme_words(self):
        g = Game(); g.set_theme('psych')
        g.add_to_lobby('Shawn', 's1', '#111111')
        self.assertEqual(g.can_start()[1], 'Nobody has claimed the suspect yet')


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
        g = Game('scotland_yard')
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
        g = Game('scotland_yard'); g.add_to_lobby('Craig', 's1', '#111111')
        self.assertEqual(g.set_mrx('s1'), (True, []))

    def test_rename_rules(self):
        self.g.add_to_lobby('Gus', 's1', '#111111'); self.g.add_to_lobby('Jules', 's2', '#2244cc')
        self.assertEqual(self.g.rename('s1', 'Shawn'), (True, ''))
        self.assertFalse(self.g.rename('s2', 'Shawn')[0])      # taken
        self.assertFalse(self.g.rename('s2', 'Yang')[0])       # wrong role list
        self.assertFalse(Game('scotland_yard').rename('s1', 'Bob')[0])        # free-entry theme: no rename


class PublicMoveLogTest(unittest.TestCase):
    """The move log everyone receives keeps a destination only where the travel log shows it."""
    def setUp(self):
        self.g = Game('scotland_yard')
        self.g.add_to_lobby('Craig', 's1', '#111111'); self.g.add_to_lobby('Dana', 's2', '#2244cc')
        self.g.set_mrx('s2'); self.g.create_players_from_lobby()
        self.g.options['reveal_moves'] = [3, 8]
        for i, (dest, mode) in enumerate([(10, 'taxi'), (20, 'bus'), (30, 'taxi'), (40, 'underground'), (50, 'taxi')]):
            self.g.players[0].update_move_log(dest, mode)

    def test_only_the_shown_stops_keep_a_destination(self):
        log = self.g.public_move_log()
        self.assertEqual([e['destination'] for e in log], [None, 20, None, None, None])
        self.assertEqual([e['mode'] for e in log], ['taxi', 'bus', 'taxi', 'underground', 'taxi'])

    def test_a_stop_is_public_only_once_the_reveal_move_is_made(self):
        self.g.options['reveal_moves'] = [3]
        self.g.players[0].move_log = self.g.players[0].move_log[:2]       # moves 1 and 2 made, move 3 pending
        self.assertEqual([e['destination'] for e in self.g.public_move_log()], [None, None])
        self.g.players[0].update_move_log(30, 'taxi')                       # move 3 made: slot 3 shows move 2's stop
        self.assertEqual([e['destination'] for e in self.g.public_move_log()], [None, 20, None])

    def test_original_log_is_untouched(self):
        self.g.public_move_log()
        self.assertEqual(self.g.players[0].move_log[0]['destination'], 10)
