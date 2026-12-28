"""The pre-game options block: one ticket table (a mode per row, SBPD and
suspect columns with the boxes aligned), then the game options listed
below. Every script hook (ids and data-opt attributes) survives."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class OptionsLayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (ROOT / 'templates' / 'index.html').read_text()
        start = html.index('id="optionsBlock"'); end = html.index('<div id="startRow"')
        cls.block = html[start:end]
        cls.css = (ROOT / 'static' / 'css' / 'playerLobby.css').read_text()

    def test_tickets_are_one_table_with_two_value_columns(self):
        grid = re.search(r'<div class="ticket-grid">(.*?)</div>\s*<div class="opt-list">', self.block, re.S)
        self.assertIsNotNone(grid, 'a ticket-grid followed by the opt-list')
        g = grid.group(1)
        self.assertIn('id="optTitleDet"', g); self.assertIn('id="optTitleMrx"', g)
        for mode in ('taxi', 'bus', 'underground'):
            # each mode row: label, SBPD box, suspect box, in that order
            self.assertIsNotNone(re.search(rf'data-mode="{mode}".*?data-opt="detective_tickets\.{mode}".*?data-opt="mrx_tickets\.{mode}"', g, re.S), mode)
        self.assertIsNotNone(re.search(r'data-mode="incognito".*?class="tg-none".*?data-opt="mrx_tickets\.incognito"', g, re.S))
        self.assertIn('data-opt="unlimited_detective_tickets"', g)

    def test_unlimited_is_a_left_aligned_full_width_row(self):
        row = re.search(r'<label class="tg-check">(.*?)</label>', self.block, re.S)
        self.assertIsNotNone(row)
        self.assertIn('id="unlimitedFor"', row.group(1), 'the label names what is unlimited')
        css = re.search(r'\.tg-check \{([^}]*)\}', self.css).group(1)
        self.assertIn('grid-column: 1 / -1', css)
        self.assertIn('justify-content: flex-start', css)
        js = (ROOT / 'templates' / 'index.html').read_text()
        self.assertIn("getElementById('unlimitedFor').textContent = S.detective_tickets", js)

    def test_game_options_sit_below_the_tickets(self):
        lst = re.search(r'<div class="opt-list">(.*?)</div>\s*</div>\s*$', self.block.strip(), re.S)
        self.assertIsNotNone(lst, 'an opt-list closing the block')
        self.assertIn('data-opt="rounds"', lst.group(1))
        self.assertIn('id="revealedOnLabel"', lst.group(1))
        self.assertIn('data-opt="reveal_moves"', lst.group(1))
        self.assertNotIn('opt-group', self.block)
        self.assertNotIn('options-grid', self.block)

    def test_every_option_input_is_still_present_once(self):
        opts = re.findall(r'data-opt="([^"]+)"', self.block)
        self.assertEqual(sorted(opts), sorted([
            'detective_tickets.taxi', 'detective_tickets.bus', 'detective_tickets.underground',
            'mrx_tickets.taxi', 'mrx_tickets.bus', 'mrx_tickets.underground', 'mrx_tickets.incognito',
            'unlimited_detective_tickets', 'rounds', 'reveal_moves']))

    def test_ticket_grid_css_aligns_three_columns(self):
        m = re.search(r'\.ticket-grid \{([^}]*)\}', self.css)
        self.assertIsNotNone(m)
        self.assertIn('display: grid', m.group(1))
        self.assertRegex(m.group(1), r'grid-template-columns: [^;]*(1fr|auto)[^;]*(\d+px|auto)[^;]*(\d+px|auto)')
        self.assertIn('.ticket-grid input', self.css)
        self.assertIn('.opt-list', self.css)


if __name__ == '__main__':
    unittest.main()
