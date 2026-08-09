import random
import threading
import time
import math
import string
from flask import Flask, request, render_template
from flask_socketio import SocketIO, emit, join_room, leave_room
from roles import *
from gamelogic import GameRoom
import role_pool

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")
#cors_allowed_origins="*" allows connections from local clients

#sid -> {'username': str, 'room_code': str or None}
connected_players = {}

anonymous_voting = True
no_kill_first_night = True
continue_after_neutral_win = True

#room_code -> {
#   'players': {sid: {'username': str, 'number': int}},
#   'started': bool,
#   'game': GameRoom(),          <- all game-logic state lives here (gamelogic.py)
#   'timer': Thread or None,
#   'timer_seconds': int,
#   'timer_token': int           <- used to safely invalidate stale timers, see start_phase_timer()
# }
game_rooms = {}

#Flask HTTP route to render web UI
@app.route('/')
def index():
    return render_template('index.html')


# ==========================================
# SMALL HELPERS
# ==========================================

def get_player_room(sid):
    info = connected_players.get(sid)
    if not info:
        return None, None
    room_code = info.get('room_code')
    room = game_rooms.get(room_code)
    if not room:
        return None, None
    return room_code, room

def find_sid_by_username(room, username):
    for sid, info in room['players'].items():
        if info['username'] == username:
            return sid
    return None

def build_roster_payload(room):
    return {
        'players': [
            {'username': info['username'], 'number': info['number']}
            for info in room['players'].values()
        ]
    }

def resolve_player_target(game, target_str):
    """Converts a player number or display name string to a valid username."""
    if not target_str:
        return None

    target_str = target_str.strip()

    if target_str.isdigit():
        target_num = int(target_str)
        for name, player in game.session.players.items():
            if getattr(player, 'number', None) == target_num:
                return name

    for name in game.session.players.keys():
        if name.lower() == target_str.lower():
            return name

    return target_str

def get_smallest_available_number(room_players):
    """Finds the lowest vacant nest index (1 through 16) for joining players."""
    used_numbers = set(p_info['number'] for p_info in room_players.values())
    for num in range(1, 17):
        if num not in used_numbers:
            return num
    return None

#8-character room code generator
def generate_room_code():
    """Generates an 8-character code with uppercase letters and numbers only."""
    characters = string.ascii_uppercase + string.digits
    while True:
        code = ''.join(random.choices(characters, k=8))
        if code not in game_rooms:
            return code

def start_phase_timer(room_code, duration_seconds, callback_func):
    room = game_rooms.get(room_code)
    if not room:
        return

    room['timer_seconds'] = duration_seconds
    room['timer_token'] = room.get('timer_token', 0) + 1
    my_token = room['timer_token']

    def countdown():
        remaining = duration_seconds
        while remaining > 0:
            time.sleep(1)
            if room.get('timer_token') != my_token:
                return  #A newer timer has replaced this one; stop quietly
            remaining -= 1
            room['timer_seconds'] = remaining
            if remaining in [30, 10, 5]:
                socketio.emit('system_message', f"Time remaining: {remaining} seconds!", room=room_code)

        if room.get('timer_token') != my_token:
            return
        socketio.start_background_task(callback_func, room_code)

    timer_thread = threading.Thread(target=countdown, daemon=True)
    room['timer'] = timer_thread
    timer_thread.start()


# ==========================================
# CONNECTION LIFECYCLE
# ==========================================

@socketio.on('connect')
def handle_connect():
    print("A player connected")

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    room_code, room = get_player_room(sid)
    username = connected_players.get(sid, {}).get('username')

    if sid in connected_players:
        del connected_players[sid]

    if room:
        if sid in room['players']:
            del room['players'][sid]

        if username:
            print(f"{username} disconnected")
            socketio.emit('system_message', f"{username} has left the game", room=room_code)
            socketio.emit('roster_update', build_roster_payload(room), room=room_code)

        #Clean up empty rooms
        if len(room['players']) == 0:
            del game_rooms[room_code]
            print(f"[SERVER CLEANUP] Room {room_code} was destroyed because all players left.")


