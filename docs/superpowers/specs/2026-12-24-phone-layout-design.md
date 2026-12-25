# The phone layout — design

**Status:** approach A chosen by the user in the mobile brainstorm of 2026-12-24 (piece 4 of 5); mockups A ("fit everything") for the move tab and A ("two columns of twelve") for the log tab are the user's picks. Everything else below is the builder's call unless marked as the user's.
**Size:** a project (a responsive mode across the page, a map viewport with fit/pan/pinch, a tab bar, home-screen install).

## Intent and why

The family plays from phones around a TV (piece 3). The desktop page shows everything at once; on a phone that is unreadable and the stops are too small to tap. The user wants one thing at a time, "sort of like how the Facebook app or Reddit mobile works": little buttons along the bottom for the chat, the ticket inventory and the suspect's travel log, plus a localized map that shows where you are and what you can reach, with every reachable stop a comfortable tap. The same page, reshaped: no second site, nothing new for the server to know.

## Goals (the user's, in order)

1. Below about 700 px wide the game view becomes five bottom tabs: **move**, **map**, **tickets**, **log**, **chat** (chat carries an unread count). The banner stays on top: round, whose turn, and for the suspect a countdown of moves until the next reveal.
2. **Move tab** (mockup A): the real board, zoomed so your own stop and every stop you can reach this turn are on screen, each reachable stop a ring at least 40 px across on screen. Tap a ring, pick the ticket, go. Taxi-only turns zoom in tight; a tube turn stretches the view.
3. **Waiting**: the same view without rings, centred on you, the banner naming who is up; the phone buzzes once when it becomes your turn.
4. **Map tab**: the whole board, pinch to zoom and drag to pan, double-tap to fit again.
5. **Tickets tab**: the existing ledger, one column per player, your column shaded.
6. **Log tab**: the travel log as two columns of twelve rounds, the whole game on one screen with nothing to scroll (the user declined a "since the last sighting" panel: "ok lets leave that alone then").
7. **Chat tab**: the chat fills the tab; the keyboard pushes the box up and hides the tab bar while typing; messages that arrive while another tab is open count on the badge. The suspect has no chat, so his phone shows four tabs.
8. **The suspect's phone is identical** to a detective's, plus "N moves until you're revealed" in the banner (user: no double move yet, "and i'm ok with that for now").
9. **Home screen install**: a web app manifest and the iOS meta tags so "Add to Home Screen" gives a full-screen page without the URL bar; a one-line nudge in the lobby on phones that are not yet installed.
10. **Addresses that last**: the QR code and the install nudge prefer the Mac's `<hostname>.local` address when it resolves, so a changed IP does not break home-screen icons; the README tells the host to reserve the Mac's IP on the router as the belt to that brace.

## Builder-check answers (the builder's calls)

1. **Host controls on a phone.** The masthead is hidden in the phone game view, so the host gets a **host button** at the right end of the banner (the ★ glyph, shown to the host, and to anyone while "Take the controls" is available). It opens `#hostSheet`, a panel above the tab bar with: Skip turn, Take the controls, New game (once the game is over), Reset, and one row per player with Remove and Make host. Every button calls the handler the desktop already has (`hostSkip`, `hostKick`, `hand_host`, `newGame`, `resetGame`). The game-over hint on phones says "Open the host menu to start a new game".
2. **What is a phone.** `matchMedia('(max-width: 700px), ((max-height: 500px) and (pointer: coarse))')`: a phone in landscape stays in the tab layout; a tablet or laptop never matches.
3. **Countdown semantics.** The suspect stands revealed at the start of his m-th turn, after making m − 1 moves. With L moves in his log and reveal moves `R`: let `m` be the smallest reveal ≥ L + 1. If `m == L + 1` the result is 0 and the banner shows `reveal_now` ("this move you're on the board"); otherwise it is `m − 1 − L` ("N moves until you're revealed"); `null` when no reveal remains (the hint is blank). `L` is the length of the move log from `update_map`, the same on his own page.
4. **Messages addressed to the suspect.** His phone has no chat tab until a message ticked "also tell the suspect" arrives (`showChatPanel` adds `has-chat` to the body); then the chat tab appears with its badge, read-only as on the desktop (no form).
5. **Which phones.** Both. iOS Safari has no `vibrate`, so the buzz is Android-only and the banner's green glow is the cue on every phone. Android Chrome gives a full-screen home-screen app only over https; over plain http on the LAN the shortcut keeps its address bar. The README's Phones section says so; https is out of scope.
6. **The nudge and the address.** The install nudge appears on phones that are not installed. If the lobby offers a `.local` URL and the page was not loaded from it, the nudge says "open <that address> on this phone first, then add it to your Home Screen" with the address as a link (the seat is reclaimed by name on the new origin: the presence rules cover it). Otherwise it says "add this page to your Home Screen for a full-screen game".
7. **Visual check.** Manual: the session's headless-Chrome driver (scratchpad, not committed) at 390 × 844 takes the seven screenshots and the builder looks at them; nothing in the suite depends on Chrome. The "≥ 40 px" ring size is pinned by the pure `fitStops` test (the ring size on screen is a constant), not by a screenshot.
8. **The suspect's hover-hide.** Dropped on phones: there is no hover, and his phone is in his hand. `body.phone .map-stage.mrx-screen .marker.mrx` etc. are always visible.
9. **The host's phone and the join address.** The share block stays on the host's phone, with a 160 px QR code and the URLs as text; the TV, if there is one, shows them large.

