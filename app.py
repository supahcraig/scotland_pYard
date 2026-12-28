import os
import socket as net
import sys
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for
from flask_socketio import SocketIO, emit
from game import Game

app = Flask(__name__)
# A phone that locks drops its link without a word. Ping every 5 s and give
# up after 5 more, so a dead seat shows as offline in about ten seconds
# instead of the library's forty-five.
def socketio_options(env=None):
    """GAME_SOCKET_LOG=1 turns on socket.io's and engine.io's own logs,
    which say why every connection closed (ping timeout, client closed,
    failed upgrade). For chasing a flaky phone; off by default."""
    env = os.environ if env is None else env
    verbose = env.get('GAME_SOCKET_LOG', '') == '1'
    return {'ping_interval': 5, 'ping_timeout': 5, 'logger': verbose, 'engineio_logger': verbose}


socketio = SocketIO(app, **socketio_options())

game = Game()


@app.route('/')
def socket():
    return render_page(table=False)


@app.route('/tv')
def tv():
    """The TV: the same page as a spectator, with no seat and no controls."""
    return render_page(table=True)


@app.route('/table')
def table():
    """The TV's old address; a TV bookmarked before the rename still lands."""
    return redirect(url_for('tv'), code=301)


def render_page(table):
    return render_template('index.html', stops=game.stop_coords(), edges=game.edge_paths(),
                           theme=game.theme, table=table)


PORT = int(os.environ.get('PORT', 5000))

# ------------------------------------------------------------------ logging
# Everything the server prints, and everything Flask logs, also goes to a
# file so a game can be looked at afterwards. GAME_LOG picks the file;
# set it empty to write no file.
LOG_FILE = os.environ.get('GAME_LOG', 'server.log')


