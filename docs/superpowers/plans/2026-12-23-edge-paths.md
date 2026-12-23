# Edge-following replay trails — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replay trails and markers follow the transit lines as drawn on the map image.

**Architecture:** A dev-only Python tool traces each edge off the PNG and writes a checked-in JSON of grid-coordinate polylines, with a hand-written override file for edges the tracer gets wrong. The server serves the JSON into the page; the replay draws and animates along those polylines, falling back to straight lines.

**Tech Stack:** Python 3.11, Pillow + numpy (dev only), Flask/Jinja, vanilla JS + SVG.

**Spec:** `docs/superpowers/specs/2026-12-23-edge-paths-design.md`

## Global Constraints
- Server and page import no image libraries; Pillow/numpy only in `requirements-dev.txt`.
- JSON keys `"u-v-mode"` with `u < v`; coordinates in `grid_locations.csv` units, 3 decimals.
- Replay must still work if a key is missing (straight-line fallback).

## Review Focus
- A move recorded with mode `incognito` between stops joined only by ferry → ferry path used.
- A move whose `from` is the key's larger stop → path reversed, not drawn backwards.
- A `skip` turn → no path lookup, marker stays.
- Edge in `stop_defs.csv` with no traced path → test fails loudly rather than page breaking.
- Override whose endpoints do not match its stops → tool refuses (ValueError).

---

### Task 1: Tracing tool
**Files:** Create `tools/__init__.py`, `tools/trace_edges.py`, `requirements-dev.txt`, `edge_overrides.json`; Test `tests/test_trace_edges.py`.
**Produces:** `simplify(points, eps) -> list`, `edge_key(u, v, mode) -> str`, `merge_overrides(paths, overrides, coords) -> dict` (raises `ValueError` if an override's ends are not its stops), `main(argv)` writing `static/edge_paths.json` and printing the report.
- [ ] Failing tests for `edge_key` ordering, `simplify` keeping ends and dropping collinear points, `merge_overrides` replacing a path and rejecting bad ends.
- [ ] Implement; port spike (masks, discs, station blocking, A*, RDP) into functions.
- [ ] Run tool; commit tool, dev requirements, overrides (four edges, points below).

Override points (grid units):
- `13-89-underground`: 13 (13,15) → 16 (19,15) → 29 (20,14) → 89 (20,10): `[[13,15],[19,15],[20,14],[20,10]]`
- `140-159-underground`: 140 (13,5) → 142 (17,5) → 159 (18,4): `[[13,5],[17,5],[18,4]]`
- `129-143-taxi`: straight `[[19,7],[19,5]]`
- `187-199-bus`: 187 (17,2) → 198 (16,1) → 199 (19,1): `[[17,2],[16,1],[19,1]]`

### Task 2: Checked-in geometry and board tests
**Files:** Create `static/edge_paths.json`; Modify `tests/test_board.py`.
- [ ] Failing test: every `(u,v,mode)` in `stop_defs.csv` other than `incognito` has a key; path ends equal `stop_coords()[u]`/`[v]`; each override is present verbatim.
- [ ] Generate the JSON with the tool; tests pass; commit.

### Task 3: Serve the paths
**Files:** Modify `game.py` (`edge_paths()`), `app.py`, `templates/index.html` (`const EDGES = {{ edges|tojson }}`); Test `tests/test_board.py`.
- [ ] Failing tests: `Game().edge_paths()` returns the JSON dict; `/` body contains `const EDGES =`.
- [ ] Implement; commit.

### Task 4: Replay follows the paths
**Files:** Modify `templates/index.html` (replay section), `static/css/map.css`.
- [ ] `edgePath(from, to, mode)` with reversal, incognito order, straight fallback.
- [ ] Trail polyline appends the full path; marker walks it with `requestAnimationFrame` over `ROUND_MS * 0.8`; drop the CSS transition on `.marker.replay`.
- [ ] `node --check` on the inline script; headless Chrome screenshot of a replay mid-round via the scratchpad harness; commit.

### Task 5: Docs
**Files:** Modify `README.md`.
- [ ] Replay section mentions line-following trails; dev section explains `requirements-dev.txt` and when to rerun `tools/trace_edges.py` (map image or CSV change); commit.