## Non-goals

- A native app, push notifications, or anything beyond the browser.
- Tablet-specific layouts: tablets get the desktop page (the user called tablets "a whole 'nother path"); the breakpoint is for phones.
- Changing any game rule or server event; the double move.
- Landscape phone layouts: portrait is designed for, landscape gets the same tabs and must stay usable.

## Anti-goals

- Two code paths for the board: the move tab and the map tab are the **same map stage** under a transform, not a second copy.
- A move that can be made by accident: a tap on a ring still opens the ticket picker; nothing moves on one tap.
- Breaking the desktop or the TV: the phone rules live under a `phone` class that only a narrow viewport sets.

## Constraints

- Flask + Flask-SocketIO, one Jinja template, inline JS, no build step; themes drive every word.
- Stop coordinates are on a 24 × 18 grid; markers and rings are positioned as percentages of the map stage (`placeAt`). The stage is the map image; the transform applies to the stage's wrapper.
- iOS Safari: `100vh` is unreliable; use `100dvh`/`visualViewport`. The `apple-mobile-web-app-capable` meta is what hides the URL bar once installed; a plain tab always has one.
- Tests run in unittest + node (no browser); the visual check is headless Chrome at a phone viewport (390 × 844) with touch emulation for the layout, not for gestures.

## Approaches

