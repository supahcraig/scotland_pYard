import colorsys
import csv
import json
import os
import secrets
import time
import networkx as nx
import random
from player import Detective, MrX


DEFAULT_OPTIONS = {
    # detectives' black (incognito/ferry) tickets are an option too, off by default
    'detective_tickets': {'taxi': 10, 'bus': 8, 'underground': 4, 'incognito': 0},
    'mrx_tickets': {'taxi': 25, 'bus': 25, 'underground': 25, 'incognito': 2},
    # Mr X's move numbers (1-based, as the travel log shows them) on which he is revealed
    'reveal_moves': [3, 8, 13, 18, 24],
    'rounds': 24,
    'unlimited_detective_tickets': False,
}
MAX_TICKETS = 99
LOBBY_CHAT_KEEP = 100
MAX_ROUNDS = 99


def copy_options(options):
    return {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
            for k, v in options.items()}


# ----------------------------------------------------------------- themes
# Every setting word (title, role names, transport names, chat labels, win
# lines) comes from a theme file in themes/. Scotland Yard is the base; any
# key another theme leaves out falls back to it. A fresh game opens in the
# default theme; the host can switch while the lobby is empty.
THEME_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'themes')
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')
BASE_THEME = 'scotland_yard'
DEFAULT_THEME = 'psych'


def _merge(base, over):
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            out[k] = _merge(base[k], v)
        else:
            out[k] = v
    return out


def _resolve_headshots(theme_id, mapping):
    """Character name -> URL for each headshot file the theme names that is
    really there under static/images/characters/<theme_id>/. A missing file
    is dropped, so the page shows the colour disc rather than a broken image."""
    folder = os.path.join(STATIC_DIR, 'images', 'characters', theme_id)
    return {name: f'/static/images/characters/{theme_id}/{fn}'
            for name, fn in (mapping or {}).items()
            if os.path.isfile(os.path.join(folder, fn))}


def read_theme_parts(folder):
    """A theme kept as a folder: every *.json inside is one part (the skin
    and strings, the cast, the visions...) and they are merged into one
    theme. A key given twice is a mistake, not an override."""
    theme = {}
    for fn in sorted(os.listdir(folder)):
        if not fn.endswith('.json'):
            continue
        with open(os.path.join(folder, fn)) as f:
            part = json.load(f)
        twice = set(part) & set(theme)
        if twice:
            raise ValueError(f'{folder}/{fn} repeats {sorted(twice)}')
        theme.update(part)
    return theme


def load_themes(extra=None):
    raw = {}
    for fn in sorted(os.listdir(THEME_DIR)):
        path = os.path.join(THEME_DIR, fn)
        if fn.endswith('.json'):
            with open(path) as f:
                t = json.load(f)
        elif os.path.isdir(path) and not fn.startswith('.'):
            t = read_theme_parts(path)
            t.setdefault('id', fn)
        else:
            continue
        raw[t['id']] = t
    raw.update(extra or {})
    base = raw[BASE_THEME]
    themes = {tid: (_merge(base, t) if tid != BASE_THEME else dict(t)) for tid, t in raw.items()}
    for tid, t in themes.items():
        # faces are never inherited: a theme shows only its own characters
        t['headshots'] = _resolve_headshots(tid, raw[tid].get('headshots'))
    return themes


THEMES = load_themes()


# ---------------------------------------------------------------- colours
# Two players must never look alike on the map. Colours are compared with
# the CIE76 colour difference (delta E) in CIE Lab, the same measure the
# page uses for the reveal X; under TOO_CLOSE they read as the same colour.
TOO_CLOSE = 45.0


def _rgb(hex_color):
    h = hex_color.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(r, g, b):
    return '#%02x%02x%02x' % tuple(max(0, min(255, round(v * 255))) for v in (r, g, b))


def _lab(hex_color):
    def lin(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in _rgb(hex_color))
    x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047
    y = (r * 0.2126 + g * 0.7152 + b * 0.0722)
    z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883

    def f(v):
        return v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116
    x, y, z = f(x), f(y), f(z)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def color_distance(a, b):
    l1, a1, b1 = _lab(a)
    l2, a2, b2 = _lab(b)
    return ((l1 - l2) ** 2 + (a1 - a2) ** 2 + (b1 - b2) ** 2) ** 0.5


