import unittest

from game import Game


class BoardDataTests(unittest.TestCase):
    def setUp(self):
        self.G = Game().G

    def test_stop_108_is_not_on_the_board(self):
        # This edition of the map has no stop 108.
        self.assertNotIn(108, self.G)

    def test_109_has_no_edge_to_108(self):
        self.assertNotIn(108, list(self.G.neighbors(109)))


if __name__ == '__main__':
    unittest.main()


class FerryTests(unittest.TestCase):
    """The Thames ferry is ridden on a black (incognito) ticket, so every
    ferry row in the data must become exactly one incognito edge."""

    def setUp(self):
        self.G = Game().G

    def modes(self, a, b):
        data = self.G.get_edge_data(a, b) or {}
        return sorted(d['mode'] for d in data.values())

    def test_each_ferry_leg_is_an_incognito_edge(self):
        for a, b in [(118, 115), (115, 157), (157, 194)]:
            with self.subTest(leg=(a, b)):
                self.assertEqual(self.modes(a, b), ['incognito'])

    def test_no_ferry_mode_survives_loading(self):
        self.assertEqual([m for _, _, m in self.G.edges(data='mode') if m == 'ferry'], [])

    def test_incognito_edges_are_not_duplicated(self):
        # one incognito edge per connected pair, e.g. 1-8 has taxi + incognito
        self.assertEqual(self.modes(1, 8).count('incognito'), 1)


class EdgeDataSymmetryTests(unittest.TestCase):
    """stop_defs.csv lists every link from both ends, so each row must have
    its reverse, and no row may appear twice."""

    def load_rows(self):
        import csv
        with open('stop_defs.csv') as f:
            reader = csv.reader(f)
            next(reader)
            return [(int(a), int(b), m.strip()) for a, b, m in reader]

    def test_every_row_has_its_mirror(self):
        rows = set(self.load_rows())
        unmirrored = sorted(r for r in rows if (r[1], r[0], r[2]) not in rows)
        self.assertEqual(unmirrored, [])

    def test_no_row_is_listed_twice(self):
        rows = self.load_rows()
        dupes = sorted({r for r in rows if rows.count(r) > 1})
        self.assertEqual(dupes, [])
