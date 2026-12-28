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

The host's lobby panel shows the addresses other players can use, each with a QR code: the
machine's LAN IP and, when the machine actually answers for it, its multicast-DNS name
(`<hostname>.local`). Phones, Macs, Windows 10+ and most Linux boxes resolve `.local` names with
no DNS server, but some corporate-managed Macs never advertise theirs; the server checks once at
startup and leaves the name out if a lookup fails, so you are never handed a dead address.

The server also writes everything it prints, and Flask's request log, to `server.log` in the
project folder (appending, with a `=== server started` line per run), so a game can be looked at
afterwards without remembering to pipe the output anywhere.

Optional environment variables:

- `PORT` changes the port the server listens on (default `5000`).
- `GAME_LOG` changes where that log goes (default `server.log`); set it empty to write no file.
- `GAME_DEBUG=1` turns on Werkzeug's auto-reloader and debugger while you work on the code. Off by
  default: the reloader restarts the server, and so wipes a running game, whenever a `.py` file changes.
- `GAME_SOCKET_LOG=1` adds socket.io's own connection log (why each connection closed) when a phone
  keeps dropping.
- `GAME_HOST` replaces the detected addresses with one of your own, such as a vanity name from your
  home router's DNS table.  Give it a bare name to use the server's port, or `name:port` to override
  that too.  Useful inside Docker, where the detected IP is the container's rather than the host's:
  `docker run -d -p 5000:5000 -e GAME_HOST=scotlandyard scotland-pyard`

### Running it on AWS

For a game night away from the home network, `deploy/` holds Terraform that runs the game on one
small EC2 instance in `us-east-2` with a fixed public address. The box clones this public repository
itself on first boot, so no code or credentials leave your laptop; Terraform only builds the
infrastructure.

The box runs whatever `git_ref` (default `main`) holds on GitHub at the moment it boots, so push first.

```
aws sso login --profile sandbox      # or whatever your profile is called
cd deploy
cp terraform.tfvars.example terraform.tfvars   # set alert_email, and narrow allowed_cidrs if you like
AWS_PROFILE=sandbox terraform init
AWS_PROFILE=sandbox terraform apply
```

`apply` prints the `url`; the game is answering about two minutes after it finishes. Point a TV at
`<url>/table` and the phones at the QR code as usual. What you get, and why it is safe to leave open:

- A `t3.micro` by default (`instance_type`; `t3.nano` is enough too, the server idles at 50 MB) on
  Amazon Linux 2023 with standard CPU credits, an encrypted disk and IMDSv2 only.
- A security group that opens only the game port (`game_port`, default 80) to `allowed_cidrs`
  (everyone by default). No SSH. If you ever need a shell: `aws ssm start-session --target <instance_id>`.
- An instance role that can talk to Systems Manager and nothing else, so even a compromised box cannot
  create AWS resources. The app runs as an unprivileged user with the debugger off, and security
  updates apply themselves.
- With `alert_email` set: a monthly budget (`monthly_budget_usd`, default 15) that emails you at 80%
  actual and 100% forecast, and an alarm if more than 5 GB an hour leaves the box. Confirm the SNS
  subscription email once.

Day to day:

- **New code**: push to GitHub, then `./redeploy.sh` (or `./redeploy.sh <branch-or-commit>`) pulls
  it onto the running box and restarts the game over Systems Manager. Or rebuild the box from the
  branch tip with `terraform apply -replace=aws_instance.game`; the address stays.
- **Between game nights**: `./power.sh stop`. A stopped instance costs only its address, about $3.60
  a month; running, the whole thing is roughly $10. `./power.sh start` brings it back at the same URL.
- **Done with it**: `terraform destroy` removes everything, address included.

### Themes

Before anyone joins, the join screen offers a choice of skin: **Psychland Yard** (the default) or **Scotland Yard**. The first join locks it for the game; every connected page re-skins at once. New game and Reset both keep the theme, and because Reset empties the lobby the buttons come back then.

Every setting word lives under `themes/`, either as one file (`scotland_yard.json`, the base; any key another theme leaves out falls back to it) or as a folder of parts that are merged on load: `themes/psych/theme.json` holds the skin and the UI strings (title and tagline, the role words, the transport mode names long and short, the how-to text, chat labels, win and loss lines, the server's rejection messages), `cast.json` the character names, aliases, headshots and the visionary, and `visions.json` Shawn's lines. A key repeated across parts is an error. To add a third theme, copy the `themes/psych/` folder, change what differs, and restart.

In **Psychland Yard** the board is Santa Barbara, players pick a character from a list instead of typing a name, and one name can be held by one player at a time: detectives choose from Shawn, Gus, Lassie, Jules, Chief Vick, Henry, Woody, Buzz, Declan, Mary Lightly, Mackintosh and Staley; whoever becomes the suspect gets a suspect name (Yang, Despereaux, Yin, Allison, The Mantis, Ewan, Uncle Jack) and gets their detective name back if demoted. You can change your own character from the dropdown in your roster row. Transport is On Foot, The Blueberry, Lassie's Cruiser and Henry's Fishing Boat; the black ticket is a Pineapple. The title is set in Dateline Bold (the file in `static/fonts/` is served to players) in Psych green. **Shawn's visions** need no switch: if Shawn is a detective, three times a game a vision from Shawn lands in the SBPD chat (the theme's `visionary` names him; the lines are its `visions` list). It is 80s pop-culture nonsense and tells the detectives nothing about where the suspect is.