def distinct_color(wanted, taken):
    """The wanted colour if it is far enough from every taken colour, else the
    first colour on a walk round the hue wheel (15 degree steps, alternating
    either side) that is. Greys have no hue to walk, so they get saturation
    first; if a whole circle fails, lightness is moved before trying again."""
    wanted = wanted.lower()
    if all(color_distance(wanted, t) >= TOO_CLOSE for t in taken):
        return wanted

    h, l, s = colorsys.rgb_to_hls(*_rgb(wanted))
    if s < 0.15:
        s = 0.6
    candidates = []
    for light in (l, 0.35, 0.65):
        for k in range(0, 13):
            for sign in ((1,) if k == 0 else (1, -1)):
                hue = (h + sign * k * 15 / 360) % 1.0
                candidates.append(_hex(*colorsys.hls_to_rgb(hue, light, s)))

    best, best_gap = wanted, -1.0
    for c in candidates:
        gap = min(color_distance(c, t) for t in taken)
        if gap >= TOO_CLOSE:
            return c
        if gap > best_gap:
            best, best_gap = c, gap
    return best


class Game:
    def __init__(self, theme_id=DEFAULT_THEME):
        self.players = []
        self.options = copy_options(DEFAULT_OPTIONS)
        self.theme_id = theme_id
        self.host_token = None      # the host is a person: the token of their seat
        self.retired = {}           # tokens no device may use again -> the theme string that says why

        # initial conditions
        self.starting_locations = [13, 26, 29, 34, 50, 53, 91, 94, 103, 112, 117, 132, 138, 141, 155, 174, 197, 198]
        random.shuffle(self.starting_locations)

        self.G = self.create_city_graph(stop_defs_file='stop_defs.csv',
                                        grid_locations_file='grid_locations.csv')

        self.current_turn_index = 0
        self.round_number = 1
        self.turn_number = 0

        self.lobby = []
        self.started = False

        # Every turn that was taken, skips included, for the end-of-game replay
        self.history = []
        self.finished = False
        self.result = ''

        # Detectives' chat. Mr X only ever sees messages flagged to_mrx.
        self.chat = []
        self.directions = []         # detectives pointing detectives at stops: {id, from, to, stop}
        self._direction_seq = 0
        # Shawn's visions: round starts (0 = the start of the game) on which
        # one lands in the detectives' chat, and how many rounds have begun
        self.vision_rounds = []
        self.round_starts = 0
        self._vision_lines = []
        # Open chat in the lobby: everyone sees everything. Kept across a rematch.
        self.lobby_chat = []

    def get_game_state(self):
        pass

    # ---------------------------------------------------------------- options
    def set_options(self, opts):
        """Replace the game options with a validated copy of opts. Returns
        (ok, reason); on failure nothing changes."""
        def whole(v, lo, hi):
            return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi

        clean = {}
        for key in ('detective_tickets', 'mrx_tickets'):
            given = opts.get(key)
            if isinstance(given, dict) and key == 'detective_tickets':
                given = {'incognito': 0, **given}      # a page that predates the option sends none
            if not isinstance(given, dict) or set(given) != set(DEFAULT_OPTIONS[key]):
                return False, f'{key} must list exactly {sorted(DEFAULT_OPTIONS[key])}'
            for mode, n in given.items():
                if not whole(n, 0, MAX_TICKETS):
                    return False, f'{mode} tickets must be a whole number from 0 to {MAX_TICKETS}'
            clean[key] = dict(given)

        rounds = opts.get('rounds')
        if not whole(rounds, 1, MAX_ROUNDS):
            return False, f'rounds must be a whole number from 1 to {MAX_ROUNDS}'
        clean['rounds'] = rounds

        reveals = opts.get('reveal_moves')
        if not isinstance(reveals, list) or not all(whole(m, 1, MAX_ROUNDS) for m in reveals):
            return False, 'reveal moves must be whole numbers'
        if any(m > rounds for m in reveals):
            return False, f'reveal moves must be within the {rounds} rounds'
        clean['reveal_moves'] = sorted(set(reveals))

        unlimited = opts.get('unlimited_detective_tickets', False)
        if not isinstance(unlimited, bool):
            return False, 'unlimited detective tickets must be on or off'
        clean['unlimited_detective_tickets'] = unlimited

        self.options = clean
        return True, ''

    def reveal_rounds(self):
        """The 0-based round indexes on which Mr X is revealed."""
        return {m - 1 for m in self.options['reveal_moves']}

    def stop_coords(self):
        """Grid position of every stop, keyed by stop number, for the page to
        place markers on the map itself."""
        return {n: list(data['coords']) for n, data in self.G.nodes(data=True)}

    def edge_paths(self):
        """The drawn route of every edge, keyed 'u-v-mode' with u < v, as
        traced off the map image by tools/trace_edges.py. The replay follows
        these instead of straight lines."""
        import json
        with open('static/edge_paths.json') as f:
            return json.load(f)

    def create_city_graph(self, stop_defs_file, grid_locations_file):
        # Create the graph (a direct clone of the Scotland Yard board game map)
        city_graph = nx.MultiGraph()

        # Create a node per entry in the grid locations file
        # append the coordinates to each node
        with open(grid_locations_file) as f:
            reader = csv.reader(f)
            next(reader)

            for row in reader:
                stop_number = int(row[0])
                x = float(row[1])
                y = float(row[2])

                city_graph.add_node(stop_number, coords=(x, y))

        # Create edges between each stop, for each valid mode between those stops
        edges_list = self.__load_edges__(stop_defs_file)

        # inject an incognito edge for each from/to combo; remove ferry edges (since these are actually incognito edges)
        final_edges_list = self.__inject_incognito_edges__(edges_list)


        for e in final_edges_list:
            city_graph.add_edge(e[0], e[1], mode=e[2])

        #with open(stop_defs_file) as f:
        #    reader = csv.reader(f)
        #    next(reader)  # skip header row

        #    for stop in reader:
        #        node1, node2, mode = int(stop[0]), int(stop[1]), stop[2].strip()
        #        city_graph.add_edge(node1, node2, mode=mode)

        return city_graph

    def __load_edges__(self, stop_defs_file):
        edges_list = []
        with open(stop_defs_file) as f:
            reader = csv.reader(f)
            next(reader)  # skip header row

            for stop in reader:
                edges_list.append((int(stop[0]), int(stop[1]), stop[2].strip()))

        return edges_list

    def __inject_incognito_edges__(self, edges_list):
        """Return the edge list with one incognito edge per connected pair.

        A black (incognito) ticket can ride any link, so every pair of stops
        joined by any mode gets exactly one incognito edge. Ferry rows exist
        only to be ridden on a black ticket, so they are replaced by that
        incognito edge rather than kept as a mode of their own. Explicit
        incognito rows in the data are folded into the same single edge.
        The data lists each link in both directions; the graph is undirected,
        so pairs are matched regardless of direction.
        """
        edge_list = []
        pairs = []
        seen = set()

        for u, v, mode in edges_list:
            key = frozenset((u, v))
            if key not in seen:
                seen.add(key)
                pairs.append((u, v))

            if mode not in ('ferry', 'incognito'):
                edge_list.append((u, v, mode))

        for u, v in pairs:
            edge_list.append((u, v, 'incognito'))

        return edge_list


    # ------------------------------------------------------------------ lobby
    # Players gather in the lobby before the game starts. Nobody is a Player
    # object yet: each entry is {name, sid, color, role} with role 'detective'
    # or 'mrx'. The first entry is the host. At start the players are built
    # from the lobby with Mr X first, so players[0] is always Mr X.

    @property
    def theme(self):
        return THEMES[self.theme_id]

    def set_theme(self, theme_id):
        """Pick the skin. Only while nobody is seated: names and labels are
        chosen under it, so it cannot change under people."""
        if theme_id not in THEMES:
            return False, f'No such theme: {theme_id}'
        if self.lobby:
            return False, 'The theme can only change while the lobby is empty'
        self.theme_id = theme_id
        return True, ''

    @property
    def host_sid(self):
        """Where the host can be reached, or None while their phone is dark.
        The controls never move on their own: see take_host and hand_host."""
        e = self._host_entry()
        return e['sid'] if e and e['online'] else None

    def _host_entry(self):
        return self.entry_for_token(self.host_token) if self.host_token else None

    def host_offline_since(self, now=None):
        """Seconds the host has been offline, or None while they are here."""
        e = self._host_entry()
        if e is None or e['online'] or 'offline_since' not in e:
            return None
        return (time.time() if now is None else now) - e['offline_since']

    def all_offline_since(self, now=None):
        """Seconds since the last seat went offline, or None while anyone is
        here (or nobody ever sat down)."""
        if not self.lobby or any(e['online'] or 'offline_since' not in e for e in self.lobby):
            return None
        return (time.time() if now is None else now) - max(e['offline_since'] for e in self.lobby)

    def abandoned(self, grace, now=None):
        """A finished game everyone has walked away from for at least grace
        seconds: anyone may clear it for the next game."""
        away = self.all_offline_since(now)
        return self.finished and away is not None and away >= grace

    def take_host(self, sid, grace, now=None):
        """A player takes the controls from a host who has been gone past the
        grace. Permanent: the old host comes back as an ordinary player."""
        if self._lobby_entry(sid) is None:
            return False, 'not_seated'
        away = self.host_offline_since(now)
        if away is None or away < grace:
            return False, 'host_still_here'
        self.host_token = self._lobby_entry(sid)['token']
        return True, ''

    def hand_host(self, from_sid, target_sid):
        """The host gives the controls to another online seat."""
        if from_sid != self.host_sid:
            return False, 'only_host'
        target = self._lobby_entry(target_sid)
        if target is None:
            return False, 'not_seated'
        if not target['online']:
            return False, 'target_offline'
        self.host_token = target['token']
        return True, ''

    def _lobby_entry(self, sid):
        return next((e for e in self.lobby if e['sid'] == sid), None)

    def _lobby_entry_by_name(self, name):
        return next((e for e in self.lobby if e['name'] == name), None)

    def add_to_lobby(self, name, sid, color, ip=None):
        # The token is the player's identity across refreshes; the sid is
        # only where they can be reached right now.
        if self.theme['names'] is not None and self.character_of(name) not in self.free_names('detective'):
            return None
        color = distinct_color(color, [e['color'] for e in self.lobby])
        entry = {'name': name, 'sid': sid, 'color': color, 'role': 'detective',
                 'token': secrets.token_urlsafe(16), 'online': True, 'ip': ip, 'ready': False}
        self.lobby.append(entry)
        if self.host_token is None:
            self.host_token = entry['token']
        print(f'{name} joined the lobby')
        return entry

    def entry_for_token(self, token):
        return next((e for e in self.lobby if e['token'] == token), None)

    def player_for_token(self, token):
        return next((p for p in self.players if p.token == token), None)

    def rebind(self, token, sid, ip=None):
        """Point the seat identified by token at a new socket. Returns the
        lobby entry, or None if the token is unknown (e.g. after a reset)."""
        entry = self.entry_for_token(token)
        if entry is None:
            return None
        entry['sid'] = sid
        entry['online'] = True
        entry.pop('offline_since', None)
        if ip:
            entry['ip'] = ip
        p = self.player_for_token(token)
        if p is not None:
            p.sid = sid
        return entry

    def reclaim(self, name, sid, ip=None):
        """Move an offline seat to a new device. The token rotates so the old
        device cannot come back into it. Returns (entry, old_sid), or
        (None, 'seat_taken') while the seat is online, (None, 'unknown') if
        there is no such seat."""
        entry = self._lobby_entry_by_name(name)
        if entry is None:
            return None, 'unknown'
        if entry['online']:
            return None, 'seat_taken'
        old_sid, old_token = entry['sid'], entry['token']
        self.retired[old_token] = 'seat_moved'
        entry['token'] = secrets.token_urlsafe(16)
        entry['sid'] = sid
        entry['online'] = True
        entry.pop('offline_announced', None)
        entry.pop('offline_since', None)        # a fresh device starts with a clean record
        if ip:
            entry['ip'] = ip
        p = self.player_for_token(old_token)
        if p is not None:
            p.sid, p.token = sid, entry['token']
        if self.host_token == old_token:
            self.host_token = entry['token']
        return entry, old_sid

    def retired_reason(self, token):
        """Why a device presenting this token gets no seat back: the key of a
        theme string, or None for a token this game never issued."""
        return self.retired.get(token)

    def set_online(self, sid, online):
        entry = self._lobby_entry(sid)
        if entry:
            entry['online'] = online
            if online:
                entry.pop('offline_since', None)
            else:
                entry.setdefault('offline_since', time.time())

    def remove_from_lobby(self, sid):
        gone = self._lobby_entry(sid)
        self.lobby = [e for e in self.lobby if e['sid'] != sid]
        if gone and gone['token'] == self.host_token:
            # the host's seat itself is gone: the first remaining seat holds the controls
            self.host_token = self.lobby[0]['token'] if self.lobby else None

    def character_of(self, name):
        """The character behind a name: an alias resolves to its character
        (Ghee Buttersnaps is Gus); any other name is its own character."""
        for character, aliases in (self.theme.get('aliases') or {}).items():
            if name in aliases:
                return character
        return name

    def _names_for(self, character):
        """Every name a character may go by: the character and its aliases."""
        return [character] + list((self.theme.get('aliases') or {}).get(character, []))

    def free_names(self, role):
        """Characters on the theme's list for this role that nobody holds,
        under whatever name. Empty in a free-entry theme."""
        names = self.theme['names']
        if names is None:
            return []
        taken = {self.character_of(e['name']) for e in self.lobby}
        return [n for n in names['detectives' if role == 'detective' else 'mrx'] if n not in taken]

    def set_mrx(self, sid):
        """Claiming Mr X is a replace, so there is never more than one.
        In a theme with character lists the new Mr X takes a villain name and
        the old one gets their detective name back. Returns (changed, renames)
        where renames is a list of (old_name, new_name)."""
        changed = False
        renames = []
        demoted = []
        promoted = None
        for e in self.lobby:
            role = 'mrx' if e['sid'] == sid else 'detective'
            if e['role'] != role:
                changed = True
                (demoted.append(e) if role == 'detective' else None)
                promoted = e if role == 'mrx' else promoted
            e['role'] = role
        if self.theme['names'] is None or not changed:
            return changed, renames
        # release first, so the names come free before they are handed out
        if promoted is not None:
            promoted['was'] = promoted['name']
            promoted['name'] = None
        for e in demoted:
            old = e['name']
            e['name'] = None
            free = self.free_names('detective')
            want = e.pop('was', None)
            new = want if self.character_of(want) in free else (free[0] if free else old)
            e['name'] = new
            if new != old:
                renames.append((old, new))
        if promoted is not None:
            old = promoted['was']
            free = self.free_names('mrx')
            promoted['name'] = free[0] if free else old
            if promoted['name'] != old:
                renames.append((old, promoted['name']))
        return changed, renames

    def rename(self, sid, name):
        """A player picks another character from the list for their role."""
        entry = self._lobby_entry(sid)
        if entry is None or self.theme['names'] is None:
            return False, 'Names cannot be changed in this theme'
        own = self.character_of(entry['name'])
        allowed = name in self._names_for(own) or self.character_of(name) in self.free_names(entry['role'])
        if not allowed:
            return False, f'{name} is taken or not on the list'
        entry['name'] = name
        return True, ''

    def set_ready(self, sid, ready):
        entry = self._lobby_entry(sid)
        if entry:
            entry['ready'] = bool(ready)

    def ready_summary(self):
        """(how many are ready, how many seats) for the host's benefit."""
        return sum(1 for e in self.lobby if e.get('ready')), len(self.lobby)

    def player_online(self, p):
        """Presence lives on the lobby entry; the Player only knows its token."""
        e = self.entry_for_token(p.token)
        return bool(e and e['online'])

    def waiting_for(self):
        """The name of the player whose move it is, if their phone is dark;
        the room reads it off the banner and goes and wakes them."""
        if not self.started or self.finished or not self.players:
            return None
        current = self.players[self.current_turn_index]
        return None if self.player_online(current) else current.name

    def set_color(self, sid, color):
        """Store the colour, nudged away from everyone else's if need be, and
        return what was stored."""
        entry = self._lobby_entry(sid)
        if not entry:
            return color
        entry['color'] = distinct_color(color, [e['color'] for e in self.lobby if e is not entry])
        return entry['color']

    def lobby_state(self):
        # Tokens are secrets: never broadcast them. host_seat marks whose seat
        # holds the controls even while that phone is dark.
        return [dict({k: v for k, v in e.items() if k != 'token'}, host_seat=(e['token'] == self.host_token))
                for e in self.lobby]

    def can_start(self):
        words = self.theme['strings']
        mrx = [e for e in self.lobby if e['role'] == 'mrx']
        if len(mrx) != 1:
            return False, words['nobody_mrx']
        if not mrx[0]['online']:
            return False, words['mrx_offline'].format(name=mrx[0]['name'])
        online_detectives = [e for e in self.lobby if e['role'] != 'mrx' and e['online']]
        if not online_detectives:
            return False, words['need_detective']
        return True, ''

    def create_players_from_lobby(self):
        # Every seat becomes a player, online or not: a phone that is asleep
        # at the start is waited for when its turn comes, never dropped.
        ordered = ([e for e in self.lobby if e['role'] == 'mrx']
                   + [e for e in self.lobby if e['role'] != 'mrx'])

        self.players = []
        for e in ordered:
            p = self.create_player(name=e['name'], sid=e['sid'], role=e['role'], token=e['token'])
            p.color = e['color']

        self.started = True
        return self.players

    def create_player(self, name, sid, role, token=None):
        # Starting locations were shuffled in __init__; hand them out in order
        # so no two players share one.
        position = self.starting_locations[len(self.players)]
        cls = MrX if role == 'mrx' else Detective
        p = cls(name=name, position=position, sid=sid)
        p.tickets.update(self.options['mrx_tickets' if role == 'mrx' else 'detective_tickets'])
        p.unlimited = role != 'mrx' and self.options['unlimited_detective_tickets']
        p.player_index = len(self.players)
        p.token = token
        p.role = 'Mr. X' if role == 'mrx' else 'Detective'
        self.players.append(p)
        print(f'{name} has joined the game as {p.role}.')
        return p

    def player_for_sid(self, sid):
        return next((p for p in self.players if p.sid == sid), None)

    def move_player(self, player_id, new_position, mode):
        p = self.players[player_id]
        frm = p.position
        moved = p.move(new_position=new_position, transportation_mode=mode, city_graph=self.G)
        if moved:
            self.record_move(p, frm, new_position, mode)
        return moved

    # ---------------------------------------------------------------- history
    def public_move_log(self):
        """The suspect's move log as everyone may see it: the mode of every
        move, but a destination only where the travel log shows one. The
        page shows entry j in reveal slot j + 1, so entry m - 2 is public for
        each reveal move m; every other stop goes out as None."""
        log = self.players[0].move_log
        # a stop becomes public only once the reveal move itself is made
        shown = {m - 2 for m in self.options['reveal_moves'] if m <= len(log)}
        return [{'destination': e['destination'] if i in shown else None, 'mode': e['mode']}
                for i, e in enumerate(log)]

    def record_move(self, p, frm, to, mode):
        self.history.append({'turn': self.turn_number, 'player_index': p.player_index,
                             'from': frm, 'to': to, 'mode': mode})

    def record_skip(self, p):
        self.history.append({'turn': self.turn_number, 'player_index': p.player_index,
                             'from': p.position, 'to': p.position, 'mode': 'skip'})

    def kick(self, player_index):
        """The host removes a player from the game. The piece stays where it
        stood (it still blocks the stop); the seat leaves the lobby so no
        device can come back into it. Returns 'mrx' if Mr X was removed,
        'no_detectives' if no active detective remains, else ''."""
        p = self.players[player_index]
        p.active = False
        p.my_turn = False
        p.sid = None                               # no event reaches the removed device again
        self.retired[p.token] = 'removed_notice'
        self.lobby = [e for e in self.lobby if e['token'] != p.token]
        if self.host_token == p.token:
            self.host_token = self.lobby[0]['token'] if self.lobby else None
        if p.mrx:
            return 'mrx'
        if not any(x.active for x in self.players if not x.mrx):
            return 'no_detectives'
        if player_index == self.current_turn_index:
            self.increment_turn()
        return ''

    def kick_lobby(self, sid):
        """Before the start: the seat simply goes, and its name and colour are free again."""
        entry = self._lobby_entry(sid)
        if entry is not None:
            self.retired[entry['token']] = 'removed_notice'
            self.remove_from_lobby(sid)
        return entry

    def skip_current(self):
        """The host passes over whoever is to move. Returns the skipped player."""
        p = self.players[self.current_turn_index]
        self.record_skip(p)
        self.increment_turn()
        return p

    # ------------------------------------------------------------------- chat
    def add_chat(self, player, text, to_mrx):
        msg = {'n': len(self.chat) + 1, 'from': player.name, 'player_index': player.player_index,
               'color': player.color, 'text': text, 'to_mrx': bool(to_mrx), 'from_mrx': bool(player.mrx)}
        self.chat.append(msg)
        return msg

    def add_detective_line(self, name, color, text):
        """A system line for the detectives only ('Dana → Sam: stop 163').
        Not marked to_mrx, so Mr X's filter never lets it through."""
        msg = {'n': len(self.chat) + 1, 'system': True, 'direction': True, 'name': name,
               'color': color, 'text': text, 'to_mrx': False}
        self.chat.append(msg)
        return msg

    # ------------------------------------------------------------- directions
    def add_direction(self, director, target_index, stop):
        """A detective points a detective (themselves included) at a stop.
        One arrow per director and target: a new one replaces the old.
        Returns the direction, or None if the suspect is on either end or
        the stop is not on the board."""
        if director.mrx or not isinstance(target_index, int) or not 0 <= target_index < len(self.players):
            return None
        target = self.players[target_index]
        if target.mrx or stop not in self.G:
            return None
        self.directions = [d for d in self.directions
                           if not (d['from'] == director.player_index and d['to'] == target_index)]
        self._direction_seq += 1
        d = {'id': self._direction_seq, 'from': director.player_index, 'to': target_index, 'stop': stop}
        self.directions.append(d)
        return d

    def cancel_direction(self, director, direction_id):
        """Only the one who pointed may take the arrow down."""
        before = len(self.directions)
        self.directions = [d for d in self.directions
                           if not (d['id'] == direction_id and d['from'] == director.player_index)]
        return len(self.directions) < before

    def drop_directions_for(self, player):
        """The directed detective moved: every arrow on them comes down."""
        before = len(self.directions)
        self.directions = [d for d in self.directions if d['to'] != player.player_index]
        return len(self.directions) < before

    def detectives(self):
        return [p for p in self.players if p.active and not p.mrx]

    def add_lobby_chat(self, sid, text):
        entry = self._lobby_entry(sid)
        msg = {'n': len(self.lobby_chat) + 1, 'from': entry['name'], 'color': entry['color'], 'text': text}
        self.lobby_chat.append(msg)
        del self.lobby_chat[:-LOBBY_CHAT_KEEP]
        return msg

    def add_game_system_line(self, name, color, text):
        """The room narrating mid-game ('went offline', 'was skipped'). Marked
        to_mrx so Mr X's filter lets it through: it is nobody's secret."""
        msg = {'n': len(self.chat) + 1, 'system': True, 'name': name, 'color': color,
               'text': text, 'to_mrx': True}
        self.chat.append(msg)
        return msg

    def add_system_chat(self, name, color, text):
        """A line the room says about a player, e.g. 'joined the lobby'."""
        msg = {'n': len(self.lobby_chat) + 1, 'system': True, 'name': name, 'color': color, 'text': text}
        self.lobby_chat.append(msg)
        del self.lobby_chat[:-LOBBY_CHAT_KEEP]
        return msg

    # ---------------------------------------------------------- visions
    def _gifted_player(self):
        """The detective the theme's visions come from, if they are playing.
        Not an option: Shawn on the case is the switch."""
        name = self.theme.get('visionary')
        if not name or not self.theme.get('visions'):
            return None
        return next((p for p in self.players if not p.mrx and p.name == name), None)

    def plan_visions(self):
        """Pick the round starts on which Shawn has a vision: three distinct
        ones, never the very first. Empty unless the theme, the option and a
        detective named Shawn all line up."""
        self.vision_rounds = []
        self._vision_lines = []
        if self._gifted_player() is None:
            return []
        candidates = list(range(1, self.options['rounds']))
        k = min(3, len(candidates))
        self.vision_rounds = sorted(random.sample(candidates, k))
        self._vision_lines = random.sample(self.theme['visions'], k)
        return list(self.vision_rounds)

    def begin_round(self):
        """Called when Mr X's turn comes up. Returns the vision message to
        send, if this round start has one, else None."""
        self.round_starts += 1
        if (self.round_starts - 1) not in self.vision_rounds or not self._vision_lines:
            return None
        shawn = self._gifted_player()
        if shawn is None:
            return None
        self.vision_rounds.remove(self.round_starts - 1)
        msg = self.add_chat(shawn, self._vision_lines.pop(), to_mrx=False)
        msg['vision'] = True
        return msg

    def chat_for(self, player):
        """The messages this player is allowed to see."""
        if player.mrx:
            return [m for m in self.chat if m['to_mrx']]
        return list(self.chat)

    def chat_recipients(self, msg):
        return [p for p in self.players if p.active and (not p.mrx or msg['to_mrx'])]

    def typing_recipients(self, player):
        """Who sees that someone is typing: the other detectives. Mr X never
        learns the detectives are plotting; his own typing shows to them."""
        return [p for p in self.players if p.active and not p.mrx and p is not player]

    def finish(self, message):
        self.finished = True
        self.result = message

    def replay_payload(self):
        """Everything the page needs to animate how the game went."""
        return {'result': self.result,
                'players': [{'name': p.name, 'color': p.color, 'mrx': p.mrx,
                             'player_index': p.player_index, 'start': p.start_position}
                            for p in self.players],
                'turns': list(self.history)}

    def fresh_for_rematch(self):
        """A new game with the same people in the lobby: seats, tokens, roles
        and colours carry over; players, turns and history start over."""
        fresh = Game()
        fresh.lobby = [dict(e, ready=False) for e in self.lobby]
        fresh.options = copy_options(self.options)
        fresh.lobby_chat = list(self.lobby_chat)
        fresh.theme_id = self.theme_id
        fresh.host_token = self.host_token
        return fresh

    def check_for_win(self):
        #print(f'checking for win on {self.round_number=}')

        # check if Mr X is in the same location as the current player
        detective_positions = [x.position for x in self.players if not x.mrx]

        if self.players[0].position in detective_positions:
            print("Mr X has been apprehended.  GAME OVER!!!!!")
            return True
        else:
            return False

    def check_for_cornered(self):
        # check to see if Mr. X as any available moves
        # todo implement the cornered function, probably better as a mr. x method
        pass

    def increment_turn(self):
        # this is just the raw turn number across all rounds
        self.turn_number += 1

        # this will roll the turn index over whenever the last player goes
        # Sets the "old" current player to NOT MY TURN
        # Then increments the turn index
        # And sets the "new" current player to MY TURN
        if not any(p.active for p in self.players):
            self.turn_number -= 1
            return
        self.players[self.current_turn_index].my_turn = False
        idx = (self.current_turn_index + 1) % len(self.players)
        # a removed player's turns pass as recorded skips, so the round
        # arithmetic below and the replay's round grouping stay aligned
        while not self.players[idx].active:
            self.record_skip(self.players[idx])
            self.turn_number += 1
            idx = (idx + 1) % len(self.players)
        self.current_turn_index = idx
        self.players[self.current_turn_index].my_turn = True


        # Round is incremented once all the players have gone, thanks to the magic of integer division
        self.round_number = self.turn_number // len(self.players)

        print(f'{self.turn_number=}')
        print(f'========================={self.round_number=}')
        print(f'{self.current_turn_index=}')

        # Mr. X visibility needs to be true during his turn, but NOT for the entire round
        self.players[0].update_visibility(round=self.round_number, turn_index=self.current_turn_index,
                                          reveal_rounds=self.reveal_rounds())


if __name__ == '__main__':
    game = Game()


