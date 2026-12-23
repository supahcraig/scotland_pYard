# Replay trails that follow the drawn transit lines

**Date:** 2026-12-23. **Branch:** `ui-redesign`. **Builds on:** `2026-12-22-replay-design.md`.

## Intent
The end-of-game replay currently joins consecutive stops with straight lines. The map draws
many edges with bends (the long diagonals, the L-shaped underground runs, the river crossings),
so a straight trail cuts across the board and does not read as "the route they took". Trails
and the moving markers should follow the lines as drawn on the map image.

## Goals / non-goals
- Goal: every replay move follows the drawn line for the ticket that was played.
- Goal: the server and the page need no image libraries; geometry is data checked into the repo.
- Non-goal: changing the board data model, move validation, or the live (in-game) markers.
- Anti-goal: a replay path that visibly runs through a station the move did not stop at.

## Approaches considered
1. **Hand-draw every edge's waypoints.** Exact, but 461 edges by hand; rejected as too slow.
2. **Trace the lines off the map image once, check the result in, hand-fix the stragglers.**
   Spiked on 2026-12-23: colour mask per mode, A* along line pixels, Ramer–Douglas–Peucker
   simplification. 455 of 461 edge+mode pairs trace correctly; 4 need overrides. **Chosen.**
3. **Trace at page-load in the browser.** No checked-in data, but every client pays the cost
   and the result can differ by browser. Rejected.

## Decisions
- `tools/trace_edges.py` (run by hand, dev-only dependencies Pillow and numpy listed in
  `requirements-dev.txt`) reads `grid_locations.csv`, `stop_defs.csv`, the map PNG and
  `edge_overrides.json`, and writes `static/edge_paths.json`. The server never imports it.
- `static/edge_paths.json`: `{"u-v-mode": [[x, y], ...]}` with `u < v`, grid coordinates in the
  same bottom-left-origin units as `grid_locations.csv`, first point exactly at `u`, last at `v`.
  Modes: `taxi`, `bus`, `underground`, and `ferry` (traced along the river). Points rounded to
  3 decimals. Keys sorted so the file diffs cleanly.
- `edge_overrides.json` (repo root, beside the CSVs): same shape, hand-written. An override
  replaces the traced path for its key. Shipped with the four edges the spike got wrong:
  13–89 underground, 140–159 underground, 129–143 taxi, 187–199 bus.
- The tool prints a report: edges traced, edges with bends, overrides applied, and any edge
  it flags (path/straight ratio > 1.6, > 3 pixels off the line, or > 9 points) so a human
  can look at them. Flags do not fail the run.
- `Game.edge_paths()` loads the JSON; `app.py` passes it to the template as `EDGES`.
- Page: `edgePath(from, to, mode)` returns the point list in SVG coordinates (`[x, 17 - y]`),
  reversed when `from` is the key's `v`. `incognito` tries `taxi`, `bus`, `underground`,
  `ferry` in that order. If no path exists, it falls back to the straight line, so a missing
  key never breaks a replay.
- Replay: the trail polyline grows by the whole path each round; the marker is animated along
  the path by arc length with `requestAnimationFrame` over most of the round, instead of the
  CSS left/top transition.
- Tests: tool helpers (simplification, override merge, key format) in `tests/test_trace_edges.py`,
  skipped when Pillow/numpy are absent; `tests/test_board.py` checks that every non-incognito
  edge in `stop_defs.csv` has a path in `static/edge_paths.json` whose ends are its stops and
  that each override appears verbatim; `tests/test_board.py` checks the page embeds `EDGES`.

## Left to the builder
Exact A* costs and mask tolerances (take the spike's values), marker animation easing, and the
report's wording.
