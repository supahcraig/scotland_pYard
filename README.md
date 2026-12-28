# Psychland Yard

A browser game for family game night: the SBPD chase a slippery suspect across Santa Barbara while everyone plays
from their own phone and the board sits on the TV. It is the classic board game **Scotland Yard**, reskinned for
fans of *Psych*, and it runs on one computer in the house (or one small cloud box) with nothing to install on the
phones.

<p align="center">
  <img src="docs/images/lobby.png" alt="The lobby on a laptop: four players seated, the game options set by the host" width="820">
</p>

## The game underneath: Scotland Yard

Scotland Yard is a hide-and-seek board game. One player is the fugitive, Mr X; everyone else is a detective. All of
them move around a city map by taxi, bus and underground, and every move costs a ticket of that kind. The
detectives can always see each other, but Mr X is invisible except on a handful of *reveal* moves, when his marker
appears for one turn. Between reveals the detectives only know which kind of ticket he used, so they reason about
where he could be and try to close in. Mr X also holds a few black tickets that hide even the transport he used
and let him take the ferry. The detectives win by landing on his stop; he wins by staying free for 24 rounds, and
loses if they box him in with no legal move.

Psychland Yard keeps those rules and changes the words: the detectives are **the SBPD**, Mr X is **the suspect**,
and the tickets are **On Foot**, **The Blueberry**, **Lassie's Cruiser**, **Henry's Fishing Boat** and the
**Pineapple** (the black ticket). The original Scotland Yard skin is still there as a second theme if you want the
London board and plain names.

## Running it

The server is a small Python web app. Pick one of the three ways below, then open the address it gives you.

### On a computer in the house (Python)

You need Python 3.11 or newer.

```
git clone https://github.com/supahcraig/scotland_pYard.git
cd scotland_pYard
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open `http://localhost:5000` on that computer. Phones on the same wifi use the computer's address instead, and the
host's lobby shows it with a QR code to scan (the machine's IP address and, when the network resolves it, its
`<hostname>.local` name). Give the computer a fixed address in your router's DHCP settings so the address the
phones saved keeps working next game night.

Everything the server prints also goes to `server.log` in the project folder. Optional environment variables:

| Variable | What it does |
|---|---|
| `PORT` | Listen on another port (default `5000`). |
| `GAME_HOST` | The address to show players instead of the detected one, e.g. a name from your router. `name` or `name:port`. |
| `GAME_LOG` | Where the log file goes; empty for no file. |
| `GAME_DEBUG=1` | Flask's auto-reloader and debugger while working on the code. Off by default: the reloader restarts the server and wipes a running game. |
| `GAME_SOCKET_LOG=1` | Socket.IO's own connection log, for when a phone keeps dropping. |

### In Docker

```
docker build -t psychland-yard .
docker run -d -p 5000:5000 -e GAME_HOST=<this computer's name or IP> psychland-yard
```

`GAME_HOST` matters here: inside a container the server detects the container's own address, which phones cannot
reach, so tell it what to put on the QR code.

### In AWS, for a game night away from home

`deploy/` holds Terraform that runs the game on one small EC2 instance with a fixed public address. Running it
costs roughly $10 a month, a stopped one about $3.60, and `terraform destroy` removes everything.

```
cd deploy
cp terraform.tfvars.example terraform.tfvars    # set alert_email
AWS_PROFILE=<your profile> terraform init
AWS_PROFILE=<your profile> terraform apply
```

`apply` prints the URL; the game answers about two minutes later. Point a TV at `<url>/tv` and the phones at the QR
code. The full guide, including updating the box and stopping it between game nights, is in
[docs/deploy-aws.md](docs/deploy-aws.md).

## The lobby

<p align="center">
  <img src="docs/images/lobby-phone.png" alt="The lobby on a phone" width="260">
  <img src="docs/images/lobby-chat-phone.png" alt="The lobby chat on a phone, with a mention drawn in the player's colour" width="260">
  <img src="docs/images/tv-lobby.png" alt="The TV before the game: who is in, and a QR code to scan" width="420">
</p>

Everyone opens the address on their phone, picks a **character** and presses *join*. The first to join is the
**host** (the *chief*) and holds the controls. Detectives choose from Shawn, Gus, Lassie, Jules, Chief Vick,
Henry, Woody, Buzz, Declan, Mary Lightly, Mackintosh and Staley; one name can be held by one player at a time, and
Gus can play under any of his aliases (Ghee Buttersnaps, Lavender Gooms, Hummingbird Saltalamacchia and sixteen
more are grouped under him in the list). Every character has a headshot, which marks their piece on the board.
Anyone can press **play the suspect** to take that role, and gets a suspect name (Yang, Despereaux, Yin, Allison,
The Mantis or Uncle Jack) and their detective name back if someone else takes it over. Staley and Despereaux share a
face on purpose.

Each player's row has a colour swatch behind their picture (the colour rings the headshot and marks their trail in
the replay). Colours too close to someone else's are nudged apart automatically. Tick **ready** so the host knows
you are set; the host's *start game* button turns green when everyone online is ready. The host can also *make
suspect*, *remove* a player or *make host* from any row.

The **lobby chat** is for sorting out who plays whom. Type `@` to pick a name and it is drawn in that player's
colour; a line under the log shows who is typing.

