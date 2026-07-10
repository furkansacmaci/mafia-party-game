import random
import threading
import time
import math
from flask import Flask, request
from flask_socketio import SocketIO, emit, join_room, leave_room
from roles import * 
import gamelogic

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")
#cors_allowed_origins="*" allows connestions from local clients

connected_players = {}
votes = {}

game_timer = None
timer_seconds = 0
day_sub_phase = "None"

def start_phase_timer(duration_seconds, callback_func):
    global timer_seconds, game_timer
    timer_seconds = duration_seconds

    #Reset the time, so does not interfere with the current phase
    if game_timer:
        game_timer.cancel()

    def countdown():
        global timer_seconds
        while timer_seconds > 0:
            time.sleep(1)
            timer_seconds -= 1
            #Broadcast time in case players lose the track of it
            if timer_seconds in [30, 10, 5]:
                socketio.emit('system_message', f"Time remaining: {timer_seconds} seconds!")
        #Timer finished naturally, execute target phase 
        callback_func()

    game_timer = threading.Thread(target=countdown, daemon=True)
    game_timer.start()

@socketio.on('connect')
def handle_connect():
    print("A player connected")

@socketio.on('disconnect')
def handle_disconnect():
    #If player closes app, remove player and notify others
    sid = request.sid
    if sid in connected_players:
        username = connected_players[sid]
        del connected_players[sid]
        print(f"{username} disconnected")
        emit('system_message', f"{username} has left the game", broadcast=True)

@socketio.on('join_game')
def handle_join(data):
    sid = request.sid
    username = data.get('username', 'Anonymous')

    #Save player
    connected_players[sid] = username
    print(f"{username} joined lobby.")

    #Welcome message for player
    emit('system_message', f"Welcome to the lobby, {username}")

    #Inform other players that someone joined
    emit('system_message', f"{username} has joined the game", broadcast=True)

@socketio.on('send_chat')
def handle_chat(data):
    sid = request.sid
    sender = connected_players.get(sid, "Unknown")
    message = data.get('message', '')

    if gamelogic.session.phase == "Night":
        if sender in gamelogic.session.players:
            player_obj = gamelogic.session.players[sender]
            if player_obj.alive and player_obj.role.team == "Mafia":
                emit('receive_chat', {'sender': f"[MAFIA CHAT] {sender}", 'message': message}, room="mafia_team")
            else:
                emit('system_message', "It is nighttime. You cannot speak right now.")
    else:
        #Broadcast to all connected players
        emit('receive_chat', {'sender': sender, 'message': message}, broadcast=True)

@socketio.on('start_game')
def handle_start_game():
    """Triggered by game room operator to distribute random roles and start Day 1."""
    if len(connected_players) < 3:
        emit('system_message', "Need at least 3 players to start the session!")
        return

    #Pool of dynamic roles distributed across players
    available_roles = [Kingpin(), Doctor(), Bodyguard(), Detective(10), Villager(), Scavenger()]
    random.shuffle(available_roles)

    for idx, (sid, username) in enumerate(connected_players.items()):
        assigned_role = available_roles[idx % len(available_roles)]
        gamelogic.session.add_player(username, assigned_role)
        
        #Notify the specific player of their identity via private channel payload
        emit('role_assignment', {'role': assigned_role.name, 'team': assigned_role.team}, room=sid)

        if assigned_role.team == "Mafia":
            join_room("mafia_team", sid=sid)

    gamelogic.initialize_lobby_roles()
    gamelogic.session.phase = "Night"
    emit('system_message', "The game has started! It is now Phase: NIGHT 1. You have 60 seconds to lock in choices.", broadcast=True)
    
    start_phase_timer(60, auto_resolve_night)

@socketio.on('submit_day_vote')
def handle_day_vote(data):
    voter_name = connected_players.get(request.sid)
    target_name =data.get('target')

    if gamelogic.session.phase != "Day":
        emit('system_message', "You can vote only in the day!")
        return
    if day_sub_phase != "Voting":
        emit('system_message', "No voting allowed during discussion phase.")
        return
    if not voter_name or voter_name not in gamelogic.session.players:
        return
    if not gamelogic.session.players[voter_name].alive:
        emit('system_message', "Dead players cannot vote.")
        return
    if target_name not in gamelogic.session.players or not gamelogic.session.players[target_name].alive:
        emit('system_message', "Invalid target.")
        return
    
    vote_weight = gamelogic.session.players[voter_name].role.vote_value
    votes[target_name] = votes.get(target_name, 0) + vote_weight

    emit('system_message', f"You voted for {target_name} to be eliminated.")

