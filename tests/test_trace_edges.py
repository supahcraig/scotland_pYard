import unittest

try:
    from tools import trace_edges as T
except ModuleNotFoundError as e:  # Pillow / numpy are dev-only extras
    if e.name not in ('PIL', 'numpy'):
        raise
    T = None


@unittest.skipUnless(T, 'tools.trace_edges needs Pillow and numpy (requirements-dev.txt)')
class EdgeKeyTests(unittest.TestCase):
    def test_key_puts_the_smaller_stop_first(self):
        self.assertEqual(T.edge_key(89, 13, 'underground'), '13-89-underground')
        self.assertEqual(T.edge_key(13, 89, 'underground'), '13-89-underground')


@unittest.skipUnless(T, 'tools.trace_edges needs Pillow and numpy (requirements-dev.txt)')
class SimplifyTests(unittest.TestCase):
    def test_collinear_points_collapse_to_the_ends(self):
        pts = [(0, 0), (1, 0.01), (2, 0), (3, -0.01), (4, 0)]
        self.assertEqual(T.simplify(pts, eps=0.1), [(0, 0), (4, 0)])

    def test_a_real_bend_survives(self):
        pts = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]
        self.assertEqual(T.simplify(pts, eps=0.1), [(0, 0), (2, 0), (2, 2)])


@unittest.skipUnless(T, 'tools.trace_edges needs Pillow and numpy (requirements-dev.txt)')
class MergeOverridesTests(unittest.TestCase):
    coords = {1: (3.0, 16.0), 46: (7.0, 12.0), 58: (6.0, 11.0)}

    def test_an_override_replaces_the_traced_path(self):
        traced = {'1-46-bus': [[3.0, 16.0], [5.0, 14.5], [7.0, 12.0]]}
        overrides = {'1-46-bus': [[3, 16], [7, 12]]}
        merged = T.merge_overrides(traced, overrides, self.coords)
        self.assertEqual(merged['1-46-bus'], [[3.0, 16.0], [7.0, 12.0]])

    def test_an_override_whose_ends_are_not_its_stops_is_refused(self):
        with self.assertRaises(ValueError):
            T.merge_overrides({}, {'1-46-bus': [[3, 16], [6, 11]]}, self.coords)

    def test_traced_paths_without_an_override_are_kept(self):
        traced = {'1-58-bus': [[3.0, 16.0], [6.0, 11.0]]}
        merged = T.merge_overrides(traced, {}, self.coords)
        self.assertEqual(merged, traced)
