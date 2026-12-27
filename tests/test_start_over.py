"""An unseated viewer can clear a finished game everyone has walked away
from, so the next night's players are not locked out of the lobby."""
import re
import unittest
from pathlib import Path

import app as appmod
from app import app, socketio
from game import Game, THEMES
from tests import test_app_lobby as base
from tests.test_app_lobby import events
from tests.test_template_js import inline_script, extract_function

ROOT = Path(__file__).resolve().parent.parent


class AbandonedGameTest(unittest.TestCase):
    def seat(self, g, name, online, since=None):
        e = {'name': name, 'sid': name, 'color': '#000', 'role': 'detective', 'token': name,
             'online': online, 'ip': None, 'ready': False}
        if since is not None:
            e['offline_since'] = since
        g.lobby.append(e)
        return e

    def test_all_offline_since_is_none_while_anyone_is_here(self):
        g = Game()
        self.seat(g, 'Craig', False, since=100.0)
        self.seat(g, 'Dana', True)
        self.assertIsNone(g.all_offline_since(now=500.0))

    def test_all_offline_since_counts_from_the_last_to_leave(self):
        g = Game()
        self.seat(g, 'Craig', False, since=100.0)
        self.seat(g, 'Dana', False, since=400.0)
        self.assertEqual(g.all_offline_since(now=500.0), 100.0)

    def test_empty_lobby_is_not_abandoned(self):
        g = Game()
        g.finished = True
        self.assertIsNone(g.all_offline_since(now=500.0))
        self.assertFalse(g.abandoned(60, now=500.0))

    def test_abandoned_needs_finished_and_everyone_gone_past_grace(self):
        g = Game()
        self.seat(g, 'Craig', False, since=100.0)
        self.seat(g, 'Dana', False, since=400.0)
        self.assertFalse(g.abandoned(60, now=500.0), 'still in play')
        g.finished = True
        self.assertFalse(g.abandoned(60, now=430.0), 'Dana left 30 s ago')
        self.assertTrue(g.abandoned(60, now=461.0))


class StartOverSocketTest(base.LobbySocketTest):
    def finished_and_deserted(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('claim_mrx', {})
        c1.get_received(); c2.get_received()
        c1.emit('start_game', {})
        c1.get_received(); c2.get_received()
        appmod.game.finish('done')
        c1.disconnect(); c2.disconnect()
        return appmod.game

    def arrive(self):
        """A fresh page, and the lobby snapshot the server sends it on connect."""
        c = socketio.test_client(app)
        self.clients.append(c)
        return c, events(c.get_received(), 'lobby_updated')[-1]

    def age_everyone(self, g, seconds):
        for e in g.lobby:
            e['offline_since'] -= seconds

    def test_lobby_payload_carries_all_offline_since(self):
        g = self.finished_and_deserted()
        viewer, lobby = self.arrive()
        self.assertIn('all_offline_since', lobby)
        self.assertGreaterEqual(lobby['all_offline_since'], 0)
        self.assertTrue(lobby['finished'])

    def test_start_over_is_refused_while_a_seat_is_fresh(self):
        self.finished_and_deserted()
        viewer = self.connect(); viewer.get_received()
        viewer.emit('start_over', {})
        rec = viewer.get_received()
        self.assertEqual(events(rec, 'action_rejected')[0]['reason'], 'Someone is still here')
        self.assertTrue(appmod.game.started)

    def test_start_over_is_refused_while_the_game_is_in_play(self):
        c1, c2 = self.connect(), self.connect()
        self.join(c1, 'Craig'); self.join(c2, 'Dana')
        c2.emit('claim_mrx', {}); c1.get_received(); c2.get_received()
        c1.emit('start_game', {}); c1.get_received(); c2.get_received()
        c1.disconnect(); c2.disconnect()
        self.age_everyone(appmod.game, 120)
        viewer = self.connect(); viewer.get_received()
        viewer.emit('start_over', {})
        rec = viewer.get_received()
        self.assertTrue(events(rec, 'action_rejected'))
        self.assertTrue(appmod.game.started)

    def test_start_over_opens_a_fresh_lobby_with_a_notice(self):
        g = self.finished_and_deserted()
        self.age_everyone(g, 120)
        viewer = self.connect(); viewer.get_received()
        viewer.emit('start_over', {})
        rec = viewer.get_received()
        self.assertTrue(events(rec, 'game_reset'))
        lobby = events(rec, 'lobby_updated')[-1]
        self.assertFalse(lobby['started'])
        self.assertEqual(lobby['lobby'], [])
        self.assertEqual(lobby['theme']['id'], g.theme_id)
        lines = [m for m in lobby['lobby_chat'] if m.get('system')]
        self.assertEqual([(m['name'], m['text']) for m in lines],
                         [('', g.theme['strings']['start_over_notice'])])
        self.assertFalse(appmod.game.started)

    def test_start_over_notice_survives_for_a_straggler(self):
        g = self.finished_and_deserted()
        self.age_everyone(g, 120)
        viewer = self.connect(); viewer.get_received()
        viewer.emit('start_over', {}); viewer.get_received()
        late, lobby = self.arrive()
        self.assertIn('cleared', lobby['lobby_chat'][-1]['text'])


class StartOverThemeTest(unittest.TestCase):
    def test_strings_in_both_themes(self):
        for tid in ('scotland_yard', 'psych'):
            for k in ('start_over', 'start_over_notice', 'start_over_refused'):
                self.assertIn(k, THEMES[tid]['strings'], f'{tid} {k}')
        self.assertEqual(THEMES['psych']['strings']['start_over_notice'],
                         'the last case was cleared and a new lobby opened')
        self.assertEqual(THEMES['scotland_yard']['strings']['start_over_notice'],
                         'The last game was cleared and a new lobby opened')


class StartOverClientTest(unittest.TestCase):
    def test_button_exists_and_emits_start_over(self):
        html = (ROOT / 'templates' / 'index.html').read_text()
        m = re.search(r'<button id="startOverBtn"[^>]*>', html)
        self.assertIsNotNone(m, 'a Start over button in the lobby')
        self.assertIn("socket.emit('start_over'", m.group(0))
        self.assertIn('display: none', m.group(0))

    def test_render_lobby_shows_it_only_to_an_unseated_viewer_of_a_deserted_finished_game(self):
        src = inline_script()
        fn = extract_function(src, 'renderLobby')
        m = re.search(r"startOverBtn'\)\.style\.display = \((.*?)\) \? '' : 'none'", fn)
        self.assertIsNotNone(m, 'renderLobby decides whether Start over shows')
        cond = m.group(1)
        for part in ('!TABLE', '!mySid', 'data.finished', 'everyoneGone'):
            self.assertIn(part, cond)
        self.assertIn('all_offline_since', fn)
        self.assertIn('HOST_GRACE_SECONDS', fn)


if __name__ == '__main__':
    unittest.main()
