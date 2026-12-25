# Phone Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Below phone width the game becomes five bottom tabs (move, map, tickets, log, chat) over a compact banner, the move tab is the real board zoomed to every reachable stop with 40 px rings, and the page installs to the home screen.

**Architecture:** A `body.phone` class set from a media query scopes `static/css/phone.css`. The map stage gets a viewport wrapper and a transform computed by a pure `fitStops()`; pan and pinch are pointer-event handlers on the wrapper. A `#tabBar` picks which existing panel is visible via `body[data-tab]`. A host sheet collects the host's controls. The server only reorders `share_urls`. Manifest, icons and meta tags make the page installable.

**Tech Stack:** Flask/Jinja, inline JS, CSS (`dvh`, `env(safe-area-inset-*)`, transforms), Pillow for the icons (venv), unittest + node.

**Spec:** docs/superpowers/specs/2026-12-24-phone-layout-design.md

## Global Constraints

- Desktop and TV are unchanged: every phone rule is under `body.phone`; the stage has no transform outside it.
- Nothing moves on a single tap: rings still open the picker.
- Every new word is a theme string present in both themes; no `text-transform: uppercase` or role words in CSS.

## Review Focus

1. Rotating a phone to landscape keeps the tab layout (the media query's second clause). Test in Task 2 (the exact query string).
2. A pinch on the move tab followed by `your_turn`: the view refits to the reachable stops. A pan while waiting is kept until the turn changes. Task 3 tests `fitStops`; behaviour checked visually.
3. The suspect's countdown at the boundary: with reveal 3 and two moves made, "this move you're on the board"; with one move made, "1 move until you're revealed"; none left → blank. Test in Task 4.
4. The chat badge never counts the suspect's own visions or system lines twice, and zeroes when the chat tab opens. Test in Task 4 (pure counter).
5. The host's phone after a kick: the host sheet's player list drops the removed player and the ledger `out` tag still shows. Visual in Task 5.

---

### Task 1: Addresses, install, strings

**Files:**
- Modify: `app.py` (`share_urls` order), `tests/test_share_urls.py`
- Create: `static/manifest.webmanifest`, `tools/make_icons.py`, `static/images/icon-192.png`, `static/images/icon-512.png`
- Modify: `templates/index.html` `<head>` (manifest link, theme-color, apple meta, apple-touch-icon, `viewport-fit=cover`), `themes/*.json` (the eleven strings), `README.md` ("### Phones"), `tests/test_theme.py`, `tests/test_template_js.py`

**Interfaces:**
- Produces: `share_urls()` with the `.local` URL first when mDNS works; `THEME.strings` carrying `tab_move, tab_map, tab_tickets, tab_log, tab_chat, reveal_in, reveal_now, install_nudge, install_nudge_local, host_menu, game_over_phone_hint`.

- [ ] **Step 1: Failing tests.** `test_share_urls`: `share_urls(port=5000, ip='192.168.1.20', hostname='gamebox', mdns=True) == ['http://gamebox.local:5000', 'http://192.168.1.20:5000']` (update the existing order assertions). `test_theme`: the eleven strings in both themes. `test_template_js`: `rel="manifest"`, `apple-mobile-web-app-capable`, `viewport-fit=cover`, `apple-touch-icon` in the template; the two icon files exist and the manifest parses as JSON with `display == 'standalone'`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**; `tools/make_icons.py` draws a mustard disc with a dark X on ink at 192 and 512 (Pillow) and is run once.
- [ ] **Step 4: Suite** → OK.
- [ ] **Step 5: Commit** `feat: installable page; .local address first; phone strings`.

### Task 2: Phone mode, tab bar, host sheet, lobby

**Files:**
- Modify: `templates/index.html` (`#tabBar`, `#hostBtn`, `#hostSheet`, `#installNudge`, panel ids `#ledgerPanel` `#logPanel`, `phoneMode()` with the media query, `setTab(name)`, `renderHostSheet()`, nudge logic), `static/css/phone.css` (new, linked last), `tests/test_template_js.py`

**Interfaces:**
- Produces: `const PHONE_QUERY = '(max-width: 700px), ((max-height: 500px) and (pointer: coarse))'`; `body.phone`; `body[data-tab]` ∈ move|map|tickets|log|chat (default move); `setTab(name)`; `activeTab()`; `renderHostSheet()` called from `renderLobby`, `showHostTools` and `buildLedger`.

- [ ] **Step 1: Failing tests.** Template: `PHONE_QUERY` literal; five `data-tab` buttons with ids `tabMove`…`tabChat`; `#hostSheet` and `#hostBtn`; `setTab(` sets `document.body.dataset.tab`; `phone.css` linked; `#installNudge` present; `install_nudge_local` used in the nudge function.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** markup, JS, and phone.css: compact fixed banner, fixed tab bar with safe-area padding, main area `100dvh` minus both, one panel visible per tab, lobby single column with a small share block for the host, host sheet styling, nudge bar; `body.phone .moves { display: none }`; the suspect's hover-hide disabled on phones.
- [ ] **Step 4: Suite** → OK.
- [ ] **Step 5: Commit** `feat: phone mode: bottom tabs, host sheet, install nudge`.

### Task 3: The map viewport

**Files:**
- Modify: `templates/index.html` (`#mapViewport` wrapper; `fitStops`, `applyView`, `fitWhole`, pointer handlers; `your_turn`/`waiting`/`positions` hooks; `renderDestinations` draws nothing on the map tab), `static/css/map.css` + `phone.css` (ring/marker sizes via `--inv`), `tests/test_template_js.py`

**Interfaces:**
- Produces: `fitStops(stops, view, stage, pad) -> {scale, x, y}` where `stops` is a list of `[gx, gy]` grid coords, `view = {w, h}` px, `stage = {w, h}` px at scale 1, `pad` px at scale 1; single stop → scale 2.2 centred; scale clamped to `[fitWhole(view, stage), 4]`. `applyView(v)` sets the transform and `--inv`.

- [ ] **Step 1: Failing tests (node).** `fitStops([[12, 8]], {w: 390, h: 600}, {w: 390, h: 292}, 30)` → scale 2.2 and the stop's centre at the view's centre (x, y within 0.5 px). Stops spread across the board → scale equals `fitWhole` (clamped). A tight cluster (two neighbours one grid cell apart) → scale 4 (clamped) and the cluster centred. Also `movesUntilReveal` placeholder is NOT here (Task 4).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** the wrapper, the functions, pan/pinch/double-tap, tab hooks (`setTab('map')` fits whole; `setTab('move')` refits the last move view), `your_turn` → move tab + fit + vibrate (guarded), `waiting` → fit `[me]` unless `userPanned`.
- [ ] **Step 4: Suite** → OK.
- [ ] **Step 5: Commit** `feat: the move tab zooms to every reachable stop; the map tab pans and pinches`.

### Task 4: Tabs' contents, badge, countdown

**Files:**
- Modify: `templates/index.html` (`unreadCounter`, `movesUntilReveal`, chat typing hides the bar, `has-chat` on `showChatPanel` for the suspect, suspect hint), `static/css/phone.css` (ledger, 2×12 tray, chat fill), `tests/test_template_js.py`

**Interfaces:**
- Produces: `movesUntilReveal(logLength, reveals) -> number|null` per spec answer 3; `unread` module: `noteIncoming(activeTab)` / `openChat()` / `unreadCount()`.

- [ ] **Step 1: Failing tests (node).** `movesUntilReveal(2, [3, 8]) === 0`, `(1, [3, 8]) === 1`, `(3, [3, 8]) === 4`, `(8, [3, 8]) === null`, `(0, [3]) === 2`. Unread: three incoming while on `move` → 3; `openChat()` → 0; incoming while on `chat` → stays 0.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**; `body.phone .tray` grid of two columns × `ceil(rounds/2)` rows set from `gameOptions.rounds` as a CSS variable `--tray-rows`.
- [ ] **Step 4: Suite** → OK.
- [ ] **Step 5: Commit** `feat: phone tabs: tickets, two-column log, chat with unread badge; suspect countdown`.

### Task 5: Visual check and polish

- [ ] **Step 1:** Headless Chrome at 390 × 844 (`Emulation.setDeviceMetricsOverride` mobile true) on the preview server: lobby, move on your turn, waiting, map, tickets, log, chat, suspect banner, host sheet. Look at each.
- [ ] **Step 2:** Fix what is wrong (each fix with a test where a test can hold it), suite → OK.
- [ ] **Step 3: Commit** `fix: phone layout polish after the visual check`.