1. **Reshape the one page** (user's pick, approach A): media query + `body.phone` class; a tab bar shows one existing panel at a time; a viewport wrapper around the map stage gets `transform: translate() scale()`; `fitStops()` computes the transform from stop coordinates. **Picked.**
2. A separate `/m` phone template: a second copy of 1,600 lines of JS. Rejected (anti-goal).
3. Reuse a mapping library for the pan/zoom (Leaflet with an image overlay): a dependency, a rewrite of marker placement, and offline on a LAN. Rejected.

## Design

### Phone mode

- `body.phone` is set by the media query of answer 2 at load and on change, so CSS and JS agree. `static/css/phone.css` holds every phone rule, all scoped to `body.phone`.
- Lobby on a phone: one column (roster, options, start row, lobby chat); the share block stays for the host, small (answer 9); the install nudge (`#installNudge`) under the masthead when `body.phone` and not `navigator.standalone` and not `display-mode: standalone`; dismiss stores a flag in `localStorage` (`scotlandYardNudge`).
- Game on a phone: `.turn-banner` fixed at the top, compact (round · who · hint on one line, `.you` badge as the avatar only); a `#tabBar` fixed at the bottom (`env(safe-area-inset-bottom)` padding) with five buttons (`data-tab="move|map|tickets|log|chat"`), labels from the theme (`tab_move` … `tab_chat`), icons as inline SVG; `#chatBadge` on the chat tab. The main area between them is `100dvh` minus both, `overflow: hidden`; the active tab's panel fills it; `body.phone` + `data-tab` on `<body>` chooses which of `.map-panel`, `#ledgerPanel`, `#logPanel`, `#chatPanel` is shown (the panels get ids where they lack them).
- The suspect's phone hides the chat tab until a message addressed to him arrives (`body.is-mrx:not(.has-chat) #tabChat { display: none }`, answer 4).

### The map viewport

- Markup: `.map-panel > #mapViewport (overflow hidden, touch-action none) > #mapStage`. On desktop and TV the viewport is a plain block and the stage has no transform (`body:not(.phone) #mapStage { transform: none }`).
- `fitStops(stops, viewW, viewH, stageW, stageH, pad)` (pure, tested under node): takes stop grid coordinates, returns `{scale, x, y}` such that the bounding box of the stops plus `pad` (in stage px at scale 1, enough for a 40 px ring) fits the viewport, scale clamped to `[fitWhole, 4]`; a single stop (waiting) uses a fixed scale `2.2` centred on it.
- `applyView(v)` sets `transform: translate(x px, y px) scale(s)` on the stage and `--inv: 1/s` so screen-size things stay tappable: `body.phone .dest { width: calc(40px * var(--inv)); height: same }`, `body.phone .marker { width: calc(30px * var(--inv)) }`, picker and ring borders likewise.
- `your_turn` on a phone: switch to the move tab, `fitStops([me, ...destinations])`, `navigator.vibrate(200)` when available; `waiting`: `fitStops([me])` unless the user has panned the move view since the last turn change (then leave it).
- Map tab: on open, fit the whole board; pointer-event pan (one pointer), pinch (two pointers, scale about the midpoint), double-tap to refit, all on `#mapViewport`; a pan or pinch on the move tab is allowed too (the user may look around) and does not fire moves (a tap is a pointerdown/up pair under 10 px of travel).
- The rings' `onclick` and the picker work unchanged; on phones the picker's buttons are at least 44 px tall.

### The tabs' contents

- **tickets**: the existing `#ledger`; `body.phone .ledger` uses the `many` sizing from four players up; own column shaded as today.
- **log**: `body.phone .tray { display: grid; grid-template-columns: 1fr 1fr; grid-auto-flow: column; grid-template-rows: repeat(12, 1fr) }`, each `.mrx-move` row `number · ticket chip · stop`, reveal rows outlined as today. Twelve rows × two columns = 24 rounds; with more rounds the grid gains rows (`repeat(ceil(n/2), 1fr)`), set from `gameOptions.rounds`.
- **chat**: `#chatPanel` fills the tab, log scrolls, form pinned above the tab bar; while the chat input is focused the tab bar hides (`body.typing-chat #tabBar { display: none }`, toggled on focus/blur). Unread: `appendChat` increments `unread` when `body.phone` and the active tab is not chat; opening chat zeroes it and scrolls to the bottom; the badge shows the count or hides at zero.
- **move / map**: the same `.map-panel`; the active tab decides whether rings are drawn (`renderDestinations` draws nothing on the map tab) and which fit applies.

### Suspect countdown

- `movesUntilReveal(logLength, revealMoves)` (pure, tested) per answer 3. The banner hint on the suspect's phone reads the theme string `reveal_in` ("{n} moves until you're revealed" / Psych "{n} moves until the sbpd sees you"), or `reveal_now` ("this move you're on the board" / "this move the sbpd sees you"), replacing the desktop hover hint. Desktop keeps its hint.

### Install

- `static/manifest.webmanifest`: name from the base theme ("Scotland Yard"), `display: standalone`, `start_url: /`, `background_color`/`theme_color` the ink colour, icons `static/images/icon-192.png`, `icon-512.png` (generated once by a script in `tools/`, a mustard disc with a dark "X" on ink; the Psych skin is the page, not the icon).
- Template `<head>`: `<link rel="manifest">`, `<meta name="theme-color">`, `apple-mobile-web-app-capable`, `apple-mobile-web-app-status-bar-style` (`black-translucent`), `apple-mobile-web-app-title` (theme title), `<link rel="apple-touch-icon">`, viewport `viewport-fit=cover`.
- The nudge text is the theme string `install_nudge` ("Add this page to your Home Screen for a full-screen game"), with a dismiss ×.

### Addresses

- `share_urls()` lists the `.local` URL **first** when mDNS answers (today it is second), so QR codes and the nudge point at the name; the numeric URL stays as the fallback line.
- README: a "### Phones" section: install steps for iPhone (Share → Add to Home Screen) and Android (⋮ → Add to Home screen), why the `.local` name is preferred, and "reserve the Mac's IP address in the router's DHCP settings so the numeric address never changes either".

### Strings (both themes)

`tab_move`, `tab_map`, `tab_tickets`, `tab_log`, `tab_chat`, `reveal_in`, `reveal_now`, `install_nudge`, `install_nudge_local` ("Open {url} on this phone first, then add it to your Home Screen"), `host_menu` ("Host"), `game_over_phone_hint` ("Open the host menu to start a new game").

### Tests

- Node (pure functions extracted from the inline script): `fitStops` (taxi-only neighbourhood zooms tighter than a tube spread; the single-stop case; clamping), `movesUntilReveal` (before, on, after the last reveal), the unread counter helper.
- Template: tab bar markup with five `data-tab` buttons and the host button/sheet; manifest and meta tags present; `phone.css` linked; the answer-2 media query string in the script; `vibrate` guarded by `'vibrate' in navigator`.
- Theme: the eleven strings in both themes.
- `share_urls`: `.local` first when mDNS works.
- Visual: headless Chrome at 390 × 844, `body.phone` forced by viewport: lobby, move tab on your turn (rings visible and ≥ 40 px), waiting, map, tickets, log, chat.

## Left to the builder

Icon glyphs for the tabs; exact paddings; the pinch implementation details; whether the waiting view keeps the previous fit or recentres (spec: recentre unless the user panned); landscape behaviour beyond "usable".
