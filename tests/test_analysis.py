import unittest

import networkx as nx

from analysis import distances_from, mrx_candidates, nearest_distance
from game import Game


def tiny_board():
    """A 6-stop board small enough to reason about by hand.

        1 --taxi-- 2 --taxi-- 3 --taxi-- 4
        1 ---------bus-------- 3
        4 --underground-- 5          6 is isolated
    Every pair also gets an incognito edge, as the real board does.
    """
    G = nx.MultiGraph()
    G.add_nodes_from(range(1, 7))
    for u, v, mode in [(1, 2, 'taxi'), (2, 3, 'taxi'), (3, 4, 'taxi'),
                       (1, 3, 'bus'), (4, 5, 'underground')]:
        G.add_edge(u, v, mode=mode)
        G.add_edge(u, v, mode='incognito')
    return G


class DistancesFromTest(unittest.TestCase):
    def setUp(self):
        self.G = tiny_board()

    def test_source_is_distance_zero(self):
        self.assertEqual(distances_from(self.G, 1)[1], 0)

    def test_counts_hops_along_shortest_route(self):
        d = distances_from(self.G, 1)
        self.assertEqual(d[3], 1)   # bus is a one-hop shortcut
        self.assertEqual(d[4], 2)
        self.assertEqual(d[5], 3)

    def test_unreachable_stops_are_absent(self):
        self.assertNotIn(6, distances_from(self.G, 1))

    def test_can_restrict_to_allowed_modes(self):
        d = distances_from(self.G, 1, modes={'taxi'})
        self.assertEqual(d[3], 2)        # no bus shortcut
        self.assertNotIn(5, d)           # underground not allowed


class NearestDistanceTest(unittest.TestCase):
    def test_returns_hops_to_closest_of_several(self):
        G = tiny_board()
        self.assertEqual(nearest_distance(G, 1, [4, 3]), 1)

    def test_none_when_nobody_reachable(self):
        G = tiny_board()
        self.assertIsNone(nearest_distance(G, 1, [6]))


class MrxCandidatesTest(unittest.TestCase):
    def setUp(self):
        self.G = tiny_board()

    def test_before_any_move_candidates_are_the_start_set(self):
        self.assertEqual(mrx_candidates(self.G, [], reveal_rounds=[3], start_candidates=[1, 4]), {1, 4})

    def test_one_taxi_move_from_known_start(self):
        c = mrx_candidates(self.G, [{'destination': 2, 'mode': 'taxi'}], reveal_rounds=[3], start_candidates=[1])
        self.assertEqual(c, {2})

    def test_candidates_expand_by_mode(self):
        # from {1, 4}, a bus move can only reach 3 (from 1)
        c = mrx_candidates(self.G, [{'destination': 3, 'mode': 'bus'}], reveal_rounds=[3], start_candidates=[1, 4])
        self.assertEqual(c, {3})

    def test_incognito_move_uses_any_edge(self):
        c = mrx_candidates(self.G, [{'destination': 5, 'mode': 'incognito'}], reveal_rounds=[3], start_candidates=[4])
        self.assertEqual(c, {3, 5})

    def test_reveal_round_collapses_to_true_location(self):
        log = [{'destination': 2, 'mode': 'taxi'},
               {'destination': 3, 'mode': 'taxi'}]
        c = mrx_candidates(self.G, log, reveal_rounds=[2], start_candidates=list(range(1, 7)))
        self.assertEqual(c, {3})

    def test_after_reveal_candidates_grow_again_from_the_reveal(self):
        log = [{'destination': 3, 'mode': 'taxi'},   # revealed at 3
               {'destination': 2, 'mode': 'taxi'}]   # hidden: 2 or 4
        c = mrx_candidates(self.G, log, reveal_rounds=[1], start_candidates=list(range(1, 7)))
        self.assertEqual(c, {2, 4})

    def test_detective_positions_are_excluded(self):
        log = [{'destination': 3, 'mode': 'taxi'},
               {'destination': 2, 'mode': 'taxi'}]
        c = mrx_candidates(self.G, log, reveal_rounds=[1], start_candidates=list(range(1, 7)),
                           detective_positions=[4])
        self.assertEqual(c, {2})

    def test_default_start_is_every_stop(self):
        c = mrx_candidates(self.G, [{'destination': 5, 'mode': 'underground'}], reveal_rounds=[])
        self.assertEqual(c, {4, 5})


class RealBoardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.G = Game().G

    def test_every_stop_is_reachable_from_stop_1(self):
        self.assertEqual(len(distances_from(self.G, 1)), self.G.number_of_nodes())

    def test_stop_46_is_one_hop_from_1(self):
        self.assertEqual(distances_from(self.G, 1)[46], 1)


if __name__ == '__main__':
    unittest.main()
