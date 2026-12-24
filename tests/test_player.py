import unittest

from game import Game
from player import Detective, MrX


class PotentialDestinationsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.G = Game().G

    def _destinations(self, moves):
        return {m['destination'] for m in moves}

    def test_detective_sees_all_neighbours_when_nothing_blocked(self):
        d = Detective(name='d', position=1, sid='s')
        neighbours = {v for _, v in self.G.edges(1)}
        self.assertEqual(self._destinations(d.potential_destinations(self.G)), neighbours)

    def test_detective_cannot_move_onto_blocked_stop(self):
        d = Detective(name='d', position=1, sid='s')
        neighbours = sorted({v for _, v in self.G.edges(1)})
        blocked = neighbours[0]
        moves = d.potential_destinations(self.G, blocked=[blocked])
        self.assertNotIn(blocked, self._destinations(moves))
        self.assertEqual(self._destinations(moves), set(neighbours) - {blocked})

    def test_mrx_cannot_move_onto_detective(self):
        x = MrX(name='x', position=1, sid='s')
        neighbours = sorted({v for _, v in self.G.edges(1)})
        blocked = neighbours[0]
        moves = x.potential_destinations(self.G, blocked=[blocked])
        self.assertNotIn(blocked, self._destinations(moves))
        self.assertTrue(moves)  # still has somewhere to go

    def test_no_moves_offered_without_tickets(self):
        d = Detective(name='d', position=1, sid='s')
        d.tickets = {k: 0 for k in d.tickets}
        self.assertEqual(d.potential_destinations(self.G), [])


class MoveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.G = Game().G

    def test_valid_move_returns_true_and_spends_ticket(self):
        d = Detective(name='d', position=1, sid='s')
        dest, mode = d.potential_destinations(self.G)[0].values()
        before = d.tickets[mode]
        self.assertTrue(d.move(dest, mode, self.G))
        self.assertEqual(d.position, dest)
        self.assertEqual(d.tickets[mode], before - 1)

    def test_unreachable_move_returns_false_and_does_nothing(self):
        d = Detective(name='d', position=1, sid='s')
        self.assertFalse(d.move(199, 'taxi', self.G))
        self.assertEqual(d.position, 1)
        self.assertEqual(d.tickets['taxi'], 10)


if __name__ == '__main__':
    unittest.main()


class UnlimitedTicketsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.G = Game().G

    def test_unlimited_detective_never_spends_a_ticket(self):
        d = Detective(name='d', position=1, sid='s')
        d.unlimited = True
        dest, mode = d.potential_destinations(self.G)[0].values()
        before = d.tickets[mode]
        self.assertTrue(d.move(dest, mode, self.G))
        self.assertEqual(d.tickets[mode], before)

    def test_unlimited_detective_can_still_move_with_zero_tickets(self):
        d = Detective(name='d', position=1, sid='s')
        d.unlimited = True
        d.tickets = {k: 0 for k in d.tickets}
        modes = {m['mode'] for m in d.potential_destinations(self.G)}
        self.assertTrue(modes)
        self.assertTrue(modes <= {'taxi', 'bus', 'underground'})   # never incognito or ferry
        dest, mode = d.potential_destinations(self.G)[0].values()
        self.assertTrue(d.move(dest, mode, self.G))

    def test_limited_detective_with_zero_tickets_has_no_moves(self):
        d = Detective(name='d', position=1, sid='s')
        d.tickets = {k: 0 for k in d.tickets}
        self.assertEqual(d.potential_destinations(self.G), [])
