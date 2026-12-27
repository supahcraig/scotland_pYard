"""The TV (/table) in-game layout: for now the ticket ledger is hidden and
the travel log has the side strip to itself, drawn at TV size."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TableLayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = (ROOT / 'static' / 'css' / 'table.css').read_text()

    def test_ledger_is_hidden_on_the_tv_in_game(self):
        self.assertRegex(self.css, r'body\.table\.in-game #ledgerPanel \{ display: none !important; \}')

    def test_travel_log_fills_the_side_strip(self):
        m = re.search(r'body\.table\.in-game #logPanel \{([^}]*)\}', self.css)
        self.assertIsNotNone(m, 'a TV rule for the travel log panel')
        self.assertIn('height: 100%', m.group(1))

    def test_travel_log_rows_are_tv_sized(self):
        m = re.search(r'body\.table\.in-game \.trow \{([^}]*)\}', self.css)
        self.assertIsNotNone(m, 'a TV rule for travel log rows')
        self.assertIn('min-height', m.group(1))
        self.assertRegex(self.css, r'body\.table\.in-game \.trow \.loc \{[^}]*font-size: 1\.[4-9]rem')


if __name__ == '__main__':
    unittest.main()
