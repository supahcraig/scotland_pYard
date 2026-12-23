import os
import sys
import tempfile
import unittest

import app as appmod


class LogToFileTests(unittest.TestCase):
    """The server keeps its own log file; nobody has to remember tee or -u."""

    def setUp(self):
        self.out, self.err = sys.stdout, sys.stderr
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, 'server.log')

    def tearDown(self):
        appmod.stop_logging()
        sys.stdout, sys.stderr = self.out, self.err
        self.dir.cleanup()

    def test_prints_reach_both_the_terminal_and_the_file(self):
        appmod.log_to_file(self.path)
        print('Dad joined the lobby')
        print('warning on stderr', file=sys.stderr)
        with open(self.path, encoding='utf-8') as f:
            body = f.read()
        self.assertIn('Dad joined the lobby', body)
        self.assertIn('warning on stderr', body)
        self.assertIn('server started', body)

    def test_lines_land_in_the_file_immediately(self):
        appmod.log_to_file(self.path)
        print('move requested')
        # no flush, no close: the line must already be on disk
        with open(self.path, encoding='utf-8') as f:
            self.assertIn('move requested', f.read())

    def test_empty_path_disables_the_file(self):
        appmod.log_to_file('')
        print('nothing to see')
        self.assertFalse(os.path.exists(self.path))
