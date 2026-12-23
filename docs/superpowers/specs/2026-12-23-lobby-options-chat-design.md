# Lobby options, ready checks and a detectives-only chat

**Date:** 2026-12-23. **Branch:** `next-game` (from `ui-redesign`).

## Intent
Three things the user asked for during a live many-player game, wanted for the next one:
1. The host can set game options in the lobby, starting with the ticket balances.
2. Each player can tick "ready" so the host knows when to start.
3. Detectives get a chat Mr X cannot read, with a per-message opt-in to include him, and
   internal messages visibly shaded so detectives know what Mr X has and has not seen.

## Decisions
### Options (host sets, everyone sees, locked once the game starts)
`Game.options`, carried over by *New game*, reset by *Reset*:
- `detective_tickets`: taxi 10, bus 8, underground 4 (today's `Player` defaults).
- `mrx_tickets`: taxi 25, bus 25, underground 25, incognito 2 (today's `MrX` defaults).
- `reveal_moves`: `[3, 8, 13, 18, 24]`, the 1-based Mr X move numbers shown in the travel
  log tray. The server converts to its 0-based round index (`move - 1`) for `update_visibility`.
- `rounds`: 24. Used for the end-of-game check and for the tray's row count.
Validation: tickets 0–99, rounds 1–99, reveal moves distinct integers within 1..rounds.
`set_options` socket event, host only, whole dict each time; invalid → `action_rejected`.
Options ride in the lobby payload so every page shows them (editable for the host, read-only
for others) and the page uses them to build the tray and mark reveal slots.

### Ready
Lobby entry gets `ready: False`. `set_ready {ready}` sets your own flag. New game clears it.
Roster row shows a checkbox for yourself and a "Ready" badge for others. The host's lobby
message reads "2 of 4 ready" (plus the existing can-start reason). Not a gate: the host may
start regardless.

### Chat
`Game.chat`: list of `{n, from, color, text, to_mrx}`. `chat {text, to_mrx}` event: sender
must be a seated detective, game started, text 1–280 chars after stripping. Server appends,
then emits `chat` to every detective's sid, and to Mr X's sid only when `to_mrx`. On rejoin,
`chat_history` carries the messages that player is allowed to see.
Page: sidebar panel **Detectives** with the message list, a text box, a checkbox *Also tell
Mr X* (default off, cleared after each send) and Send. Messages without `to_mrx` get the
`internal` class (shaded background); messages sent to Mr X are plain and tagged "seen by
Mr X". Mr X's page shows a read-only panel **From the detectives** that appears only once he
has received something. The old server `message` rebroadcast goes away.

## Non-goals
Lobby chat, kicking, non-playing host, 2x-move tickets (not implemented in play).

## Approaches considered
- Options as URL/env settings on the server: rejected, the host needs to change them per game.
- A separate socket room for detectives: equivalent, but per-sid emits keep one code path
  with the per-message Mr X inclusion.
