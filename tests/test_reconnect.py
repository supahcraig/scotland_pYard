import re
import unittest
from pathlib import Path

import app as appmod
from tests import test_app_lobby as base
from tests.test_template_js import inline_script, extract_function

ROOT = Path(__file__).resolve().parent.parent


class ReconnectServerTest(base.LobbySocketTest):
    """A dead phone is noticed in about ten seconds, and a woken one can
    ask the server whether its link is still good."""

    def test_ping_cycle_is_short(self):
        eio = appmod.socketio.server.eio
        self.assertEqual(eio.ping_interval, 5)
        self.assertEqual(eio.ping_timeout, 5)

    def test_link_check_is_acknowledged(self):
        c = self.connect()
        self.assertIs(c.emit('link_check', {}, callback=True), True)


class ReconnectClientTest(unittest.TestCase):
    def test_socket_io_is_served_locally(self):
        page = (ROOT / 'templates' / 'index.html').read_text()
        self.assertNotIn('cdn.socket.io', page)
        self.assertIn("url_for('static', filename='js/socket.io.min.js')", page)
        lib = (ROOT / 'static' / 'js' / 'socket.io.min.js').read_text()
        self.assertIn('4.8.1', lib[:600])

    def test_connection_options(self):
        src = inline_script()
        m = re.search(r"socket = io\((.*?)\);", src, re.S)
        self.assertIsNotNone(m, 'the page connects with io(url, options)')
        opts = m.group(1)
        # polling first, then the upgrade: a direct websocket connection makes
        # the dev server print a traceback on every disconnect (engineio's
        # threading driver skips start_response on that path)
        self.assertNotIn('transports', opts)
        self.assertIn('reconnectionDelay: 250', opts)
        self.assertIn('reconnectionDelayMax: 1000', opts)

    def test_waking_checks_the_link(self):
        src = inline_script()
        check = extract_function(src, 'checkLink')
        self.assertIn('socket.connected', check)
        self.assertIn('socket.connect()', check)
        self.assertIn("'link_check'", check)
        self.assertIn('1000', check)
        self.assertIn("document.addEventListener('visibilitychange'", src)
        self.assertIn("window.addEventListener('pageshow', checkLink)", src)
        self.assertIn("window.addEventListener('online', checkLink)", src)