# ==========================================
# LOBBY / ROOM MANAGEMENT
# ==========================================

#Room hosting
@socketio.on('create_room')
def handle_create_room(data):
    sid = request.sid
    username = data.get('username', 'Host').strip()

    if username.isdigit():
        emit('system_message', "Error: Username cannot be purely numbers, choose a name with letters.")
        return

    room_code = generate_room_code()
    game_rooms[room_code] = {
        'players': {sid: {'username': username, 'number': 1}},
        'started': False,
        'game': GameRoom(),
        'timer': None,
        'timer_seconds': 0,
        'timer_token': 0
    }

    join_room(room_code)
    connected_players[sid] = {'username': username, 'room_code': room_code}

    emit('room_created', {'room_code': room_code, 'username': username, 'player_number': 1})
    emit('system_message', f"Room created! Your Room Code is: {room_code}. Share it with friends.", room=room_code)
    emit('roster_update', build_roster_payload(game_rooms[room_code]), room=room_code)

#Room joining via 8-character code
@socketio.on('join_room_code')
def handle_join_room_code(data):
    sid = request.sid
    username = data.get('username', 'Player').strip()
    code = data.get('room_code', '').upper().strip()

    if username.isdigit():
        emit('system_message', "Error: Username cannot be purely numbers, choose a name with letters.")
        return

    if code not in game_rooms:
        emit('system_message', "Error: Invalid Room Code!")
        return

    if game_rooms[code]['started']:
        emit('system_message', "Error: Game in this room has already started!")
        return

    if len(game_rooms[code]['players']) >= 16:
        emit('system_message', "Error: Room is full (16/16 players)!")
        return

    #Assign player to the smallest free nest index (1-16)
    player_num = get_smallest_available_number(game_rooms[code]['players'])

    game_rooms[code]['players'][sid] = {'username': username, 'number': player_num}
    connected_players[sid] = {'username': username, 'room_code': code}
    join_room(code)

    emit('room_joined_success', {'room_code': code, 'username': username, 'player_number': player_num})
    emit('system_message', f"{username} (Player #{player_num}) has joined room {code}!", room=code)
    emit('roster_update', build_roster_payload(game_rooms[code]), room=code)

@socketio.on('player_ready')
def handle_player_ready(data):
    """Tracks and broadcasts player ready toggles in the lobby."""
    sid = request.sid
    room_code, room = get_player_room(sid)
    username = connected_players.get(sid, {}).get('username')
    is_ready = data.get('is_ready', False)

    if username and room_code:
        socketio.emit('update_ready_status', {
            'username': username,
            'is_ready': is_ready
        }, room=room_code)

        status_str = "READY" if is_ready else "UNREADY"
        socketio.emit('system_message', f"[LOBBY] {username} is now {status_str}!", room=room_code)

@socketio.on('leave_room')
def handle_leave_room():
    sid = request.sid
    room_code, room = get_player_room(sid)
    username = connected_players.get(sid, {}).get('username')

    if not room_code:
        return

    leave_room(room_code, sid=sid)
    leave_room(f"mafia_team_{room_code}", sid=sid)
    leave_room(f"dead_players_{room_code}", sid=sid)

    if sid in room['players']:
        del room['players'][sid]
    if sid in connected_players:
        del connected_players[sid]

    #Tell just this client to snap back to the landing screen
    emit('left_room')

    if username:
        socketio.emit('system_message', f"{username} has left the room.", room=room_code)
    socketio.emit('roster_update', build_roster_payload(room), room=room_code)

    if len(room['players']) == 0:
        del game_rooms[room_code]
        print(f"[SERVER CLEANUP] Room {room_code} was destroyed because all players left.")

@socketio.on('play_again')
def handle_play_again():
    sid = request.sid
    room_code, room = get_player_room(sid)
    if not room_code:
        return

    room['started'] = False
    room['game'] = GameRoom()
    room['timer_token'] = room.get('timer_token', 0) + 1

    socketio.emit('system_message', "The room has been reset for a new game! Ready up and use /start when everyone's set.", room=room_code)
    socketio.emit('game_reset', {}, room=room_code)
    socketio.emit('roster_update', build_roster_payload(room), room=room_code)