### Game options

The host sets these in the lobby and everyone sees them. They lock when the game starts and carry over to the next
game.

| Option | Default | Notes |
|---|---|---|
| SBPD tickets: On Foot / Blueberry / Cruiser | 10 / 8 / 4 | Per detective. |
| SBPD Pineapples | 0 | Give the detectives black tickets, which also lets them take Henry's boat. |
| Suspect tickets | 25 / 25 / 25 | Plus 2 Pineapples. |
| Unlimited SBPD tickets | off | Endless On Foot, Blueberry and Cruiser tickets for the detectives (the ledger shows ∞). Good for beginners. |
| Rounds | 24 | The suspect wins if still free after this many. |
| Suspect revealed on moves | 3, 8, 13, 18, 24 | The suspect's moves on which the whole board sees him. |

## Playing

<p align="center">
  <img src="docs/images/suspect-phone.png" alt="The suspect's phone: only he sees his own piece, with a countdown to the next reveal" width="260">
  <img src="docs/images/move-phone.png" alt="A detective's turn on a phone: the board zoomed to every stop she can reach" width="260">
  <img src="docs/images/chat-phone.png" alt="The SBPD chat on a phone" width="260">
</p>

The suspect moves first each round, then the detectives in turn. On your turn the **move** tab zooms the board to
every stop you can reach, each ringed in the colour of the ticket that gets you there; tap a ring and, where two
kinds of ticket reach the same stop, pick which to spend. The **map** tab shows the whole board (drag and pinch,
and the round button in the corner finds your piece again), **tickets** what everyone has left, **log** the
suspect's travel log, with a `?` where his destination is still hidden, and **chat** the SBPD's private channel.

The suspect sees his own piece and a countdown of moves until the SBPD see him. Everyone else sees him only on the
reveal moves, and otherwise only which ticket he spent. He is caught when a detective lands on his stop, or when
every stop next to him is taken and he has no legal move. A detective who cannot move is passed over.

When the game ends the board **replays** it on every screen: the pieces step through the rounds together, trailing
each player's colour, with the suspect's whole route finally visible. The host's *new game* keeps the lobby and the
options and deals new starting positions.

### The SBPD chat

The detectives have a chat the suspect cannot read. Every message has an **Also tell the suspect** box, off by
default; tick it and that one message goes to him too, and is tagged *seen by the suspect* for everyone else. The
suspect can talk back, and his messages reach everyone, shaded red. `@` mentions work here as in the lobby.

### Pointing at the map

<p align="center">
  <img src="docs/images/direct-phone.png" alt="A detective taps a stop while waiting for her turn and picks who should go there" width="260">
  <img src="docs/images/game-desktop.png" alt="The same game on a laptop: the arrow for Lassie at stop 142, the ticket ledger and the suspect's log" width="620">
</p>

While you wait for your turn, tap any stop and pick a detective: an arrow with their name, in their colour, appears
over that stop on every detective's board, and a line goes in the SBPD chat. The × on the arrow hides it for you;
the person who placed it can cancel it for everyone, and it disappears by itself once that detective moves. The
suspect sees none of this.

### Shawn's visions

If Shawn is on the case, three times a game a vision from Shawn lands in the SBPD chat. It is 80s pop culture
nonsense and tells the detectives nothing about where the suspect is.

## The TV

<p align="center">
  <img src="docs/images/tv-game.png" alt="The TV during the game: the whole board and the suspect's travel log" width="820">
</p>

Open `http://<the server's address>:5000/tv` in the TV's browser, or cast a browser tab showing it. The TV has no
seat and nothing to press: before the game it shows who is in and a QR code big enough to scan from the sofa,
during the game the board, the suspect's travel log and whose turn it is, and at the end the replay. It shows only
what a detective's screen shows, so the suspect can look at it too.

## Phones, dropped connections and the host

Nothing happens to a seat because a phone locked, slept or lost wifi. The page reconnects by itself and picks the
seat back up with its position, tickets and chat; while someone is away the roster shows them offline and the game
waits for them (the banner says *Waiting for … to reconnect*). On a different phone, pick your own name from the
join list to move the seat there. Add the page to the home screen (iPhone: Share → *Add to Home Screen*; Android:
browser menu → *Add to Home screen*) for a full-screen game.

The host is a person, not a connection, and keeps the controls through any lock screen. Only the host can **skip**
the player to move or **remove** a player (a removed detective's piece stays where it stood and still blocks that
stop). If the host has been gone a full minute, anyone can press *take the controls* on their row. **Reset** sends
everyone back to an empty lobby; and when a finished game has been abandoned by everyone for a minute, whoever opens
the page next sees **start over**.

## Themes

The join screen offers two skins, **Psychland Yard** (the default) and **Scotland Yard**. The first join locks it
for the game. Every word, name, headshot and vision lives in `themes/`, so a third skin is a folder of JSON and
pictures away: see [docs/themes.md](docs/themes.md).

## Under the hood

Flask and Flask-SocketIO on the server, one page of plain JavaScript in the browser, networkx for the board, and a
tracer that follows the drawn transit lines so the replay pieces slide along the streets. How the pieces fit, how
the map data is made, and the known issues and ideas list are in [docs/how-it-works.md](docs/how-it-works.md).
