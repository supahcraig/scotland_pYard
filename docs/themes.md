# Themes

A theme is everything a player reads or sees that is not the board itself: the title, the role words, the names
of the tickets, the UI strings, the character list and their headshots, and (for Psych) Shawn's visions. The game
ships two:

- **Scotland Yard** (`themes/scotland_yard.json`): the base. Players type a name; the words are the board game's.
- **Psychland Yard** (`themes/psych/`): the default skin, as a folder of parts.

The join screen offers both before anyone has joined. The first join locks the theme for the game; every connected
page re-skins at once. *New game* and *Reset* keep the theme, and because Reset empties the lobby the buttons come
back then.

## A theme file, or a folder of parts

A theme is either one JSON file, `themes/<id>.json`, or a folder `themes/<id>/` whose `*.json` files are merged on
load. The Psych folder is split by who edits what:

| File | Holds |
|---|---|
| `theme.json` | `id`, `title`, `tagline`, `city`, `roles`, `modes`, `modes_short`, `strings` |
| `cast.json` | `names` (detectives and suspects), `aliases`, `headshots`, `visionary` |
| `visions.json` | `visions`, the lines Shawn says |

A key that appears in two parts is an error, so a mistake cannot silently win. Any key a theme leaves out falls
back to the Scotland Yard base, so a new theme only needs the keys that differ. The `id` defaults to the file or
folder name. Other files in the folder (notes, a readme) are ignored.

## The keys

- `title`, `tagline`, `city`: the banner and the map's alt text.
- `roles`: `mrx`, `mrx_short`, `detective`, `detectives`, the words used in sentences ("the suspect", "the SBPD").
- `modes` and `modes_short`: the ticket names for `taxi`, `bus`, `underground`, `ferry`, `incognito` and `2xMove`,
  long and short. The rules do not change with the names: `ferry` is still the water crossing that only a black
  (`incognito`) ticket boards.
- `strings`: every UI phrase, 78 of them. Placeholders in braces (`{name}`, `{stop}`, `{n}`, `{url}`, `{host}`,
  `{target}`) are filled in by the page. `how_to` is a list of paragraphs for the how-to panel and may contain
  `<em>`.
- `names`: `detectives` and `mrx` lists. When present, players pick from a dropdown instead of typing, one name
  can be held by one player at a time, a player who becomes the suspect gets a suspect name and gets their
  detective name back if demoted. Leave it out (as Scotland Yard does) to let players type.
- `aliases`: character → list of other names that player may pick. The dropdowns group them under the character;
  whoever picks one holds that character's seat, and the alias is their display name. Gus has nineteen.
- `headshots`: character → image file under `static/images/characters/<theme id>/`. A file that is missing is
  dropped at load time, so the page shows the colour disc instead of a broken picture. Two characters may share a
  file (Staley and Despereaux do). Square cutouts around 480 px on a transparent background look best; the page
  draws them in a circle ringed with the player's colour.
- `visionary`: the detective name whose presence turns the visions on. `visions`: the lines to choose from. A game
  picks three distinct round starts (never the first) and three lines at random; nothing is sent if the visionary
  is not playing.

## Adding a theme

1. Copy `themes/psych/` to `themes/<yourid>/` and change what differs, or write one `themes/<yourid>.json` with just
   the keys you change.
2. Put headshots under `static/images/characters/<yourid>/` and name them in `headshots`.
3. Restart the server. The join screen shows a button per theme.

The suite checks the shipped themes: every string key present in the base, every Psych character pictured, no
duplicate keys across parts (`tests/test_theme.py`, `tests/test_headshots_everywhere.py`).

The Psych display face is Courier Prime (SIL Open Font License; the two weights and `OFL.txt` sit in `static/fonts/` and are served to players) in Psych green; `static/css/theme.css`
holds the per-theme colours, keyed on `html[data-theme]`.
