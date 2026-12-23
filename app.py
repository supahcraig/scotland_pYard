import os
import socket as net

from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit
from game import Game

app = Flask(__name__)
socketio = SocketIO(app)

game = Game()


@app.route('/')
def socket():
    return render_template('index.html', stops=game.stop_coords())


PORT = int(os.environ.get('PORT', 5000))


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


def share_urls(port=None, ip=None, hostname=None, game_host=None):
    """URLs other players on the home network can use to reach this game.

    If GAME_HOST is set (for example a vanity name from the home router's
    DNS table, optionally with a port), that alone is shown. Otherwise the
    numeric LAN address and the machine's multicast-DNS name
    (<hostname>.local), which Macs, iPhones, Windows 10+ and most Linux
    boxes resolve without any DNS server.
    """
    port = PORT if port is None else port
    game_host = os.environ.get('GAME_HOST', '') if game_host is None else game_host
    game_host = game_host.strip()
    if game_host:
        if ':' not in game_host:
            game_host = f'{game_host}:{port}'
        return [f'http://{game_host}']

    ip = ip or lan_ip()
    hostname = (hostname or net.gethostname()).split('.')[0]
    return [f'http://{ip}:{port}', f'http://{hostname}.local:{port}']


def lobby_payload():
    ok, reason = game.can_start()
    return {'lobby': game.lobby_state(),
            'host_sid': game.host_sid,
            'started': game.started,
            'can_start': ok,
            'reason': reason,
            'share_urls': share_urls()}


def broadcast_lobby():
    emit('lobby_updated', lobby_payload(), broadcast=True)


def reject(reason):
    emit('action_rejected', {'reason': reason}, room=request.sid)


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
    if not game._lobby_entry(request.sid):
        return
    game.set_online(request.sid, False)
    broadcast_lobby()


@socketio.on('join_lobby')
def handle_join_lobby(data):
    if game.started:
        reject('The game has already started')
        return

    entry = game.add_to_lobby(data['name'], request.sid, data['color'])
    emit('you_joined', {'sid': request.sid, 'is_host': is_host(), 'token': entry['token']}, room=request.sid)
    broadcast_lobby()


@socketio.on('rejoin')
def handle_rejoin(data):
    """A page that refreshed presents its token to get its seat back."""
    entry = game.rebind((data or {}).get('token'), request.sid)
    if entry is None:
        emit('rejoin_failed', {}, room=request.sid)
        return

    print(f"{entry['name']} reconnected as {request.sid}")
    emit('you_joined', {'sid': request.sid, 'is_host': is_host(), 'token': entry['token']}, room=request.sid)
    broadcast_lobby()

    if game.started:
        send_game_state(game.player_for_sid(request.sid))


@socketio.on('claim_mrx')
def handle_claim_mrx(data):
    if game.started:
        reject('The game has already started')
        return

    target = (data or {}).get('target_sid') or request.sid
    if target != request.sid and not is_host():
        reject('Only the host can assign Mr X to someone else')
        return
    if not game._lobby_entry(target):
        reject('That player is not in the lobby')
        return

    game.set_mrx(target)
    broadcast_lobby()


@socketio.on('color_change')
def handle_color_change(data):
    game.set_color(request.sid, data['color'])
    p = game.player_for_sid(request.sid)
    if p:
        p.color = data['color']
    broadcast_lobby()


@socketio.on('reset_game')
def reset_game(_=None):
    if not is_host():
        reject('Only the host can reset the game')
        return

    global game
    game = Game()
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

    players = [{'name': p.name, 'index': p.player_index, 'color': p.color, 'mrx': p.mrx}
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
                'mrx': p.mrx, 'player_index': p.player_index}
               for p in game.players if not p.mrx or p.visible_location]
    return {'players': players,
            'current': game.current_turn_index,
            'round': game.round_number}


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
    emit('update_map', {'mrx_move_log': game.players[0].move_log}, room=p.sid)
    send_positions(room=p.sid)
    send_turn_state(p)


def initiate_turn():
    print('initiating turn...')

    emit('update_map', {'mrx_move_log': game.players[0].move_log }, broadcast=True)
    send_positions()

    current = game.players[game.current_turn_index]
    if not current.potential_destinations(game.G, blocked=blocked_for(current)):
        print(f'No moves available for {current.name}, skipping their turn')
        # watch out, this is recursive
        game.increment_turn()
        initiate_turn()
        return

    for p in game.players:
        send_turn_state(p)


@socketio.on('player_move')
def handle_move(move):
    print('player move requested:', move['destination'], move['mode'])

    current_player = game.players[game.current_turn_index]

    # Only the player whose turn it is may move, and only to a legal destination.
    # Anything else (stale button, double click, second tab) is rejected without
    # advancing the turn.
    if request.sid != current_player.sid:
        print(f'move rejected: not the turn of session {request.sid}')
        emit('move_rejected', {'reason': f"It is {current_player.name}'s turn, not yours."}, room=request.sid)
        return

    if move['destination'] in blocked_for(current_player):
        emit('move_rejected', {'reason': f"Stop {move['destination']} is occupied by a detective."}, room=request.sid)
        return

    if not current_player.move(move['destination'], move['mode'], game.G):
        emit('move_rejected', {'reason': f"You can't reach stop {move['destination']} via {move['mode']}."}, room=request.sid)
        return

    # send the updated ticket inventory to the page
    update_tickets()

    # fire the event to tell the page to reload the new image
    emit('update_map', {'mrx_move_log': game.players[0].move_log }, broadcast=True)

    # check for win
    if game.round_number >= 24:
        emit('game_over', {'win_message': 'Mr. X has eluded the authorities!'}, broadcast=True)

        # todo have the app fire the end_game event
        exit(99)

    elif game.check_for_win():
        emit('game_over', {'win_message': 'Mr. X has been apprehended!'}, broadcast=True)

        # todo have the app fire the end_game event
        exit(99)

    else:
        pass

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


@socketio.on('end_game')
def handle_end_game(_):
    print('ending game')
    exit(99)


@socketio.on('message')
def handle_message(data):
    # Broadcast message to all players
    emit('message', data, broadcast=True)



if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=PORT, debug=True)
