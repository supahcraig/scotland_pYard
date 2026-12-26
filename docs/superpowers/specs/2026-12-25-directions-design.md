# Directions: pointing a detective at a stop

**Intent.** Detectives coordinate across the room by pointing: "Gus, go to 163." On a phone, saying it is awkward and the chat is slow. A detective who is not moving taps a stop, picks a detective, and an arrow with that detective's name appears over the stop on every detective's board.

**Decisions (the user's).** Only when it is not your turn. The popup is titled along the lines of "Direct a detective" and lists the players. The arrow points at the stop with the name inside. Any player can × it off their own map; it goes away on its own once the directed player moves; the director can cancel it, which removes it everywhere. The suspect is told nothing at all.

**Calls (mine, approved).** Detectives only: the suspect never sees directions or the popup, and the TV page never shows them. A line lands in the detectives' chat ("Shawn → Gus: stop 163") so the plan is on record and lights the phone badge; the suspect's chat filter never sees it. A new direction from the same director to the same detective replaces the earlier one. Several directors may point the same detective at once. You may direct yourself. Directions survive a refresh and clear on a new game. On the board the tag sits above the stop like the ticket picker, never hiding the number. Tapping finds the nearest stop within about half a grid cell; a tap on a ring, picker or tag is not a direction.

**Non-goals.** No acknowledgement by the directed player, no history of past directions, no directions before the game starts or after it ends.

**Server.** `Game.directions` (list of `{id, from, to, stop}` with player indexes), `add_direction(director, target_index, stop)` (validates, replaces), `cancel_direction(director, id)`, `drop_directions_for(player)` on a move, `add_detective_line(name, color, text)` (a system line Mr X never gets). Socket `direct {target_index, stop}` and `cancel_direction {id}`; `directions {list}` goes to every active detective after each change, on rejoin and on initial state.

**Client.** `#directions` layer in the map stage, `renderDirections()` honouring a local `hiddenDirections` set, `#directPopup` like the picker, `nearestStop(fx, fy)` pure. Phone tags and popup counter-scale with `--inv`. Theme strings: `direct_title`, `direction_line`, `direction_hide`, `direction_cancel`.