@socketio.on('submit_night_action')
def handle_night_action(data):
    if gamelogic.session.phase != "Night":
        emit('system_message', "You can only use actions at night!")
        return

    actor_name = connected_players.get(request.sid)
    target_name = data.get('target')
    stolen_target_name = data.get('stolen_target') #support for Scavenger actions

    if not actor_name or actor_name not in gamelogic.session.players:
        return

    actor_obj = gamelogic.session.players[actor_name]
    target_obj = gamelogic.session.players.get(target_name)

    if not actor_obj.alive:
        emit('system_message', "You are dead and cannot execute target actions.")
        return

    if stolen_target_name:
        gamelogic.session.night_choices[actor_name] = {
            'stolen_target': stolen_target_name,
            'secondary_target': stolen_target_name
        }

    if target_obj:
        if target_name not in gamelogic.session.night_data['visitors']:
            gamelogic.session.night_data['visitors'][target_name] = []
        gamelogic.session.night_data['visitors'][target_name].append(actor_name)

        #Pass data context down directly to structural models
        success = actor_obj.role.execute_night_action(gamelogic.session, actor_obj, target_obj)
        if success:
            emit('system_message', f"Your night action on {target_name} was submitted successfully!")
        else:
            emit('system_message', f"Action choice on {target_name} failed or was blocked.")

def auto_resolve_night():
    global votes, day_sub_phase
    votes = {} #Clean vote data for the next morning
    winner = gamelogic.process_night_resolution()
    
    socketio.emit('system_message', "Morning breaks! Resolving nightly events...", broadcast=True)
    
    for story_line in gamelogic.session.latest_night_story:
        socketio.emit('system_message', story_line, broadcast=True)

    #Send updated live loop parameters back down to players
    for name, player in gamelogic.session.players.items():
        if not player.alive:
            socketio.emit('game_over_notification', f"You have been eliminated!", room=name)
            if player.role.team == "Mafia":
                for sid, username in connected_players.items():
                    if username == name:
                        leave_room("mafia_team", sid=sid)

    if winner:
        socketio.emit('system_message', f"GAME OVER! Winner team: {winner}!", broadcast=True)
    else:
        #Shift state forward into Day phase
        gamelogic.session.phase = "Day" 
        
        raw_seconds = gamelogic.alive_players * 12 #time dependent on qtty of alive players
        total_day_time = int(math.ceil(raw_seconds / 10.0)) * 10
        
        voting_duration = 20 #seconds
        discussion_duration = max(10, total_day_time - voting_duration)
        
        day_sub_phase = "Discussion"
        socketio.emit(
            'system_message', 
            f"It is now day. Remaining Alive: {gamelogic.alive_players} players.\n"
            f"Discussion Time: {discussion_duration} seconds. (Voting is LOCKED).", 
            broadcast=True
        )
        start_phase_timer(discussion_duration, transition_to_voting)

def transition_to_voting():
    global day_sub_phase
    day_sub_phase = "Voting"
    
    socketio.emit(
        'system_message', 
        f"\nDiscussion Time over! Voting Time: 20 seconds is now OPEN.\n"
        f"Cast your execution choices using: /vote Name", 
        broadcast=True
    )
    start_phase_timer(20, auto_resolve_day)

def auto_resolve_day():
    global votes, day_sub_phase
    day_sub_phase = "None"
    socketio.emit('system_message', "Day finished. Counting final execution votes...", broadcast=True)

    if not votes:
        socketio.emit('system_message', "No votes were cast today. Nobody was executed.", broadcast=True)
    else:
        #Find the player with the highest total vote weight
        highest_voted = max(votes, key=votes.get)
        max_votes = votes[highest_voted]

        #Enforce consensus logic (Must have received a collective weight greater than 1 to execute)
        if max_votes > 1:
            player = gamelogic.session.players[highest_voted]
            player.alive = False
            gamelogic.kill_player(player.name, player.role.name)

            socketio.emit('system_message', f"[VOTE] By majority, {highest_voted} was executed! Their role was {player.role.name}.", broadcast=True)
            
            if player.role.team == "Mafia":
                for sid, username in connected_players.items():
                    if username == highest_voted:
                        leave_room("mafia_team", sid=sid)
        else:
            socketio.emit('system_message', "Voting tied or insufficient numbers. Nobody was executed.", broadcast=True)

    winner = gamelogic.check_win_conditions()
    if winner:
        socketio.emit('system_message', f"GAME OVER! Winner Faction: {winner}!", broadcast=True)
    else:
        #Shift phase cycle state back to night
        gamelogic.session.phase = "Night" 
        socketio.emit('system_message', f"Night falls... It is now getting dangerous {gamelogic.session.night_count}. Submit your role actions.", broadcast=True)
        
        start_phase_timer(60, auto_resolve_night)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)