# ==========================================
# CHAT
# ==========================================

@socketio.on('send_chat')
def handle_chat(data):
    sid = request.sid
    room_code, room = get_player_room(sid)
    sender = connected_players.get(sid, {}).get('username', 'Unknown')
    message = data.get('message', '')

    if not room_code:
        return

    game = room['game']

    if game.session.phase == "Reveal":
        emit('system_message', "Chat is locked during the player reveal.")
        return

    if sender in game.session.players:
        player_obj = game.session.players[sender]

        if not player_obj.alive:
            emit('receive_chat', {'sender': f"[DEAD CHAT] {sender}", 'message': message}, room=f"dead_players_{room_code}")
            return

    if game.session.phase == "Night":
        if sender in game.session.players:
            player_obj = game.session.players[sender]
            if player_obj.alive and player_obj.role.team == "Black Birds":
                emit('receive_chat', {'sender': f"[BLACK BIRDS CHAT] {sender}", 'message': message}, room=f"mafia_team_{room_code}")
            else:
                emit('system_message', "It is nighttime. You cannot speak right now.")
    else:
        #Broadcast to everyone in THIS room only (not the whole server)
        socketio.emit('receive_chat', {'sender': sender, 'message': message}, room=room_code)


# ==========================================
# GAME START
# ==========================================

@socketio.on('start_game')
def handle_start_game():
    """Triggered by ANY connected player to distribute random roles and start Day 1."""
    sid = request.sid
    room_code, room = get_player_room(sid)

    if not room_code:
        emit('system_message', "Error: You are not in an active room.")
        return

    if room['started']:
        emit('system_message', "Error: This game has already started.")
        return

    room_players = room['players']
    num_players = len(room_players)

    #Minimum of 6 players to start
    if num_players < 6:
        emit('system_message', f"Need at least 6 players to start the session! Currently only {num_players} in room.")
        return

    room['started'] = True
    game = GameRoom()
    room['game'] = game

    available_roles = role_pool.get_balanced_roles(num_players)
    random.shuffle(available_roles)

    blackbird_roster = []  #Collected so we can send each mafia member their teammates' identities

    for idx, (player_sid, player_info) in enumerate(room_players.items()):
        p_name = player_info['username']
        assigned_role = available_roles[idx % len(available_roles)]
        p_num = player_info['number']

        game.session.add_player(p_name, assigned_role, number=p_num)

        #Notify the specific player of their identity via private channel payload
        emit('role_assignment', {'role': assigned_role.name, 'team': assigned_role.team}, room=player_sid)

        if assigned_role.team == "Black Birds":
            join_room(f"mafia_team_{room_code}", sid=player_sid)
            blackbird_roster.append({'username': p_name, 'role': assigned_role.name, 'sid': player_sid})

    #Black bird team members know each other 
    if blackbird_roster:
        teammate_payload = {
            'teammates': [{'username': m['username'], 'role': m['role']} for m in blackbird_roster]
        }
        for member in blackbird_roster:
            socketio.emit('teammate_roster', teammate_payload, room=member['sid'])

    game.initialize_lobby_roles()
    game.session.phase = "Night"
    socketio.emit('system_message', "The game has started! It is now Phase: NIGHT 1. You have 60 seconds to lock in choices.", room=room_code)

    #Max 90 seconds for night phase
    night_duration = min(60, 90)
    start_phase_timer(room_code, night_duration, auto_resolve_night)


# ==========================================
# VOTING
# ==========================================

