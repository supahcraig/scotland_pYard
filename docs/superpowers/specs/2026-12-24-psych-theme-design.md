# Psychland Yard: a theme system and the Psych skin — design

Date: 2026-12-24. Branch: `psych`. Builds on `main` at 939bbcb (lobby polish).

## Intent

Let the host turn the game into **Psychland Yard** before anyone joins: the
same London board renamed Santa Barbara, players picking Psych characters
from a list instead of typing a name, transport renamed, a green lowercase
Dateline title, and, when Shawn is playing, three "visions" a game posted
to the detectives' chat as 80s pop-culture nonsense. Requested by the host
for family games; the family are Psych fans.

## Goals

1. **Themes are data.** Every player-visible word that belongs to the
   setting (title, tagline, role names, transport names, how-to text,
   chat labels, win/loss lines, map caption) comes from a theme file. The
   current game becomes the `scotland_yard` theme and must look and read
   exactly as it does today.
2. **Theme is chosen on the join screen while the lobby is empty**, by
   whoever is looking at it, and locks the moment the first player joins.
   Every connected page re-skins at once. New game and Reset both keep the
   theme; since Reset empties the lobby, the theme buttons reappear and the
   theme can be changed then.
3. **Psych names come from lists.** Detectives: Shawn, Gus, Lassie, Jules,
   Chief Vick, Henry, Woody, Buzz, Declan, Mary Lightly, Mackintosh,
   Staley. Suspects (Mr X): Yang, Despereaux, Yin, Allison, The Mantis,
   Ewan, Uncle Jack. A name can be held by one player at a time. A player
   who becomes the suspect gets a suspect name; one who stops being the
   suspect gets a detective name; a player can change their own name from
   the list in the roster.
4. **Transport renamed** in Psych: taxi → On Foot, bus → The Blueberry,
   tube → Lassie's Cruiser, ferry → Henry's Fishing Boat,
   incognito → Pineapple, 2x → Double Shot. (Last two are my call.) Short
   forms for the travel-log chips and ledger rows: Foot, Blueberry,
   Cruiser, Boat, Pineapple, 2x. Note: the board has no ferry tickets in
   play (ferry edges are ridden with incognito tickets), so the Boat is
   named only in the how-to text.
5. **Look**: title in Dateline Bold, all lowercase, Psych green, on the
   existing dark panels; the mustard accent becomes that green.
6. **Shawn's Gift**: a host option, on by default, shown only in the Psych
   theme. If a detective named Shawn is in the game, three times a game a
   line appears in the detectives' chat from Shawn, drawn from the theme's
   vision lines. It carries no information about the suspect.

## Non-goals

- No new map art. The board stays as drawn, called Santa Barbara.
- No per-player theme: one theme per game, everyone sees the same.
- No change to rules, tickets, reveal mechanics or chat visibility.
- No theme editor in the UI; themes are files in the repo.

## Anti-goals

- A vision that leaks the suspect's position, ticket or direction.
- Two players with the same character.
- The Scotland Yard theme reading differently than it does today.

## Constraints

- Flask-SocketIO, single `Game` in memory, vanilla JS in one template, no
  build step. `unittest`.
- Theme files: `themes/<id>.json`. Loaded once at import. Unknown ids are
  rejected.
- The font file `Dateline Bold.ttf` (SWFTE, 1995, flagged embeddable) is
  copied from the host's Mac into `static/fonts/` and served to players on
  the LAN. Served only in the Psych theme.
- Names ≤ 24 characters, as today.

## Approaches considered

- **Theme as data file + one template reading labels (chosen).** Both
  themes are JSON; the page reads `THEME.*` for every label and the
  server for the few strings it emits. One place to add a third theme.
- **Two templates.** Duplicate `index.html` per theme. Fast to start,
  every later feature done twice. Rejected.
- **CSS-only reskin with a body class.** Handles colours and fonts, cannot
  rename words or replace the name box with a dropdown. Insufficient alone;
  the chosen approach still uses a body class for the CSS part.

## Design

### Theme files

`themes/scotland_yard.json` and `themes/psych.json`, each:

