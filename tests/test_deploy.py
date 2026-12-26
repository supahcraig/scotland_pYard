import os
import shutil
import subprocess
import unittest
from pathlib import Path

import app as appmod

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = ROOT / 'deploy'


class DebugSwitchTest(unittest.TestCase):
    """Debug (reloader + remote debugger) is opt-in. With it off the
    Werkzeug server is allowed to run without a terminal, as under systemd."""

    def test_debug_off_by_default_allows_the_dev_server(self):
        self.assertEqual(appmod.server_options({}), {'debug': False, 'allow_unsafe_werkzeug': True})

    def test_game_debug_turns_it_on(self):
        self.assertEqual(appmod.server_options({'GAME_DEBUG': '1'}), {'debug': True, 'allow_unsafe_werkzeug': False})
        self.assertEqual(appmod.server_options({'GAME_DEBUG': '0'})['debug'], False)
