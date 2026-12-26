# Directions Implementation Plan

**Spec:** docs/superpowers/specs/2026-12-25-directions-design.md. Inline execution, TDD, one commit per task.

### Task 1: Game model
Test `tests/test_directions.py::DirectionModelTest`: add stores and numbers; replace per (from, to); cancel only by director; drop on the target's move; suspect may not direct or be directed; unknown stop refused; `add_detective_line` is `to_mrx: False`.

### Task 2: Socket events
`DirectionSocketTest` (on `LobbySocketTest`): `direct` reaches the other detective as `directions` plus a system chat line; Mr X and the TV get neither; `cancel_direction` by the director clears everywhere; by another is rejected; the target's move clears; rejoin resends; the suspect's `direct` is rejected.

### Task 3: Client
Node test for `nearestStop`; structural: layer, popup, handler, hidden set, strings in both themes (`tests/test_theme.py` list), CSS for `.direction` tag and `#directPopup` on desktop and phone (counter-scaled). README paragraph.

### Review Focus
1. A tap during your own turn never opens the popup (rings win).
2. Replay hides the tags.
3. New game clears them on every device.
