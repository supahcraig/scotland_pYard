# Start over on an abandoned game

**Problem (2026-12-27):** a game was played and finished on phones; the next
day a person who never sat in it opens the page, sees the finished game's
lobby with every seat offline, and has no way to open a fresh lobby. "Take the
controls" needs a seat, and a started game takes no new seats. The only door
was to reclaim the old host's seat, which is labelled for phones that died.

**Decision (user: "ok lets implement that"):** an unseated viewer gets a
*Start over* button when the game is finished and **every seat has been
offline for the host grace (60 s)**. Pressing it resets to a fresh lobby (same
theme), exactly like the host's Reset. Gating on everyone being gone, not just
the host, means nobody is watching a replay when it fires. The host can still
reset at any time as before.

**Stragglers:** a phone that reopens later gets today's behaviour (token
cleared, page reloads into the new lobby) plus a system line in the new lobby
chat, "the last case was cleared and a new lobby opened", so the lost seat
does not look like a bug. The TV page reloads into its scan-in screen.

**Rejected:** game codes with several simultaneous games (one process could
do it with socket.io rooms, but the app is built round one global game; a
large refactor for a problem the house does not have, parked); gating on the
host alone (would clear a replay other people are still watching).

**Build:** `Game.all_offline_since()` and `Game.abandoned(grace)` in game.py;
`all_offline_since` in the lobby payload; `start_over` socket event; theme
strings `start_over`, `start_over_notice`, `start_over_refused` in both
themes; `#startOverBtn` beside the reclaim title, shown by `renderLobby` with
the same drift logic as Take the controls. Tests in `tests/test_start_over.py`.