@socketio.on('submit_day_vote')
def handle_day_vote(data):
    sid = request.sid
    room_code, room = get_player_room(sid)
    if not room_code:
        return

    game = room['game']
    voter_name = connected_players.get(sid, {}).get('username')
    raw_target = data.get('target')

    if game.session.phase != "Day":
        emit('system_message', "You can vote only in the day!")
        return
    if game.day_sub_phase != "Voting":
        emit('system_message', "No voting allowed during discussion phase.")
        return
    if not voter_name or voter_name not in game.session.players:
        return
    if not game.session.players[voter_name].alive:
        emit('system_message', "Dead players cannot vote.")
        return

    #Check if the player wants to abstain
    if raw_target and raw_target.lower() == "abstain":
        game.votes[voter_name] = "Abstain"
        emit('system_message', "You chose to abstain from voting today.")
        if anonymous_voting:
            socketio.emit('system_message', f"[VOTE] {voter_name} has voted", room=room_code)
        else:
            socketio.emit('system_message', f"[VOTE] {voter_name} has chosen to abstain!", room=room_code)
        return

    target_name = resolve_player_target(game, raw_target)

    if target_name not in game.session.players or not game.session.players[target_name].alive:
        emit('system_message', f"Invalid target: '{raw_target}'")
        return

    #Save who voted for whom
    game.votes[voter_name] = target_name

    emit('system_message', f"You voted for {target_name} to be eliminated.")

    #Route real-time notification alerts depending on your anonymity toggle setting
    if anonymous_voting:
        socketio.emit('system_message', "[VOTE] An anonymous vote has been cast!", room=room_code)
    else:
        socketio.emit('system_message', f"[VOTE] {voter_name} has cast a vote for {target_name}!", room=room_code)

@socketio.on('submit_night_action')
def handle_night_action(data):
    sid = request.sid
    room_code, room = get_player_room(sid)
    if not room_code:
        return

    game = room['game']

    if game.session.phase != "Night":
        emit('system_message', "You can only use actions at night!")
        return

    actor_name = connected_players.get(sid, {}).get('username')
    target_name = resolve_player_target(game, data.get('target'))
    stolen_target_name = resolve_player_target(game, data.get('stolen_target')) #support for Scavenger actions

    if not actor_name or actor_name not in game.session.players:
        return

    actor_obj = game.session.players[actor_name]
    target_obj = game.session.players.get(target_name)

    if not actor_obj.alive:
        emit('system_message', "You are dead and cannot execute target actions.")
        return

    if stolen_target_name:
        game.session.night_choices[actor_name] = {
            'stolen_target': stolen_target_name,
            'secondary_target': stolen_target_name
        }

    if target_obj:
        if target_name not in game.session.night_data['visitors']:
            game.session.night_data['visitors'][target_name] = []
        game.session.night_data['visitors'][target_name].append(actor_name)

        #Pass data context down directly to structural models
        success = actor_obj.role.execute_night_action(game.session, actor_obj, target_obj)
        if success:
            emit('system_message', f"Your night action on {target_name} was submitted successfully!")
        else:
            emit('system_message', f"Action choice on {target_name} failed or was blocked.")

@socketio.on('reveal_mayor')
def handle_reveal_mayor():
    sid = request.sid
    room_code, room = get_player_room(sid)
    if not room_code:
        emit('system_message', "Error: You are not in the active session.")
        return

    game = room['game']
    username = connected_players.get(sid, {}).get('username')

    if not username or username not in game.session.players:
        emit('system_message', "Error: You are not in the active session.")
        return

    player_obj = game.session.players[username]

    if not player_obj.alive:
        emit('system_message', "Dead players cannot reveal their role!")
        return

    #Check if the player's current role is Mayor (Falcon)
    if player_obj.role.name in ["Falcon", "Dove"] and hasattr(player_obj.role, 'reveal_role'):
        total_players = len(game.session.players)
        announce_msg = player_obj.role.reveal_role(total_players, username)

        if announce_msg:
            #Broadcast the public Mayor reveal to everyone in THIS room
            socketio.emit('system_message', announce_msg, room=room_code)
            socketio.emit('system_message', f"[NOTICE] {username} has revealed that they are the Falcon!", room=room_code)
        else:
            emit('system_message', "You have already revealed your role!")
    else:
        emit('system_message', "You are not the Falcon and cannot use this action!")


# ==========================================
# PHASE TRANSITIONS (run per-room via start_phase_timer)
# ==========================================