### The table on a TV

Open `http://<the Mac's address>:5000/table` in the TV's browser, or cast a browser tab showing it. The table has no seat and nothing to press: before the game it shows who is in and a QR code big enough to scan from the sofa; during the game the board, the ticket ledger, the suspect's travel log and whose turn it is; at the end, the replay. It shows only what a detective's screen shows, so the suspect can look at it too. It never touches the token a phone on the same browser uses for its seat.

### Phones

The page reshapes itself on a phone: in the lobby, two tabs along the bottom (the room and its chat); in the game, a compact banner on top and five tabs (move, map, tickets, log, chat). On your turn the move tab zooms the board to every stop you can reach; tap a ring, pick the ticket. Drag and pinch the board as you like, and the round button in the corner recentres it. The suspect's phone is the same, with a countdown of moves until the next reveal.

Add it to the home screen for a full-screen game: on an iPhone, Share → *Add to Home Screen*; on Android, the browser menu → *Add to Home screen* (over plain http Android keeps its address bar; only https hides it). The lobby's QR code points at the Mac's `<hostname>.local` address when that resolves on your network, because a home-screen icon remembers the address it was made from and the `.local` name survives a changed IP. Belt and braces: reserve the Mac's IP address in your router's DHCP settings so the numeric address never changes either.

### Phones, dropped connections and the host

The game never acts on a player's behalf. A phone that locks, sleeps or dies drops its connection, and nothing happens to the seat: not in the lobby, not mid-game, not at the start. When the player to move is offline the banner on every screen says `Waiting for … to reconnect` and the game waits. Only a real absence is announced in chat, after a minute.

- **Same phone back:** the page reconnects and the seat is restored automatically, with position, tickets and chat. A phone that wakes from its lock screen checks its link at once and is back within a couple of seconds; a seat that has really gone quiet shows as offline after about ten.
- **Different phone:** pick your own name from the join list (offline seats are marked) and the seat moves to the new device; the old one is told. Nobody has to approve it.
- **The host is a person, not a connection.** The first to join holds the controls and keeps them through any lock screen. If the host has been gone a full minute, anyone can press *Take the controls* on the host's row; the host can also hand them over at any time with *Make host*. The controls never move on their own.
- **Skip and kick are the host's only tools.** *Skip turn* in the banner passes over the player to move. *Remove* takes a player out of the game: before the start the seat simply goes; mid-game a detective's piece stays where it stood, greyed, and still blocks that stop. Removing the suspect ends the game for the detectives; removing the last detective ends it for the suspect.

Reserve the Mac's IP address on your router (a "DHCP reservation") so the address the phones saved keeps working from one game night to the next.

### Players join the game

Each player enters a name, picks a colour, and presses `Join`.  Everyone lands in the lobby as a detective.
No two players can look alike: if a colour is too close to someone else's (CIE76 delta-E under 45, the same measure the reveal X uses) the server moves it round the hue wheel to the nearest distinct shade and tells the player so in the chat. The picker is free otherwise, and the same rule applies when a colour is changed later.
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

A finished game that everyone has walked away from is a different case: nobody holds the controls, and a started game takes no new seats, so the next night's players would be locked out. Once every seat has been offline for a full minute, anyone opening the page sees **Start over**, which resets to a fresh lobby in the same theme and leaves a line in the new lobby's chat saying the last game was cleared, so a phone that comes back later knows why its seat is gone.


## Objective

Detectives attempt to track down Mr. X by moving around the map via various forms of transportation.  The goal is for a detective to land land on the same spot to capture him.  Detectives should play as a team.  

Mr. X is also moving around the map, but he is not visible on the map except during selected turns.  The transportation modes he uses are logged in the move log, so you can start to form educated guesses on his possible locations.


## Game Play

Mr. X always goes first in a round.   He will pick a destination & transport mode and click on the button to make that move.   Detectives will move one by one through the end of the round.  Movement requires a ticket for that transportation mode, so once all your Taxi tickets are used up, you can no longer use taxis to move around.

At various points during the game, Mr. X will reveal his location on the map, which will allow you to zero in on his location.


### End Game
If a detective moves to the same spot as Mr. X, the detectives win and the game is over.

