# scotland_pYard
A web-based multi-player implemenation of the classic board game Scotland Yard, using Python, Flask, and SocketIO


## NOTES

Yes, the UI is hideous.   A lot of that is to help visualize the grid within the page.   A lot of it is also that I don't really know css, or UI/UX in general.  The focus was function over form.

## Basic Instructions To Play

### "Install"
clone the repo, install the requirements

#### Optional: Docker

Build the image:  `docker build --tag scotland-pyard .`

Run the container:  ` docker run -d -p 5000:5000 scotland-pyard`

### Run the app
`python app.py`

This will create a server on your machine.   Navigate to `localhost:5000/game` to bring up the UI.

You can multiplayer on a single machine, but it will break the spirit of the game.   Other clients can run on other machines, navigate to your server IP instead of localhost.

The host's lobby panel shows the addresses other players can use: the machine's LAN IP and its
multicast-DNS name (`<hostname>.local`), which phones, Macs, Windows 10+ and most Linux boxes
resolve with no DNS server.

Two optional environment variables:

- `PORT` changes the port the server listens on (default `5000`).
- `GAME_HOST` replaces the detected addresses with one of your own, such as a vanity name from your
  home router's DNS table.  Give it a bare name to use the server's port, or `name:port` to override
  that too.  Useful inside Docker, where the detected IP is the container's rather than the host's:
  `docker run -d -p 5000:5000 -e GAME_HOST=scotlandyard scotland-pyard`

### Players join the game

Each player enters a name, picks a colour, and presses `Join`.  Everyone lands in the lobby as a detective.
The first person to join is the **host**.

### Choose Mr. X

Any player can press `Play Mr X` on their own row to take the role; the host can also press `Make Mr X` on anyone's row.
Claiming the role takes it from whoever had it, so there is only ever one Mr. X.

### Start the game

Only the host sees the `Start game` button.  It stays disabled until there is exactly one Mr. X and at least one detective.
Joining is closed once the game has started.

### Refreshing the page

Your seat survives a browser refresh, a laptop going to sleep, or a dropped wifi connection.
The page remembers who you are and reclaims your seat when it reconnects, in the lobby or
mid-game, and gets the current board, tickets and move options back.  While you are away the
roster shows you as **offline** and the game waits for you.  In the lobby, anyone still offline
when the host starts is left out, and the game cannot start while Mr X is offline.

### Reset

Only the host sees `Reset game`, and the page asks for confirmation before sending it.  Everyone returns to a fresh lobby.


## Objective

Detectives attempt to track down Mr. X by moving around the map via various forms of transportation.  The goal is for a detective to land land on the same spot to capture him.  Detectives should play as a team.  

Mr. X is also moving around the map, but he is not visible on the map except during selected turns.  The transportation modes he uses are logged in the move log, so you can start to form educated guesses on his possible locations.


## Game Play

Mr. X always goes first in a round.   He will pick a destination & transport mode and click on the button to make that move.   Detectives will move one by one through the end of the round.  Movement requires a ticket for that transportation mode, so once all your Taxi tickets are used up, you can no longer use taxis to move around.

At various points during the game, Mr. X will reveal his location on the map, which will allow you to zero in on his location.


### End Game
If a detective moves to the same spot as Mr. X, the detectives win and the game is over.

If Mr. X gets through 24 rounds without being caught, Mr. X wins and the game is over.

---

## How it's built


### The Application

It's primarily a flask & flask-socketio app, with the web side functioning as a SPA.  


### The map

The map image is borrowed from Wikipedia, as are the ticket token images used.   The original game board is an quasi-isometric view of the streets of London.  Our map is a fully grid-oriented/orthogonal model of that board, which obviously is much easier to deal with.

The python module netowrkx is used to implement the map as bi-directional multi-edge graph.   The stops are nodes, and are read in from a file I had to key in myself.  The edges are also read in from a file, again keyed in manually.

For each to/from location pair, we programmatically inject an "incognito" edge to allow for the incognito move functionality.

The player's markers are overlaid on the map using python's svgwrite module, with the app refreshing the image after each turn.  A possible enhancement would be to do this more directly in the DOM using `<svg>` tags.

## Known Issues

* Round numbering is zero-based internally but one-based in the rules.  `Game.increment_turn` sets `round_number = turn_number // len(players)`, which starts at 0, while the constructor initialises it to 1.  Consequences:
  * the first round is displayed for two full cycles of play
  * the 24-round win check in `app.py` fires one round late
  * `MrX.update_visibility` has to use the zero-based reveal list `[2, 7, 12, 17, 23]` instead of the one-based `[3, 8, 13, 18, 24]` sitting unused in the `Game` constructor
  * `analysis.mrx_candidates` numbers Mr X's moves from 1, so callers should pass the one-based list `[3, 8, 13, 18, 24]`

  Smallest fix: initialise `round_number` to 0 and add 1 wherever it is displayed or compared against the rules, then switch `update_visibility` to the one-based list.

## TODO log

* need to disable the color picker on game start (actually maybe not, you can change your color on the fly, currently)
* remove potential move list when it's not your turn
* Mr. X's double move is not implemented
* Make the end game more dramatic
* Need to improve the end game execution
* some socket events should probably just be REST calls (i.e. player joins lobby)
 
### Game Play mods
* Add a way to enable "bobby mode" which gives detectives unlimited tickets
* allow for custom ticket inventories per player
* "beginner mode"
  * mr x starts on 82
  * detectives on [41, 46, 124, 142] (not randomized)
  * only 13 rounds
  * 1 incognito, 1 2x move
* Introduce construction/roadblocks (see wiki re: NY Chase)
* https://boardgamegeek.com/filepage/26406/variantspdf


### Bigger changes
* if you refresh your browser or navigate away accidentally, you lose the game state
* the turn logic is accidentally recursive, but could probably be done in a for loop
* socket events are sometimes nested, need to unravel that
* Replace svgwrite with <svg> tags in html/javasciprt
  * this could allow for cool things such as:
    * animation of the movement
    * keeping a path of Mr X to be revealed at the end of the game
* Possibly use something like vue.js to make the UI layer more modern & easier to support
* Use the _actual_ gameboard (gameboard.png)
  * this will require the svg update due to the image size


# See Also

https://github.com/emil64/Scotland-Yard
https://github.com/emil64/Scotland-Yard-AI