```json
{
  "id": "psych",
  "title": "psychland yard",
  "tagline": "the hunt for the suspect across santa barbara",
  "city": "Santa Barbara",
  "roles": {"mrx": "the suspect", "mrx_short": "Suspect", "detective": "detective", "detectives": "the SBPD"},
  "modes": {"taxi": "On Foot", "bus": "The Blueberry", "underground": "Lassie's Cruiser",
            "ferry": "Henry's Fishing Boat", "incognito": "Pineapple", "2xMove": "Double Shot"},
  "modes_short": {"taxi": "Foot", "bus": "Blueberry", "underground": "Cruiser",
                  "ferry": "Boat", "incognito": "Pineapple", "2xMove": "2x"},
  "names": {"detectives": ["Shawn", "Gus", ...], "mrx": ["Yang", "Despereaux", ...]},
  "strings": {
    "join_placeholder": "Pick your character",
    "roster_empty": "Nobody here yet. Pick a character to join.",
    "claim_mrx": "Play the suspect", "make_mrx": "Make suspect", "mrx_badge": "Suspect",
    "chat_title": "SBPD", "chat_placeholder": "Message the other detectives",
    "also_tell": "Also tell the suspect", "also_tell_title": "Off by default: the suspect will not see this message",
    "chat_empty": "Nothing yet. The suspect cannot read this unless you tick the box.",
    "lobby_chat_empty": "Nothing yet. Everyone in the lobby sees this.",
    "travel_log": "Suspect's travel log", "revealed_on": "Suspect revealed on moves",
    "win_caught": "The suspect has been apprehended!", "win_escaped": "The suspect has eluded the SBPD!",
    "how_to": ["...paragraphs..."],
    "map_alt": "Map of Santa Barbara",
    "mrx_offline": "The suspect ({name}) is offline", "nobody_mrx": "Nobody has claimed the suspect yet",
    "need_detective": "Need at least one detective", "only_host_mrx": "Only the host can assign the suspect to someone else",
    "mrx_no_chat": "The suspect does not get to join the detectives' chat",
    "occupied": "Stop {stop} is occupied by a detective."
  },
  "visions": ["...", "..."],
  "options": {"shawns_gift": {"label": "Shawn's Gift", "player": "Shawn"}}
}
```

The `strings` list above is illustrative. The real set is **one key per
player-visible literal in the template and server** (the builder greps for
Mr X / London / detective / Taxi / Bus / Tube / Incognito and the ticket
and chat labels); `scotland_yard.json` lists every key with today's exact
words, `"names": null` (free entry), no `visions`, no `options`. Any key
missing from another theme falls back to the Scotland Yard value;
`psych.json` is written out in full anyway. Casing: sentence-position
strings use `roles.mrx` ("You are the suspect"); the badge uses
`roles.mrx_short` ("Suspect").