If Mr. X gets through 24 rounds without being caught, Mr. X wins and the game is over. If Mr. X cannot move at all, because every stop next to him is held by a detective (or he has no ticket for any line out), he is caught, as in the printed rules: the game ends there and the banner says which stop he was boxed in at. A detective who cannot move is simply passed over.

---

## How it's built


### The Application

It's primarily a flask & flask-socketio app, with the web side functioning as a SPA.  


### The map

The map image is borrowed from Wikipedia, as are the ticket token images used.   The original game board is an quasi-isometric view of the streets of London.  Our map is a fully grid-oriented/orthogonal model of that board, which obviously is much easier to deal with.

The python module netowrkx is used to implement the map as bi-directional multi-edge graph.   The stops are nodes, and are read in from a file I had to key in myself.  The edges are also read in from a file, again keyed in manually.

For each to/from location pair, we programmatically inject an "incognito" edge to allow for the incognito move functionality.

The player markers are drawn by the browser over the static map image. The page receives every stop's grid position when it loads and a `positions` event whenever the board changes; each marker is an absolutely positioned element at a percentage offset, so the markers track the image when the window is resized. The current player's marker blinks. Mr X's own marker (and his legal moves) appear only on his screen and only while he hovers the map; detectives see him only on reveal turns, when the server includes him in `positions`.

When the game ends the server stays up and every page replays it: all markers step together, one round at a time, leaving a trail in each player's colour (Mr X's full route included), looping until the host presses **New game**. The trails follow the transit lines as drawn on the map, bends and all, rather than cutting straight between stops: `static/edge_paths.json` holds the drawn route of every edge, and the marker slides along it while the trail grows behind it. That file is generated by `tools/trace_edges.py`, which masks each line colour in the map image and walks a shortest path along it between the two stops. Rerun it (`pip install -r requirements-dev.txt`, then `python -m tools.trace_edges`) whenever the map image, `grid_locations.csv` or `stop_defs.csv` changes; the few edges the tracer gets wrong are written by hand in `edge_overrides.json`, which wins over the traced result. The server never needs the image libraries, only the JSON. New game keeps the lobby, colours and the Mr X choice and reshuffles the starting positions; **Reset** still wipes everything. The lobby shows each joiner's IP address next to their name, and the host's share panel carries a QR code for each address so phones can join by scanning the host's screen.

Before the game starts the host sets the **game options** in the lobby, which everyone can see: each side's starting tickets (detectives: taxi 10, bus 8, tube 4, and 0 black tickets unless the host hands some out, which also lets them ride the ferry; Mr X: 25 of each plus 2 black), the number of rounds (24), the Mr X moves on which he is revealed (3, 8, 13, 18, 24), and an *Unlimited* box that gives detectives endless taxi, bus and tube tickets (the ledger shows ∞). They lock when the game starts and carry over to a New game. Each player can tick **Ready**, and the host's lobby message counts how many are; the **Start game** button is red until every online seat is ready and green once they all are (it can be pressed either way, as long as there is a Mr X and a detective).

The lobby has an open **chat** that everyone sees, for sorting out who plays whom; it stays through a New game and clears on Reset. The room narrates itself in italics: who joined, who is now Mr X, who went offline (after a five-second grace so a page refresh says nothing) and who came back. In both chats, typing `@` pops up the player names to pick from, and a mentioned name is drawn in that player's colour; a line under the log shows who is typing, and in the detectives' chat Mr X never sees it. During the game the detectives have a **chat** of their own in the sidebar. Mr X cannot read it unless they let him: each message has an *Also tell Mr X* box, off by default, that sends that one message to him as well; messages he has not seen are shaded, and the ones he has are tagged. Mr X sees only what was sent his way, and he can talk back: anything he posts goes to everyone, shaded red. The chat is replayed to a page that refreshes, filtered the same way.

Detectives can also point. When it is not your turn, click or tap a stop and a popup offers **Direct a detective** with a button per detective; pick one and an arrow with their name, in their colour, appears over that stop on every detective's board, with a line in the detectives' chat ("Shawn → Gus: stop 163"). The × on the arrow hides it on your own board; for whoever placed it, × cancels it everywhere. It also disappears on its own once the directed detective moves, and a new direction from the same person to the same detective replaces the old one. Mr X sees none of this, and neither does the TV.

On your turn the legal destinations are ringed on the map, coloured by ticket type, and can be clicked to move; where two ticket types reach the same stop a small picker asks which to use. The move buttons under the turn banner do the same thing.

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
* the turn logic is accidentally recursive, but could probably be done in a for loop
* socket events are sometimes nested, need to unravel that
* Now that markers are drawn in the browser, animate movement and keep a path of Mr X to be revealed at the end of the game
* Possibly use something like vue.js to make the UI layer more modern & easier to support
* Use the _actual_ gameboard (gameboard.png); needs a new stop-coordinate table for that image


# See Also

https://github.com/emil64/Scotland-Yard
https://github.com/emil64/Scotland-Yard-AI

