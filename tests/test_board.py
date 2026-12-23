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


class StopCoordsTests(unittest.TestCase):
    """The page draws markers itself, so it needs every stop's grid position."""

    def setUp(self):
        self.game = Game()

    def test_stop_coords_cover_every_stop(self):
        coords = self.game.stop_coords()
        self.assertEqual(len(coords), 199)
        self.assertNotIn(108, coords)
        self.assertEqual(coords[1], [3.0, 16.0])

    def test_stop_83_sits_on_its_drawn_circle(self):
        # The map image draws 83 directly between 101 (13,9) and 102 (15,9).
        self.assertEqual(self.game.stop_coords()[83], [14.0, 10.0])

    def test_constructing_a_game_writes_no_map_files(self):
        import os
        before = sorted(os.listdir('static/images'))
        Game()
        self.assertEqual(sorted(os.listdir('static/images')), before)
        self.assertNotIn('public_map.svg', before)
        self.assertNotIn('mrx_map.svg', before)


class StopsOnPageTests(unittest.TestCase):
    def test_index_embeds_stop_coordinates(self):
        from app import app
        body = app.test_client().get('/').get_data(as_text=True)
        self.assertIn('const STOPS =', body)
        self.assertIn('"199": [19.0, 1.0]', body)

    def test_index_embeds_edge_paths(self):
        from app import app
        body = app.test_client().get('/').get_data(as_text=True)
        self.assertIn('const EDGES =', body)
        self.assertIn('"1-8-taxi": [[3.0, 16.0], [2.0, 15.0]]', body)


class EdgePathTests(unittest.TestCase):
    """static/edge_paths.json holds the drawn route of every edge, for the replay."""

    @classmethod
    def setUpClass(cls):
        import json
        with open('static/edge_paths.json') as f:
            cls.paths = json.load(f)
        with open('edge_overrides.json') as f:
            cls.overrides = json.load(f)
        cls.coords = Game().stop_coords()

    def test_every_board_edge_has_a_path_ending_on_its_stops(self):
        import csv
        with open('stop_defs.csv') as f:
            rows = [(int(r[0]), int(r[1]), r[2].strip()) for r in list(csv.reader(f))[1:]]
        missing = []
        for u, v, mode in rows:
            if mode == 'incognito':
                continue
            key = f'{min(u, v)}-{max(u, v)}-{mode}'
            pts = self.paths.get(key)
            if not pts or pts[0] != self.coords[min(u, v)] or pts[-1] != self.coords[max(u, v)]:
                missing.append(key)
        self.assertEqual(missing, [])

    def test_overrides_are_used_verbatim(self):
        for key, pts in self.overrides.items():
            self.assertEqual(self.paths[key], [[float(x), float(y)] for x, y in pts], key)

    def test_game_serves_the_paths(self):
        self.assertEqual(Game().edge_paths(), self.paths)

    def test_paths_have_at_least_two_points(self):
        self.assertTrue(all(len(p) >= 2 for p in self.paths.values()))
        self.assertGreater(len(self.paths), 400)