class _Tee:
    """A write-only stream that copies each write to several streams and
    flushes at once, so every line is on disk the moment it is printed."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for s in self.streams:
            s.write(text)
        self.flush()

    def flush(self):
        for s in self.streams:
            try:
                s.flush()
            except (OSError, ValueError):
                pass

    def isatty(self):
        return False

    def fileno(self):
        return self.streams[0].fileno()


_log_handle = None


def log_to_file(path):
    """Copy stdout and stderr to path (appending) from now on."""
    global _log_handle
    stop_logging()
    if not path:
        return
    _log_handle = open(path, 'a', encoding='utf-8')
    sys.stdout = _Tee(sys.__stdout__, _log_handle)
    sys.stderr = _Tee(sys.__stderr__, _log_handle)
    print(f'=== server started {datetime.now():%Y-%m-%d %H:%M:%S} pid {os.getpid()} ===')


def stop_logging():
    global _log_handle
    if _log_handle is not None:
        sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
        _log_handle.close()
        _log_handle = None


def lan_ip():
    """Best-effort LAN address of this machine. No packets are sent: connecting
    a UDP socket just makes the OS pick the outbound interface."""
    s = net.socket(net.AF_INET, net.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()


def _resolve_all(name):
    return [info[4][0] for info in net.getaddrinfo(name, None, net.AF_INET)]


def mdns_answers(hostname, ip, resolve=_resolve_all):
    """Does <hostname>.local actually resolve to this machine? Some managed
    Macs never advertise their Bonjour name (or a security agent swallows
    the replies), and a QR code for a name nobody can resolve just spins."""
    try:
        return ip in resolve(f'{hostname}.local')
    except OSError:
        return False


_MDNS_CACHE = {}


def mdns_works(hostname, ip):
    """mdns_answers, probed once per hostname/ip: a failed lookup can take
    seconds and the lobby payload is built on every connect."""
    key = (hostname, ip)
    if key not in _MDNS_CACHE:
        _MDNS_CACHE[key] = mdns_answers(hostname, ip)
        if not _MDNS_CACHE[key]:
            print(f'{hostname}.local does not resolve to {ip}; not offering it to players')
    return _MDNS_CACHE[key]


def share_urls(port=None, ip=None, hostname=None, game_host=None, mdns=None):
    """URLs other players on the home network can use to reach this game.

    If GAME_HOST is set (for example a vanity name from the home router's
    DNS table, optionally with a port), that alone is shown. Otherwise the
    numeric LAN address, plus the machine's multicast-DNS name
    (<hostname>.local) when this machine really answers for it.
    """
    port = PORT if port is None else port
    game_host = os.environ.get('GAME_HOST', '') if game_host is None else game_host
    game_host = game_host.strip()
    if game_host:
        if ':' not in game_host and port != 80:     # http's own port needs no mention
            game_host = f'{game_host}:{port}'
        return [f'http://{game_host}']

    ip = ip or lan_ip()
    hostname = (hostname or net.gethostname()).split('.')[0]
    urls = [f'http://{ip}:{port}']
    if mdns is None:
        mdns = mdns_works(hostname, ip)
    if mdns:
        # the name first: it survives a changed IP, so QR codes and
        # home-screen icons made from it keep working
        urls.insert(0, f'http://{hostname}.local:{port}')
    return urls


def client_ip():
    """The joiner's address as the lobby shows it: the first hop of
    X-Forwarded-For when a proxy is in front, else the socket's peer."""
    forwarded = request.headers.get('X-Forwarded-For', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.remote_addr or ''


def lobby_payload():
    ok, reason = game.can_start()
    return {'lobby': game.lobby_state(),
            'host_sid': game.host_sid,
            'host_offline_since': game.host_offline_since(),
            'all_offline_since': game.all_offline_since(),
            'started': game.started,
            'finished': game.finished,
            'can_start': ok,
            'reason': reason,
            'ready': list(game.ready_summary()),
            'lobby_chat': game.lobby_chat,
            'options': game.options,
            'theme': game.theme,
            'share_urls': share_urls()}


def broadcast_lobby():
    emit('lobby_updated', lobby_payload(), broadcast=True)


CHAT_MAX = 280

# How long a seat may be offline before the chat says so. A page refresh
# reconnects in a second; a phone that locked for a moment, well inside a
# minute. Only a real absence is announced.
OFFLINE_GRACE = 60.0

# How long the host must be gone before someone else may take the controls.
HOST_GRACE = 60.0


def system_line(entry, text):
    """Narrate something about a seated player: to the lobby chat before the
    start, to every player's game chat after it (Mr X included). Uses
    socketio.emit so it also works from a background task."""
    if game.started:
        msg = game.add_game_system_line(entry['name'], entry['color'], text)
        for p in game.chat_recipients(msg):
            socketio.emit('chat', msg, room=p.sid)
    else:
        socketio.emit('lobby_chat', game.add_system_chat(entry['name'], entry['color'], text))


def announce_offline_if_still(token, sid):
    """The grace timer firing. It speaks only for the disconnect that started
    it: a rejoin gives the seat a new sid, so a timer left over from an
    earlier refresh can never announce a later one."""
    e = game.entry_for_token(token)
    if (e and e['sid'] == sid and not e['online']
            and not e.get('offline_announced')):
        e['offline_announced'] = True
        system_line(e, 'went offline')


def _delayed_offline(token, sid):
    socketio.sleep(OFFLINE_GRACE)
    announce_offline_if_still(token, sid)


def reject(reason):
    emit('action_rejected', {'reason': reason}, room=request.sid)


def theme_string(key, **fmt):
    return game.theme['strings'][key].format(**fmt)


def is_host():
    return request.sid == game.host_sid


@socketio.on('connect')
def handle_connect(auth=None):
    print(f'client connected with session id {request.sid}')
    emit('lobby_updated', lobby_payload(), room=request.sid)


@socketio.on('disconnect')
def handle_disconnect():
    print(f'client disconnected: {request.sid}')
    # A departing player keeps their seat so a refresh can reclaim it. In the
    # lobby they show as offline and are dropped if the host starts without
    # them; mid-game their Player stays and the game waits for them.
    entry = game._lobby_entry(request.sid)
    if not entry:
        return
    game.set_online(request.sid, False)
    broadcast_lobby()
    if game.started:
        send_positions()        # the banner may now be waiting on this player
    if OFFLINE_GRACE <= 0:
        announce_offline_if_still(entry['token'], request.sid)
    else:
        socketio.start_background_task(_delayed_offline, entry['token'], request.sid)


def seat_moved(entry, old_sid):
    """A seat has just been taken over by this socket: tell the old device,
    welcome the new one, and put it back into the game if there is one."""
    emit('rejoin_failed', {'reason': theme_string('seat_moved')}, room=old_sid)
    emit('you_joined', {'sid': request.sid, 'is_host': is_host(), 'token': entry['token']}, room=request.sid)
    broadcast_lobby()
    system_line(entry, theme_string('back_new_phone'))
    if game.started:
        send_game_state(game.player_for_sid(request.sid))
        send_positions()


def try_reclaim(name):
    """Treat a join under the name of an offline seat as a reclaim. Returns
    True if the request was dealt with (reclaimed or refused), False if the
    name is nobody's and the ordinary join path should run."""
    existing = game._lobby_entry_by_name(name)
    if existing is None:
        return False
    entry, result = game.reclaim(name, request.sid, ip=client_ip())
    if entry is None:
        reject(theme_string('seat_taken', name=name))
    else:
        seat_moved(entry, result)
    return True


@socketio.on('reclaim')
def handle_reclaim(data):
    name = str((data or {}).get('name', '')).strip()
    if not try_reclaim(name):
        reject(f'{name} has no seat in this game')


@socketio.on('join_lobby')
def handle_join_lobby(data):
    if try_reclaim(str(data.get('name', '')).strip()):
        return
    if game.started:
        reject('The game has already started')
        return

    entry = game.add_to_lobby(data['name'], request.sid, data['color'], ip=client_ip())
    if entry is None:
        reject(f"{data['name']} is taken or not on the list")
        return
    emit('you_joined', {'sid': request.sid, 'is_host': is_host(), 'token': entry['token']}, room=request.sid)
    broadcast_lobby()
    system_line(entry, 'joined the lobby')
    if entry['color'] != data['color'].lower():
        emit('color_adjusted', {'color': entry['color']}, room=request.sid)


@socketio.on('link_check')
def handle_link_check(_=None):
    """A page that just woke asks whether its link is still good. The ack
    is the answer; no ack within a second and the page reconnects."""
    return True


@socketio.on('rejoin')
def handle_rejoin(data):
    """A page that refreshed presents its token to get its seat back."""
    token = (data or {}).get('token')
    entry = game.rebind(token, request.sid, ip=client_ip())
    if entry is None:
        why = game.retired_reason(token)        # moved to another phone, or removed by the host
        emit('rejoin_failed', {'reason': theme_string(why) if why else ''}, room=request.sid)
        return

    print(f"{entry['name']} reconnected as {request.sid}")
    emit('you_joined', {'sid': request.sid, 'is_host': is_host(), 'token': entry['token']}, room=request.sid)
    broadcast_lobby()
    if entry.pop('offline_announced', None):
        system_line(entry, 'is back')

    if game.started:
        send_game_state(game.player_for_sid(request.sid))
        send_positions()        # everyone else stops waiting on them


@socketio.on('watch_table')
def handle_watch_table(_=None):
    """A TV asks for the public state of a game under way: the ledger, the
    tickets, the public move log and the positions, plus the replay once the
    game is over. Nothing a seat would get (turns, chat), and no seat."""
    if not game.started:
        return
    sid = request.sid
    initialize_ticket_grid(room=sid)
    update_tickets(room=sid)
    emit('update_map', {'mrx_move_log': game.public_move_log()}, room=sid)
    send_positions(room=sid)
    if game.finished:
        emit('game_over', game.replay_payload(), room=sid)


@socketio.on('take_host')
def handle_take_host(_=None):
    ok, reason = game.take_host(request.sid, HOST_GRACE)
    if not ok:
        reject(theme_string(reason))
        return
    broadcast_lobby()


@socketio.on('hand_host')
def handle_hand_host(data):
    target = (data or {}).get('target_sid')
    ok, reason = game.hand_host(request.sid, target)
    if not ok:
        entry = game._lobby_entry(target)
        reject(theme_string(reason, name=entry['name'] if entry else ''))
        return
    broadcast_lobby()


@socketio.on('claim_mrx')
def handle_claim_mrx(data):
    if game.started:
        reject('The game has already started')
        return

    target = (data or {}).get('target_sid') or request.sid
    if target != request.sid and not is_host():
        reject(theme_string('only_host_mrx'))
        return
    if not game._lobby_entry(target):
        reject('That player is not in the lobby')
        return

    changed, renames = game.set_mrx(target)
    broadcast_lobby()
    for old, new in renames:
        e = game._lobby_entry_by_name(new)
        system_line({'name': old, 'color': e['color'] if e else ''}, f'is now {new}')
    if changed:
        system_line(game._lobby_entry(target), theme_string('is_now_mrx'))


@socketio.on('rename')
def handle_rename(data):
    """Pick another character from the theme's list, lobby only."""
    if game.started:
        reject('The game has already started')
        return
    entry = game._lobby_entry(request.sid)
    if not entry:
        reject('Join the lobby first')
        return
    old = entry['name']
    ok, reason = game.rename(request.sid, str((data or {}).get('name', '')))
    if not ok:
        reject(reason)
        return
    broadcast_lobby()
    system_line({'name': old, 'color': entry['color']}, f"is now {entry['name']}")


@socketio.on('lobby_chat')
def handle_lobby_chat(data):
    """Open chat while people gather. Anyone seated may post; everyone
    connected hears it, joined or not."""
    if game.started:
        reject('The lobby chat closes once the game starts')
        return
    if not game._lobby_entry(request.sid):
        reject('Join the lobby to chat')
        return
    text = str((data or {}).get('text', '')).strip()
    if not text:
        reject('Nothing to send')
        return
    if len(text) > CHAT_MAX:
        reject(f'Keep it under {CHAT_MAX} characters')
        return
    emit('lobby_chat', game.add_lobby_chat(request.sid, text), broadcast=True)


@socketio.on('set_theme')
def handle_set_theme(data):
    """Pick the skin from the join screen; allowed only while the lobby is empty."""
    ok, reason = game.set_theme((data or {}).get('theme'))
    if not ok:
        reject(reason)
        return
    broadcast_lobby()


@socketio.on('set_ready')
def handle_set_ready(data):
    if game.started:
        reject('The game has already started')
        return
    game.set_ready(request.sid, (data or {}).get('ready'))
    broadcast_lobby()


@socketio.on('set_options')
def handle_set_options(data):
    """The host tunes the game from the lobby; locked once play starts."""
    if not is_host():
        reject('Only the host can change the game options')
        return
    if game.started:
        reject('The game has already started')
        return
    ok, reason = game.set_options(data or {})
    if not ok:
        reject(reason)
        return
    broadcast_lobby()


@socketio.on('color_change')
def handle_color_change(data):
    # The server may nudge the colour away from someone else's; the player
    # is told when what they got differs from what they asked for.
    stored = game.set_color(request.sid, data['color'])
    p = game.player_for_sid(request.sid)
    if p:
        p.color = stored
    broadcast_lobby()
    if stored != data['color'].lower():
        emit('color_adjusted', {'color': stored}, room=request.sid)


@socketio.on('new_game')
def new_game(_=None):
    """Rematch: same lobby, fresh board. Nobody has to rejoin."""
    if not is_host():
        reject('Only the host can start a new game')
        return

    global game
    game = game.fresh_for_rematch()
    emit('new_game', broadcast=True)
    broadcast_lobby()


@socketio.on('reset_game')
def reset_game(_=None):
    if not is_host():
        reject('Only the host can reset the game')
        return

    global game
    fresh = Game()
    fresh.theme_id = game.theme_id     # the skin survives a reset; the lobby does not
    game = fresh
    emit('game_reset', broadcast=True)
    broadcast_lobby()


@socketio.on('start_over')
def start_over(_=None):
    """Anyone may clear a finished game whose every seat has been gone past
    the grace, so the next night's players are not locked out of the lobby.
    The new lobby's chat says what happened for a phone that comes back."""
    global game
    if not game.abandoned(HOST_GRACE):
        reject(theme_string('start_over_refused'))
        return

    fresh = Game()
    fresh.theme_id = game.theme_id
    fresh.add_system_chat('', '', theme_string('start_over_notice'))
    game = fresh
    emit('game_reset', broadcast=True)
    broadcast_lobby()


def initialize_board():
    print(f'Initializing board...')

    for p in game.players:
        print(f'initializing for {p.name}')
        emit('initialize', {'player': p.get_current_state()}
            , room=p.sid
        )


def initialize_ticket_grid(room=None):
    print(f'Initializing the ticket grid for all players....')

    players = [{'name': p.name, 'index': p.player_index, 'color': p.color, 'mrx': p.mrx, 'active': p.active}
               for p in game.players]

    if room is None:
        emit('initialize_ticket_grid', {'players': players}, broadcast=True)
    else:
        emit('initialize_ticket_grid', {'players': players}, room=room)


@socketio.on('start_game')
def start_game(_=None):
    if not is_host():
        reject('Only the host can start the game')
        return

    ok, reason = game.can_start()
    if not ok:
        reject(reason)
        return

    print('starting game...')

    game.create_players_from_lobby()
    game.plan_visions()
    broadcast_lobby()

    for p in game.players:
        emit('initial_player_state', {'location': p.position,
                                      'role': p.role,
                                      'player_index': p.player_index,
        }, room=p.sid)

    # this initializes the board for each player
    initialize_board()

    # this doesn't update the tickets, just the player grid itself
    initialize_ticket_grid()

    # this updates the grid with the current ticket counts
    update_tickets()

    #emit('initial_map', { }, broadcast=True)  # moved this to the initialize function on the page

    initiate_turn()


def blocked_for(p):
    """Stops p may not move onto: every detective's stop except p's own.
    Mr X would be handing himself in, and two detectives can't share a stop."""
    return [x.position for x in game.players if not x.mrx and x.position != p.position]


def positions_payload():
    """Where everyone the public may see is standing. Mr X appears only on
    his reveal turns; otherwise he learns his own spot from his turn event."""
    players = [{'name': p.name, 'color': p.color, 'position': p.position,
                'mrx': p.mrx, 'player_index': p.player_index, 'active': p.active}
               for p in game.players if not p.mrx or p.visible_location]
    return {'players': players,
            'current': game.current_turn_index,
            'round': game.round_number,
            'waiting_for': game.waiting_for()}


def send_positions(room=None):
    if room is None:
        emit('positions', positions_payload(), broadcast=True)
    else:
        emit('positions', positions_payload(), room=room)


def send_turn_state(p):
    """Tell one player whose turn it is and what they can do. Used at the
    top of every turn and again when a player reconnects mid-turn."""
    available_moves = p.potential_destinations(game.G, blocked=blocked_for(p))
    common = {'potentialMovesList': available_moves,
              'position': p.position,
              'current': game.current_turn_index,
              'round': game.round_number}
    if p.my_turn:
        emit('your_turn', common, room=p.sid)
    else:
        emit('waiting', dict(common, waiting_on=game.players[game.current_turn_index].name),
             room=p.sid)


def send_game_state(p):
    """Replay everything a freshly loaded page needs to show the game as it
    stands, to this player only."""
    emit('initial_player_state', {'location': p.position,
                                  'role': p.role,
                                  'player_index': p.player_index}, room=p.sid)
    emit('initialize', {'player': p.get_current_state()}, room=p.sid)
    initialize_ticket_grid(room=p.sid)
    update_tickets(room=p.sid)
    emit('update_map', {'mrx_move_log': game.public_move_log()}, room=p.sid)
    send_positions(room=p.sid)
    emit('chat_history', {'messages': game.chat_for(p)}, room=p.sid)
    if not p.mrx:
        emit('directions', {'list': game.directions}, room=p.sid)
    if game.finished:
        emit('game_over', game.replay_payload(), room=p.sid)
    else:
        send_turn_state(p)


def initiate_turn():
    print('initiating turn...')

    # A round begins whenever Mr X's turn comes up; Shawn may have a vision.
    # Checked before the skip branch so a skipped Mr X still counts.
    if game.current_turn_index == 0:
        vision = game.begin_round()
        if vision:
            for r in game.chat_recipients(vision):
                emit('chat', vision, room=r.sid)

    emit('update_map', {'mrx_move_log': game.public_move_log()}, broadcast=True)
    send_positions()

    current = game.players[game.current_turn_index]
    if not current.potential_destinations(game.G, blocked=blocked_for(current)):
        if current.mrx:
            # Ravensburger: a Mr X who cannot move is caught. The game ends
            # and the board reveals him, so saying where gives nothing away.
            print(f'{current.name} is boxed in at {current.position}: the detectives win')
            end_game(theme_string('win_boxed_in', stop=current.position))
            return
        print(f'No moves available for {current.name}, skipping their turn')
        game.record_skip(current)
        # watch out, this is recursive
        game.increment_turn()
        initiate_turn()
        return

    for p in game.players:
        if p.active:                      # a removed seat has no device to tell
            send_turn_state(p)


def host_name():
    e = game._host_entry()
    return e['name'] if e else ''


@socketio.on('host_skip')
def handle_host_skip(_=None):
    """The host passes over the player to move. The game never does this on
    its own; a person decides the room has waited long enough."""
    if not is_host():
        reject(theme_string('only_host'))
        return
    if not game.started or game.finished:
        reject('There is no turn to skip')
        return
    skipped = game.skip_current()
    entry = game.entry_for_token(skipped.token) or {'name': skipped.name, 'color': skipped.color}
    system_line(entry, theme_string('skipped_by_host', host=host_name()))
    initiate_turn()


@socketio.on('host_kick')
def handle_host_kick(data):
    """The host removes a player. Before the start the seat just goes; in
    the game the piece freezes where it stands and the seat can't be
    reclaimed. Removing Mr X, or the last detective, ends the game."""
    if not is_host():
        reject(theme_string('only_host'))
        return
    if game.finished:
        reject('The game is over')
        return
    data = data or {}
    text = theme_string('kicked_by_host', host=host_name())

    if not game.started:
        sid = data.get('sid')
        if sid == request.sid:
            reject(theme_string('cannot_kick_self'))
            return
        entry = game.kick_lobby(sid)
        if entry is None:
            reject(theme_string('not_seated'))
            return
        emit('rejoin_failed', {'reason': theme_string('removed_notice')}, room=sid)
        broadcast_lobby()
        system_line(entry, text)
        return

    idx = data.get('player_index')
    if not isinstance(idx, int) or not 0 <= idx < len(game.players) or not game.players[idx].active:
        reject(theme_string('not_seated'))
        return
    p = game.players[idx]
    if p.sid == request.sid:
        reject(theme_string('cannot_kick_self'))
        return
    was_current = idx == game.current_turn_index
    old_sid = p.sid
    outcome = game.kick(idx)
    emit('rejoin_failed', {'reason': theme_string('removed_notice')}, room=old_sid)
    broadcast_lobby()
    system_line({'name': p.name, 'color': p.color}, text)
    if outcome == 'mrx':
        end_game(theme_string('win_kicked_mrx', name=p.name))
        return
    if outcome == 'no_detectives':
        end_game(theme_string('win_no_detectives'))
        return
    initialize_ticket_grid()
    update_tickets()
    if was_current:
        initiate_turn()
    else:
        send_positions()


@socketio.on('player_move')
def handle_move(move):
    print('player move requested:', move['destination'], move['mode'])

    if game.finished:
        emit('move_rejected', {'reason': 'The game is over.'}, room=request.sid)
        return

    current_player = game.players[game.current_turn_index]

    # Only the player whose turn it is may move, and only to a legal destination.
    # Anything else (stale button, double click, second tab) is rejected without
    # advancing the turn.
    if request.sid != current_player.sid:
        print(f'move rejected: not the turn of session {request.sid}')
        emit('move_rejected', {'reason': f"It is {current_player.name}'s turn, not yours."}, room=request.sid)
        return

    if move['destination'] in blocked_for(current_player):
        emit('move_rejected', {'reason': theme_string('occupied', stop=move['destination'])}, room=request.sid)
        return

    if not game.move_player(game.current_turn_index, move['destination'], move['mode']):
        emit('move_rejected', {'reason': f"You can't reach stop {move['destination']} via {move['mode']}."}, room=request.sid)
        return

    # send the updated ticket inventory to the page
    update_tickets()
    if game.drop_directions_for(current_player):
        send_directions()

    # fire the event to tell the page to reload the new image
    emit('update_map', {'mrx_move_log': game.public_move_log()}, broadcast=True)

    # check for win: the game stays up so everyone can watch the replay
    # until the host starts a new game
    if game.check_for_win():
        end_game(theme_string('win_caught'))
        return
    if game.round_number >= game.options['rounds']:
        end_game(theme_string('win_escaped'))
        return

    game.increment_turn()

    # this will end up being massively recursive, which isn't what we want
    initiate_turn()


def update_tickets(room=None):
    ticket_inventory = [{'name': t.name, 'player_index': t.player_index, 'tickets': t.tickets}
                        for t in game.players]

    if room is None:
        emit('update_tickets', {'ticket_inventory': ticket_inventory}, broadcast=True)
    else:
        emit('update_tickets', {'ticket_inventory': ticket_inventory}, room=room)


def end_game(message):
    print(f'game over: {message}')
    game.finish(message)
    send_positions()
    emit('game_over', game.replay_payload(), broadcast=True)


@socketio.on('chat')
def handle_chat(data):
    """A detective talks to the other detectives, and to Mr X only if they
    tick the box for this message. Mr X may talk back; his words always
    reach everyone."""
    p = game.player_for_sid(request.sid)
    if not game.started or p is None or not p.active:
        reject('The chat opens once the game starts')
        return
    text = str((data or {}).get('text', '')).strip()
    if not text:
        reject('Nothing to send')
        return
    if len(text) > CHAT_MAX:
        reject(f'Keep it under {CHAT_MAX} characters')
        return
    msg = game.add_chat(p, text, True if p.mrx else (data or {}).get('to_mrx', False))
    for r in game.chat_recipients(msg):
        emit('chat', msg, room=r.sid)


def send_directions():
    """Every active detective sees the same arrows; the suspect sees none."""
    for p in game.detectives():
        emit('directions', {'list': game.directions}, room=p.sid)


@socketio.on('direct')
def handle_direct(data):
    """A detective points a detective at a stop. The arrow goes to every
    detective's board, a line to their chat, and nothing to Mr X."""
    p = game.player_for_sid(request.sid)
    if not game.started or game.finished or p is None or not p.active:
        reject('There is no game to direct in')
        return
    if p.mrx:
        reject(theme_string('mrx_no_direct'))
        return
    data = data or {}
    d = game.add_direction(p, data.get('target_index'), data.get('stop'))
    if d is None:
        reject('That is not a detective, or not a stop')
        return
    target = game.players[d['to']]
    msg = game.add_detective_line(p.name, p.color, theme_string('direction_line', target=target.name, stop=d['stop']))
    for r in game.chat_recipients(msg):
        emit('chat', msg, room=r.sid)
    send_directions()


@socketio.on('cancel_direction')
def handle_cancel_direction(data):
    p = game.player_for_sid(request.sid)
    if p is None or not game.cancel_direction(p, (data or {}).get('id')):
        reject('Only whoever placed a direction can cancel it')
        return
    send_directions()


@socketio.on('typing')
def handle_typing(data):
    """Somebody is mid-sentence. Relayed to whoever would read the message
    and nobody else: Mr X never learns that the detectives are plotting."""
    chat = (data or {}).get('chat')
    if chat == 'lobby':
        entry = game._lobby_entry(request.sid)
        if game.started or not entry:
            return
        emit('typing', {'name': entry['name'], 'color': entry['color'], 'chat': 'lobby'},
             broadcast=True, include_self=False)
    elif chat == 'game':
        p = game.player_for_sid(request.sid)
        if not game.started or p is None or not p.active:
            return
        for r in game.typing_recipients(p):
            emit('typing', {'name': p.name, 'color': p.color, 'chat': 'game'}, room=r.sid)



def server_options(env=None):
    """How to run the server. GAME_DEBUG=1 turns on Werkzeug's reloader and
    its remote debugger, for development on a laptop. Off (the default) the
    debugger is unreachable and Flask-SocketIO is told it may run Werkzeug
    without a terminal attached, which is how systemd starts it."""
    env = os.environ if env is None else env
    debug = env.get('GAME_DEBUG', '') == '1'
    return {'debug': debug, 'allow_unsafe_werkzeug': not debug}


if __name__ == '__main__':
    log_to_file(LOG_FILE)
    socketio.run(app, host='0.0.0.0', port=PORT, **server_options())
