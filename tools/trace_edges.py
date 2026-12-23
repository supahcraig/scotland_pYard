"""Trace every transit edge off the map image and write static/edge_paths.json.

Run by hand whenever the map image, grid_locations.csv, stop_defs.csv or
edge_overrides.json changes:

    ./venv/bin/python -m tools.trace_edges

Needs Pillow and numpy (requirements-dev.txt). The server never imports this;
it only reads the JSON this writes.

How it works: for each mode a colour mask picks the line pixels out of the
image (dilated so dashed underground lines read as continuous), an A* search
walks from stop to stop preferring those pixels, and the pixel path is
simplified to a few grid-coordinate waypoints. A line never passes through a
third station of its own mode without stopping, so other stations' discs are
impassable. Edges the tracer still gets wrong are listed by hand in
edge_overrides.json, which wins over the traced result.
"""
import csv
import heapq
import json
import math
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGE = os.path.join(ROOT, 'static', 'images', 'SY_base_map.svg.png')
STOPS_CSV = os.path.join(ROOT, 'grid_locations.csv')
EDGES_CSV = os.path.join(ROOT, 'stop_defs.csv')
OVERRIDES = os.path.join(ROOT, 'edge_overrides.json')
OUTPUT = os.path.join(ROOT, 'static', 'edge_paths.json')

SCALE = 2            # trace at half resolution
CELL = 106.67        # one grid unit, in full-resolution pixels
STOP_R = 46          # stop circle radius, full-resolution pixels
OFF_LINE = 400.0     # cost of a pixel that is not on the line
BLOCKED = 1e6        # cost of a pixel under another station of the same mode
SIMPLIFY_EPS = 6.0   # half-resolution pixels

COLOURS = {                       # every colour that counts as "on the line"
    'taxi': [(255, 255, 0)],
    'bus': [(0, 136, 0)],
    'underground': [(221, 0, 0)],
    'ferry': [(0, 136, 255), (29, 47, 63)],   # the river and the dashes drawn on it
}
DILATION = {'taxi': 2, 'bus': 2, 'underground': 7, 'ferry': 7}   # dashed lines need bridging


# ----------------------------------------------------------------- pure helpers
def edge_key(u, v, mode):
    """The JSON key for an edge: smaller stop first."""
    return f'{min(u, v)}-{max(u, v)}-{mode}'


def simplify(points, eps):
    """Ramer-Douglas-Peucker: drop points within eps of the line between their neighbours."""
    if len(points) < 3:
        return list(points)
    (x0, y0), (x1, y1) = points[0], points[-1]
    dmax, idx = 0.0, 0
    for i in range(1, len(points) - 1):
        x, y = points[i]
        if (x0, y0) == (x1, y1):
            d = math.hypot(x - x0, y - y0)
        else:
            d = abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / math.hypot(x1 - x0, y1 - y0)
        if d > dmax:
            dmax, idx = d, i
    if dmax > eps:
        return simplify(points[:idx + 1], eps)[:-1] + simplify(points[idx:], eps)
    return [points[0], points[-1]]


def merge_overrides(paths, overrides, coords):
    """Traced paths with each override swapped in. An override must start and
    end on its own two stops, or the mistake would be silently drawn."""
    merged = dict(paths)
    for key, pts in overrides.items():
        u, v, _ = key.split('-')
        want = [list(map(float, coords[int(u)])), list(map(float, coords[int(v)]))]
        got = [list(map(float, pts[0])), list(map(float, pts[-1]))]
        if got != want:
            raise ValueError(f'override {key} runs {got[0]} -> {got[1]}, stops are at {want[0]} -> {want[1]}')
        merged[key] = [[float(x), float(y)] for x, y in pts]
    return merged


# ------------------------------------------------------------------ board data
def load_coords():
    with open(STOPS_CSV) as f:
        return {int(r[0]): (float(r[1]), float(r[2])) for r in list(csv.reader(f))[1:]}


def load_edges():
    """Unique (u, v, mode) with u < v, incognito rows left out."""
    with open(EDGES_CSV) as f:
        rows = [(int(r[0]), int(r[1]), r[2].strip()) for r in list(csv.reader(f))[1:]]
    seen = set()
    for u, v, mode in rows:
        if mode == 'incognito':
            continue
        key = (min(u, v), max(u, v), mode)
        if key not in seen:
            seen.add(key)
    return sorted(seen)


def load_overrides():
    if not os.path.exists(OVERRIDES):
        return {}
    with open(OVERRIDES) as f:
        return json.load(f)


