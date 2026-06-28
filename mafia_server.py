import random
from flask import Flask, request
from flask_socketio import SocketIO, emit
from roles import * 
import gamelogic

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")
#cors_allowed_origins="*" allows connestions from local clients

connected_players = {}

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
    sender = connected_players.get(request.sid, "Unknown")
    message = data.get('message', '')

    #Broadcast to all connected players
    emit('receive_chat', {'sender': sender, 'message': message}, broadcast=True)

# ========================================================
# ADDED NETWORKING EMITTERS TO RUN GAME ACTIONS Real-Time
# ========================================================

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

    gamelogic.initialize_lobby_roles()
    emit('system_message', "The game has started! It is now Phase: NIGHT 1.", broadcast=True)

@socketio.on('submit_night_action')
def handle_night_action(data):
    """Processes input targets submitted by clients during night phase."""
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

@socketio.on('cycle_night_resolution')
def handle_cycle_resolution():
    """Resolves all submitted targets and transitions phase forward."""
    winner = gamelogic.process_night_resolution()
    
    emit('system_message', "Morning breaks! Resolving nightly events...", broadcast=True)
    
    for story_line in gamelogic.session.latest_night_story:
        emit('system_message', story_line, broadcast=True)

    #Send updated live loop parameters back down to players
    for name, player in gamelogic.session.players.items():
        if not player.alive:
            emit('game_over_notification', f"You have been eliminated!", room=name)

    if winner:
        emit('system_message', f"GAME OVER! Winner Faction: {winner}!", broadcast=True)
    else:
        emit('system_message', f"It is now Day phase. Remaining Alive: {gamelogic.alive_players} players.", broadcast=True)

if __name__ == '__main__':
    #host='0.0.0.0' opens the server up so laptops on your Wi-Fi network can see it
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)