`game.py`: `THEMES = load_themes()` (dict id → merged theme), `BASE_THEME = 'scotland_yard'` (merge base), `DEFAULT_THEME = 'psych'` (what a fresh game opens in; changed from Scotland Yard at the user's request after seeing it run),
`Game.theme_id`, `Game.theme` (property → `THEMES[theme_id]`),
`set_theme(theme_id) -> (ok, reason)`: refused if the lobby is not empty
or the id is unknown. `fresh_for_rematch` copies `theme_id`.

### Choosing the theme

- Join screen, above the join form, a row of theme buttons ("Scotland
  Yard", "Psychland Yard"), visible only while `lobby` is empty and the
  game has not started. Click → `set_theme {theme}`. Server validates,
  `broadcast_lobby()`.
- `lobby_payload` carries `theme` (the full merged theme dict). Clients
  apply it in `renderLobby` via `applyTheme(theme)` (below). The page
  therefore re-skins on connect too.
- `reset_game` builds a fresh `Game()` and copies `theme_id` onto it.
- The `/` route also passes the theme to Jinja so the first paint already
  carries the right title, `data-theme`, fonts and labels; there is no
  flash of London on load or refresh.

### Applying a theme on the page

- `applyTheme(theme)`: sets `document.body.dataset.theme = theme.id`,
  `<title>`, `h1`, `.tagline`, map `alt`, the how-to paragraphs, every
  static label (ids added to the elements that carry theme words), the
  `MODE_LABEL` table (now `theme.modes`), and `window.THEME = theme`.
  Dynamic text (`'Mr X' + ...` built in JS: banner lines, reveal marker
  title, badges, chat tags, ready message) reads `THEME.roles` and
  `THEME.strings` at render time.
- Join form: with `theme.names`, the name text box is replaced by a
  `<select>` of the detective names not currently taken (per
  `lobby`), re-rendered on every lobby update; without, the text box as
  today.
- Roster: in a names theme, my own row shows a `<select>` of free names
  for my role (plus my current one); change → `rename {name}`.
- `claim_mrx` / role change: the server picks the first free name for the
  new role. The client's roster select lets the player change it.

### Server-side names

- `Game.free_names(role) -> list[str]` from the theme lists minus names
  held in the lobby. Empty list in a free-entry theme.
- `add_to_lobby`: in a names theme the name must be in `free_names('detective')`,
  else `(None, reason)`; `handle_join_lobby` rejects with the reason.
- `set_mrx(sid)`: in a names theme, the new suspect's name becomes the
  first free suspect name (their detective name is released first and
  remembered on the entry as `was`). The previous suspect gets back the
  detective name they held before promotion if it is still free, else the
  first free detective name, else unchanged. The system line reads
  "<new name> is now the suspect" using the *new* name, and a system line
  "<old> is now <new>" for every rename that happened. Returns
  `(changed, renames)` where renames is a list of `(old, new)`.
- `rename(sid, name) -> (ok, reason)`: lobby only, names theme only; name
  must be free and belong to the player's role list. New event `rename`,
  rejected after start. System line "<old> is now <new>".
- `create_players_from_lobby` unchanged (names carry over).
- Server strings (`can_start` reasons, `handle_claim_mrx` / chat rejects,
  `end_game` messages, `move_rejected` occupied) format from
  `game.theme['strings']`.

### Look

- `static/fonts/Dateline Bold.ttf` committed to the repo (it ships in the
  Docker image) + `@font-face { font-family: 'Dateline'; }` in `theme.css`.
- `body[data-theme="psych"]` overrides: `--mustard: #7ac142`,
  `--mustard-dark: #5a9a2e`, `h1 { font-family: 'Dateline', var(--display);
  font-weight: normal; text-transform: lowercase; letter-spacing: 0.02em; }`,
  tagline lowercase. The reveal X stays red; the suspect keeps the bowler
  hat badge icon (it is a neutral villain mark). Everything else inherits.
- Scotland Yard: no CSS change.

### Shawn's Gift

- `DEFAULT_OPTIONS['shawns_gift'] = True`; validated as a bool,
  `opts.get('shawns_gift', True)` when absent. The options block shows the
  checkbox only when `theme.options.shawns_gift` exists; label from the
  theme.
- At `start_game`, if the theme has `visions`, the option is on, and a
  detective's name equals `theme.options.shawns_gift.player`: pick 3
  distinct *round starts* k from `range(1, rounds)` → `game.vision_rounds`
  (k = 0 is the start of the game, never chosen). Fewer than 3 if
  rounds < 4. `game.round_starts` counts how many times a round has begun
  (the existing `round_number` starts at 1 and is not used for this).
- In `initiate_turn`, when the suspect's turn comes up (turn_index 0),
  *before* any skip branch: `round_starts += 1`; if `round_starts - 1` is
  in `vision_rounds` and not yet fired: `msg = game.add_chat(shawn, line,
  to_mrx=False)` with `msg['vision'] = True`, emitted to `chat_recipients`
  like any detective message, so it lives in the history and survives
  refresh. Lines are chosen without repetition within a game.
- Client: `.msg.vision` renders italic with a small "vision" tag; author
  shown as Shawn in Shawn's colour.
- Vision lines (theme file, ~16): e.g. "I'm getting something... a
  DeLorean... no, a Trans Am... Gus, write this down: 88 miles per hour.",
  "The spirits are telling me he was last seen near a Blockbuster. Or a
  Fotomat.", "I see... a Rubik's cube, solved on only one side. He's
  cocky." None mention a stop, a transport mode or a direction.

### Tests

- `tests/test_theme.py`: both theme files load; Scotland Yard labels
  equal today's literals; every Psych key present; merge fallback;
  `set_theme` refused with a seated player or unknown id; rematch keeps
  theme; reset returns to default.
- `tests/test_lobby.py`: `free_names`, join with a taken/unknown name
  refused in Psych, free entry still works in Scotland Yard; `set_mrx`
  renames both ways and reports; `rename` rules; `shawns_gift` option
  validation.
- `tests/test_app_lobby.py`: `set_theme` socket flow (locks after first
  join, re-skins payload), join rejected with reason, `rename` event and
  system lines, options payload carries `shawns_gift`.
- `tests/test_game_flow.py` (or existing flow tests): three vision rounds
  chosen when Shawn plays and the option is on, none when off or Shawn
  absent, none in Scotland Yard; a vision message is a `to_mrx: False`
  chat entry flagged `vision`; the suspect never receives it.
- `tests/test_template_js.py`: inline script still parses; `applyTheme`
  reachable (no DOM test).

## Decisions taken during design (mine; easy to flip)

- Incognito → "Pineapple", 2x → "Double Shot".
- Role words: "the suspect" / "Suspect" badge, detectives collectively
  "the SBPD", individually still "detective".
- Font served only under the Psych theme; Scotland Yard keeps Oswald.
- Theme locks on first join rather than on host join: the host *is* the
  first join.
- Reset and New game both keep the theme; the theme buttons come back
  whenever the lobby is empty.
- Chips and ledger rows use the short mode names; buttons, options and
  how-to use the long ones.
- A player demoted from suspect gets their old detective name back when
  it is free.
- The suspect badge keeps the bowler hat.
- Visions are keyed to round starts counted in `initiate_turn`, not to
  `round_number`.
- Visions fire at the start of a round (before the suspect moves), three
  random rounds excluding the first.
- Visions are detectives-only chat; the suspect does not learn one
  happened.

## Left to the builder

- Exact green shade tuning against the dark panels.
- Dropdown styling to match `.sy-input`.
- The vision lines' wording (keep them information-free).
- How the `how_to` paragraphs are injected (array of strings → `<p>`s).