def auto_resolve_night(room_code):
    room = game_rooms.get(room_code)
    if not room:
        return
    game = room['game']

    game.votes = {} #Clean vote data for the next morning

    #First night no elimination condition
    if no_kill_first_night and game.session.night_count == 1:
        actors_to_block = []
        for actor_name in game.session.night_choices.keys():
            if actor_name in game.session.players:
                p_role = game.session.players[actor_name].role
                #Disable Black Birds team actions and generic individual killing factions
                if p_role.team == "Black Birds" or p_role.name in ["Pelican", "Birdwolf", "Phoenix"]:
                    actors_to_block.append(actor_name)

        for actor in actors_to_block:
            del game.session.night_choices[actor]

    winner = game.process_night_resolution()

    socketio.emit('system_message', "Morning breaks! Resolving nightly events...", room=room_code)

    for story_line in game.session.latest_night_story:
        socketio.emit('system_message', story_line, room=room_code)

    for name, player in game.session.players.items():
        result = getattr(player.role, 'last_check_result', None)
        if result:
            actor_sid = find_sid_by_username(room, name)
            if actor_sid:
                socketio.emit('investigation_result', {'result': result}, room=actor_sid)
            player.role.last_check_result = None  #Consume it so it isn't resent next cycle

    for name in game.session.latest_deaths:
        player = game.session.players[name]
        socketio.emit('player_eliminated', {'username': name, 'role': player.role.name, 'phase': 'Night'}, room=room_code)

        dead_sid = find_sid_by_username(room, name)
        if dead_sid:
            socketio.emit('game_over_notification', "You have been eliminated!", room=dead_sid)
            join_room(f"dead_players_{room_code}", sid=dead_sid)
            if player.role.team == "Black Birds":
                leave_room(f"mafia_team_{room_code}", sid=dead_sid)

    _advance_to_day_or_end(room_code, room, game, winner)

def transition_to_voting(room_code):
    room = game_rooms.get(room_code)
    if not room:
        return
    room['game'].day_sub_phase = "Voting"

    socketio.emit(
        'system_message',
        f"\nDiscussion Time over! Voting Time: 20 seconds is now OPEN.\n"
        f"Cast your execution choices using: /vote Name (or use '/vote abstain')",
        room=room_code
    )
    start_phase_timer(room_code, 20, auto_resolve_day)

