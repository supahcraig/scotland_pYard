# UI redesign: browser-drawn map, ledger tickets, tray move log

**Date:** 2026-12-22. **Branch:** `ui-redesign` (built to be kept or thrown away).

## Intent

The page grew up as a troubleshooting surface and looks assembled rather than designed.
Make it look like a modern take on the board game: same navy / mustard / cream palette and
Oswald display face already in `theme.css`, but with the dead panels gone once play starts,
a ticket ledger that includes Mr X, a tighter travel-log, and a map whose markers are drawn
in the browser so the current player can blink and legal destinations can be clicked.

## Goals

- Once the game starts, hide the lobby, how-to-play and "You" panels.
- Turn banner: "Round N · <name> to move" or "Round N · Your turn", in the player's colour.
- Ticket ledger: players across (colour dot, name, "Mr X" tag), tickets down
  (Taxi, Bus, Tube, Incognito). Mr X's column shows dashes for taxi/bus/tube and his
  incognito count (starts at 2). Detectives show dashes for Incognito. Current player's
  column is tinted; counts at 1 or 0 turn red.
- Move log as a 3 × 8 "board tray": round number, coloured ticket tab, revealed stop on
  reveal rounds (framed in mustard), dashed outline on the next round.
- Map markers drawn in the browser over the static base PNG: solid circle in the player's
  colour with a white rim, the current player's circle blinks (hard on/off).
- Mr X's marker and his legal destinations exist only on his own page and show only while
  the mouse is over the map, as today. Detectives see his marker only on reveal turns.
- Click-to-move: on your turn each legal destination gets a dashed ring coloured by ticket
  type; click moves. If two ticket types reach the stop a small picker appears. The move
  buttons remain as a second route.
- Remove svgwrite map regeneration, `draw_map.py` and the two generated SVGs.

## Non-goals

- Mobile layout (tabled). Double move (never implemented). Fixing the reveal off-by-one.
  Changing any ticket rules.

## Approaches considered

A. Restyle only, keep server-drawn SVG map (blink via SVG animation, no click-to-move).
B. **Chosen.** Draw markers in the browser over a static map; server sends positions.
C. Inline the server SVG into the DOM and script against svgwrite output.

B was picked because every requested behaviour falls out of one change and it removes the
per-turn file regeneration and the guessable private map URL.

## Design

**Server → page**

- Template receives `stops`: `{stop_number: [x, y]}` from the graph (`Game.stop_coords()`).
  Pixel mapping, as a fraction of the image: `left = x / 24`, `top = (17 - y) / 18`
  (same mapping `draw_map` used on its 2400 × 1800 canvas).
- New event `positions` (broadcast at start, after every move and to a rejoining player):
  `{'players': [{'name','color','position','mrx','player_index'}], 'current': <player_index>,
  'round': <1-based round>}`. Mr X is included only when `visible_location` is true.
- `your_turn` / `waiting` payloads gain `round` (1-based) and `current` (player_index).
  Mr X learns his own position from the `position` field already in those events.
- `initialize_ticket_grid` now lists every player with a `mrx` flag; `update_tickets` now
  includes Mr X's tickets. Cells are keyed by `player_index`, not name.
- `update_map` keeps its name and `mrx_move_log` payload but no longer implies an image reload.
- `draw_map` import and calls removed from `game.py` and `app.py`; module and SVGs deleted.

**Page**

- `body.in-game` toggles lobby/how-to/you panels off and the game panels on.
- Layout C: banner across the top (moves buttons underneath it), map two thirds left,
  ledger then tray in the right third.
- `#mapStage` is `position: relative` around the base image; markers are absolutely
  positioned children at percentage offsets, so they track window resizes.
- `.marker.current` blinks; `.marker.mrx` and `.dest` on Mr X's page are shown only under
  `#mapStage:hover`.
- Clicking a `.dest` with one mode emits `player_move`; with several, opens `.picker`.

**Tests**: Python unit/socket tests for `stop_coords`, the `positions` payload (Mr X hidden
unless visible, current index and round present), ticket grid including Mr X, `round` on
turn events, and that no SVG is written. `node --check` on the inline script.
