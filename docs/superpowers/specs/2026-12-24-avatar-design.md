# Avatar renderer — short design

**Status:** built from the agreed mobile plan (piece 2 of 5), 2026-12-24.
**Size:** small change. One function, one CSS block, one theme key, one loader rule.

## Intent

Every surface that shows a player today draws them its own way: a `.chip` in the roster, a `.dot` in the ledger header and the mention popup, a `.marker` on the board and in the replay, the `#youBadge .dot`. The user is building a set of character headshots for the Psychland Yard theme. When those land, one place must change, not six. The TV page and the phone layout (pieces 3 and 4) will draw players too, bigger. They should call the same function.

## Goals

- One JS function, `avatar(player, size)`, returns the element every surface uses to picture a player.
- A headshot shows wherever the theme has one for that character; otherwise the player's colour disc, exactly as today.
- The player's colour stays meaningful with a headshot: it becomes the ring round the picture, and names in chat and the banner stay in that colour.
- Dropping a new headshot file into the repo needs no code change.

## Non-goals

- Shipping the headshots themselves (piece 5; the user's image set is not finished and the files are untracked in the live checkout).
- Changing how names are coloured in chat, typing dots and mentions (text colour, unchanged).
- Replacing the colour `<input>` for your own roster row: it is a control, not a picture. It keeps the colour disc look.

## Approaches

1. **Explicit map in the theme JSON** (`"headshots": {"Shawn": "shawn.jpg"}`), files under `static/images/characters/<theme_id>/`. Loader keeps only entries whose file exists. Filenames can differ from names (the user's files are `vick.jpeg` for Chief Vick, `juliet.jpeg` for Jules). **Picked.**
2. Discovery by slug of the character name. No config, but `chief_vick.jpeg` ≠ `vick.jpeg` so the user would have to rename what they already made. Rejected.
3. Per-player upload at join time. Far more than asked; rejected.

## Design

**Server** (`game.py`): `load_themes` resolves each theme's optional `headshots` map to URLs `/static/images/characters/<theme_id>/<file>`, dropping any whose file is missing, so the client never requests a 404. The Scotland Yard theme has none. Psych gets an empty map now; piece 5 fills it. Merge rule: `headshots` is not inherited from the base theme (a Psych-less Scotland Yard must never show a Psych face).

**Client** (`templates/index.html`): `avatar(p, size)` where `p` has `name` and `color` (lobby entries, `players[]` rows, `lastPositions.players` rows and mention matches all do) and `size` is `'sm' | 'md' | 'lg'`. Returns a `<span class="avatar avatar-sm">` with `--c: <color>`; if `THEME.headshots[p.name]` exists, it contains `<img src alt="">` and gains class `photo`. The caller adds its own classes (`marker`, `current`, `inactive`, `revealed`) and children (the reveal X). Surfaces switched: roster chip (others' rows), ledger header dot, mention popup dot, board markers (detectives and the revealed Mr X), replay markers, you-badge dot. Mr X's own hidden-marker ring stays a dashed ring (no face: the face would be visible to anyone looking over his shoulder... it is only on his own screen, so it may show the face too; builder's call: show it).

**CSS** (`static/css/theme.css`, new block): `.avatar` is a circle filled with `var(--c)`; `.avatar.photo` shows the image `object-fit: cover` with a `box-shadow: 0 0 0 Npx var(--c)` ring. Sizes: sm 14px (ledger, popup), md 22px (roster, badge), lg = the marker's existing percentage width (the marker keeps its own sizing rules; `avatar` only adds the fill/photo). `.marker.inactive` greyscale applies to the photo as well.

**Tests**: `tests/test_theme.py` loader keeps only existing files and does not inherit headshots; `tests/test_template_js.py` asserts the `avatar(` helper exists and that each of the six surfaces calls it (substring checks, as the file's other tests do), and `node --check`.

## Left to the builder

Exact ring width per size; whether the reveal X sits over the photo at reduced opacity or the photo is dimmed under it (pick what reads at marker size).