def auto_resolve_day(room_code):
    room = game_rooms.get(room_code)
    if not room:
        return
    game = room['game']
    game.day_sub_phase = "None"
    game.session.phase = "Reveal"
    socketio.emit('system_message', "Day finished. Counting final execution votes...", room=room_code)

    #count the actual weights of the votes that were cast
    tallied_weights = {}
    explicit_abstains = []
    afk_abstained_players = []

    for name, player in game.session.players.items():
        if player.alive:
            if name in game.votes:
                target = game.votes[name]
                if target == "Abstain":
                    explicit_abstains.append(name)
                else:
                    vote_weight = player.role.vote_value
                    tallied_weights[target] = tallied_weights.get(target, 0) + vote_weight
            else:
                afk_abstained_players.append(name)

    #Output who voted for whom and who abstained
    socketio.emit('system_message', "\n=== VOTING RESULTS BREAKDOWN ===", room=room_code)
    if not game.votes:
        socketio.emit('system_message', "No votes were cast by any player today.", room=room_code)
    else:
        for voter, target in game.votes.items():
            socketio.emit('system_message', f"- {voter} voted for: {target}", room=room_code)

    if explicit_abstains:
        socketio.emit('system_message', f"- Voted to Abstain: {', '.join(explicit_abstains)}", room=room_code)
    if afk_abstained_players:
        socketio.emit('system_message', f"- Did not vote (Timer expired): {', '.join(afk_abstained_players)}", room=room_code)
    socketio.emit('system_message', "================================\n", room=room_code)

    if not tallied_weights:
        socketio.emit('system_message', "[REVEAL] No elimination votes were cast today. Nobody was executed.\nYou have 10 seconds to think before night falls.", room=room_code)
    else:
        #Find the player with the highest total vote weight
        highest_voted = max(tallied_weights, key=tallied_weights.get)
        max_votes = tallied_weights[highest_voted]

        #Enforce consensus logic (Must have received a collective weight greater than 1 to execute)
        if max_votes > 1:
            player = game.session.players[highest_voted]
            player.alive = False
            #Recompute (not decrement) -- see GameRoom.recompute_alive_counts()
            game.recompute_alive_counts()

            socketio.emit('system_message', f"[REVEAL] By majority decision with {max_votes} total vote weight, {highest_voted} was executed! Their role was {player.role.name}.\nYou have 10 seconds to think before night falls.", room=room_code)
            socketio.emit('player_eliminated', {'username': highest_voted, 'role': player.role.name, 'phase': 'Day'}, room=room_code)

            dead_sid = find_sid_by_username(room, highest_voted)
            if dead_sid:
                join_room(f"dead_players_{room_code}", sid=dead_sid) #Route day lynched player to afterlife chat
                if player.role.team == "Black Birds":
                    leave_room(f"mafia_team_{room_code}", sid=dead_sid)

            special_winners = game.check_execution_side_win(highest_voted)
            for special_winner in special_winners:
                if special_winner not in game.game_winners:
                    game.game_winners.append(special_winner)
                label = "Jester" if special_winner == "Parrot" else "Executioner"
                socketio.emit('system_message', f"[NOTICE] The {label} has achieved their goal and WINS!", room=room_code)

            if special_winners and not continue_after_neutral_win:
                _announce_final_game_over(room_code, game)
                return
        else:
            socketio.emit('system_message', "[REVEAL] Voting tied or insufficient numbers. Nobody was executed.\nYou have 10 seconds to think before night falls.", room=room_code)

    start_phase_timer(room_code, 10, transition_to_night)

def transition_to_night(room_code):
    room = game_rooms.get(room_code)
    if not room:
        return
    game = room['game']
    winner = game.check_win_conditions()
    _enter_night_or_end(room_code, room, game, winner)

def _announce_final_game_over(room_code, game):
    lawyer_bonus = game.get_lawyer_bonus_winners(game.game_winners)
    unique_winners = ", ".join(game.game_winners)
    msg = f"GAME OVER! Winner Factions: {unique_winners}!"
    if lawyer_bonus:
        msg += " Bonus wins: " + ", ".join(lawyer_bonus) + "."
    socketio.emit('system_message', msg, room=room_code)

    game.session.phase = "GameOver"
    socketio.emit('game_ended', {'winners': game.game_winners}, room=room_code)

def _advance_to_day_or_end(room_code, room, game, winner):
    #either ends the game or moves the room into the Day discussion phase.

    if winner:
        if winner not in game.game_winners:
            game.game_winners.append(winner)
        _announce_final_game_over(room_code, game)
        return

    game.session.phase = "Day"

    raw_seconds = game.alive_players * 12
    total_day_time = int(math.ceil(raw_seconds / 10.0)) * 10

    voting_duration = 20
    #Max 120 seconds for discussion phase
    discussion_duration = min(max(10, total_day_time - voting_duration), 120)

    game.day_sub_phase = "Discussion"
    socketio.emit(
        'system_message',
        f"It is now day. Remaining Alive: {game.alive_players} players.\n"
        f"Discussion Time: {discussion_duration} seconds. (Voting is LOCKED).",
        room=room_code
    )
    start_phase_timer(room_code, discussion_duration, transition_to_voting)

def _enter_night_or_end(room_code, room, game, winner):
    if winner:
        if winner not in game.game_winners:
            game.game_winners.append(winner)
        _announce_final_game_over(room_code, game)
        return

    game.session.phase = "Night"
    socketio.emit('system_message', f"Night falls... It is now getting dangerous {game.session.night_count}. Submit your role actions.", room=room_code)

    #Max 90 seconds for night phase
    night_duration = min(60, 90)
    start_phase_timer(room_code, night_duration, auto_resolve_night)


if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)