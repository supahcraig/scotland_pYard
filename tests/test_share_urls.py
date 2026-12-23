import unittest

import app as appmod
from app import app, socketio, share_urls
from game import Game


class ShareUrlTests(unittest.TestCase):
    def test_urls_use_lan_ip_and_mdns_name_with_port(self):
        urls = share_urls(port=5000, ip='192.168.1.20', hostname='gamebox')
        self.assertEqual(urls, ['http://192.168.1.20:5000', 'http://gamebox.local:5000'])

    def test_hostname_is_shortened_to_first_label(self):
        urls = share_urls(port=8080, ip='10.0.0.5', hostname='gamebox.lan.home')
        self.assertEqual(urls[1], 'http://gamebox.local:8080')

    def test_defaults_detect_something_usable(self):
        urls = share_urls()
        self.assertEqual(len(urls), 2)
        self.assertTrue(all(u.startswith('http://') for u in urls))
        self.assertTrue(urls[1].endswith(f'.local:{appmod.PORT}'))


class LobbyPayloadShareUrlTests(unittest.TestCase):
    def test_lobby_payload_includes_share_urls(self):
        appmod.game = Game()
        c = socketio.test_client(app)
        try:
            payload = [e for e in c.get_received() if e['name'] == 'lobby_updated'][0]['args'][0]
            self.assertIn('share_urls', payload)
            self.assertEqual(payload['share_urls'], share_urls())
        finally:
            c.disconnect()


class GameHostOverrideTests(unittest.TestCase):
    def test_game_host_replaces_detected_addresses(self):
        urls = share_urls(port=5000, ip='192.168.1.20', hostname='gamebox', game_host='scotlandyard')
        self.assertEqual(urls, ['http://scotlandyard:5000'])

    def test_game_host_may_carry_its_own_port(self):
        urls = share_urls(port=5000, ip='192.168.1.20', hostname='gamebox', game_host='scotlandyard:8080')
        self.assertEqual(urls, ['http://scotlandyard:8080'])

    def test_blank_game_host_is_ignored(self):
        urls = share_urls(port=5000, ip='192.168.1.20', hostname='gamebox', game_host='  ')
        self.assertEqual(urls, ['http://192.168.1.20:5000', 'http://gamebox.local:5000'])


class QrCodeTest(unittest.TestCase):
    """The host's share panel shows a QR code per address so phones can
    join without typing."""

    def test_page_loads_the_qr_library(self):
        body = app.test_client().get('/').get_data(as_text=True)
        self.assertIn('js/qrcode.min.js', body)
        self.assertIn('id="shareUrls"', body)

    def test_qr_library_is_served_locally(self):
        self.assertEqual(app.test_client().get('/static/js/qrcode.min.js').status_code, 200)