# -------------------------------------------------------------------- tracing
class Tracer:
    def __init__(self, coords, edges):
        self.coords = coords
        im = np.array(Image.open(IMAGE).convert('RGB')).astype(np.int16)
        self.H, self.W = im.shape[0] // SCALE, im.shape[1] // SCALE
        self.masks = {m: self._dilate(self._shrink(self._colour_mask(im, c)), DILATION[m])
                      for m, c in COLOURS.items()}
        yy, xx = np.mgrid[0:self.H, 0:self.W]
        self.discs = {}
        self.any_disc = np.zeros((self.H, self.W), bool)
        for s in coords:
            cx, cy = self.full_px(s)
            d = (xx * SCALE - cx) ** 2 + (yy * SCALE - cy) ** 2 <= (STOP_R + 4) ** 2
            self.discs[s] = d
            self.any_disc |= d
        self.stations = {m: set() for m in COLOURS}
        for u, v, m in edges:
            self.stations[m].update((u, v))

    def full_px(self, stop):
        x, y = self.coords[stop]
        return (x * CELL, (17 - y) * CELL)

    def half_px(self, stop):
        return tuple(int(round(c / SCALE)) for c in self.full_px(stop))

    @staticmethod
    def _colour_mask(im, colours, tol=60):
        mask = np.zeros(im.shape[:2], bool)
        for colour in colours:
            mask |= np.abs(im - np.array(colour, dtype=np.int16)).sum(axis=2) < tol
        return mask

    @staticmethod
    def _shrink(mask):
        h, w = mask.shape[0] // SCALE, mask.shape[1] // SCALE
        return mask[:h * SCALE, :w * SCALE].reshape(h, SCALE, w, SCALE).any(axis=(1, 3))

    @staticmethod
    def _dilate(mask, r):
        out = mask.copy()
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx or dy:
                    out |= np.roll(np.roll(mask, dy, 0), dx, 1)
        return out

    def cost_grid(self, mode, u, v):
        cost = np.where(self.masks[mode] | self.any_disc, 1.0, OFF_LINE)
        served = set(self.coords) if mode == 'taxi' else self.stations[mode]
        for s in served:
            if s not in (u, v):
                cost[self.discs[s]] = BLOCKED
        return cost

    @staticmethod
    def astar(cost, start, goal):
        h, w = cost.shape
        gx, gy = goal
        best = {start: 0.0}
        prev = {}
        pq = [(math.hypot(start[0] - gx, start[1] - gy), 0.0, start)]
        while pq:
            _, g, (x, y) = heapq.heappop(pq)
            if (x, y) == goal:
                break
            if g > best.get((x, y), math.inf):
                continue
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if not (0 <= nx < w and 0 <= ny < h):
                        continue
                    ng = g + math.hypot(dx, dy) * cost[ny, nx]
                    if ng < best.get((nx, ny), math.inf):
                        best[(nx, ny)] = ng
                        prev[(nx, ny)] = (x, y)
                        heapq.heappush(pq, (ng + math.hypot(nx - gx, ny - gy), ng, (nx, ny)))
        if goal not in prev and goal != start:
            return None, None
        path = [goal]
        while path[-1] != start:
            path.append(prev[path[-1]])
        return path[::-1], best[goal]

    def trace(self, u, v, mode):
        """Grid-coordinate waypoints from u to v, ends snapped onto the stops,
        plus the flags a human should look at."""
        start, goal = self.half_px(u), self.half_px(v)
        cost = self.cost_grid(mode, u, v)
        path, total = self.astar(cost, start, goal)
        if path is None:
            return None, 'no path'
        mask = self.masks[mode]
        off = sum(1 for x, y in path if not (mask[y, x] or self.any_disc[y, x]))
        length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))
        ratio = length / max(math.hypot(goal[0] - start[0], goal[1] - start[1]), 1)
        pts = simplify(path, SIMPLIFY_EPS)
        grid = [[round(x * SCALE / CELL, 3), round(17 - y * SCALE / CELL, 3)] for x, y in pts]
        grid[0] = list(self.coords[u])
        grid[-1] = list(self.coords[v])
        flag = None
        if ratio > 1.6 or off > 3 or len(grid) > 9:
            flag = f'ratio {ratio:.2f}, {off} px off the line, {len(grid)} points'
        return grid, flag


def main(argv=None):
    coords = load_coords()
    edges = load_edges()
    overrides = load_overrides()
    tracer = Tracer(coords, edges)
    paths, flagged = {}, []
    for u, v, mode in edges:
        key = edge_key(u, v, mode)
        pts, flag = tracer.trace(u, v, mode)
        if pts is None:
            flagged.append((key, flag))
            continue
        paths[key] = pts
        if flag:
            flagged.append((key, flag))
    merged = merge_overrides(paths, overrides, coords)
    with open(OUTPUT, 'w') as f:
        json.dump(dict(sorted(merged.items())), f, separators=(',', ':'))
        f.write('\n')
    bends = sum(1 for p in merged.values() if len(p) > 2)
    print(f'traced {len(paths)} edges ({bends} with bends), {len(overrides)} overrides applied')
    print(f'wrote {os.path.relpath(OUTPUT, ROOT)}')
    for key, flag in flagged:
        note = ' (override applied)' if key in overrides else ''
        print(f'  check {key}: {flag}{note}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
