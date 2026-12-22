"""Board analysis helpers for Scotland Yard.

Pure functions over the networkx MultiGraph built by Game.create_city_graph.
Nothing here knows about Flask, sockets or Player objects, so it can be used
by AI players, by the UI, or in tests.

Edge attribute convention: every edge carries ``mode`` (taxi, bus,
underground, incognito). Incognito edges exist alongside every real edge,
so an incognito move can traverse any connection.
"""

from collections import deque


def neighbours(G, stop, modes=None):
    """Stops reachable from ``stop`` in one move.

    ``modes`` restricts to edges whose mode is in that set; None allows all.
    """
    out = set()
    for _, v, data in G.edges(stop, data=True):
        if modes is None or data['mode'] in modes:
            out.add(v)
    return out


def distances_from(G, source, modes=None):
    """Breadth-first hop counts from ``source`` to every reachable stop.

    Returns ``{stop: hops}``. Unreachable stops are absent. ``modes``
    restricts which edges may be used (e.g. the modes a player holds
    tickets for).
    """
    dist = {source: 0}
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in neighbours(G, u, modes):
            if v not in dist:
                dist[v] = dist[u] + 1
                queue.append(v)

    return dist


def nearest_distance(G, source, targets, modes=None):
    """Hops from ``source`` to the closest of ``targets``, or None if none is reachable."""
    dist = distances_from(G, source, modes)
    reachable = [dist[t] for t in targets if t in dist]
    return min(reachable) if reachable else None


def mrx_candidates(G, move_log, reveal_rounds, start_candidates=None, detective_positions=()):
    """Stops Mr X could occupy, given what the detectives can see.

    ``move_log`` is Mr X's list of ``{'destination', 'mode'}`` entries, oldest
    first. ``reveal_rounds`` holds the 1-based move numbers at which his
    location is shown; on those moves the candidate set collapses to the
    true destination. ``start_candidates`` is where he might have started
    (defaults to every stop). Stops occupied by detectives are removed,
    since Mr X cannot share a stop with one.
    """
    reveal_rounds = set(reveal_rounds)
    candidates = set(start_candidates) if start_candidates is not None else set(G.nodes)

    for move_number, move in enumerate(move_log, start=1):
        if move_number in reveal_rounds:
            candidates = {move['destination']}
            continue

        modes = None if move['mode'] == 'incognito' else {move['mode']}
        expanded = set()
        for stop in candidates:
            expanded |= neighbours(G, stop, modes)
        candidates = expanded

    return candidates - set(detective_positions)
