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
votes = {} #Stores individual votes. Format: {voter_name: target_name}
game_winners = [] #Keeps track of all factions/roles that won throughout the match
anonymous_voting = True
no_kill_first_night = True
continue_after_neutral_win = True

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
        #Timer finished naturally, execute target phase safely inside socket background worker
        socketio.start_background_task(callback_func)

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

    if gamelogic.session.phase == "Reveal":
        emit('system_message', "Chat is locked during the player reveal.")
        return

    if sender in gamelogic.session.players:
        player_obj = gamelogic.session.players[sender]
        
        #Dead players can chat, but their messages are locked exclusively to the afterlife room
        if not player_obj.alive:
            emit('receive_chat', {'sender': f"[DEAD CHAT] {sender}", 'message': message}, room="dead_players")
            return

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
    global game_winners
    if len(connected_players) < 3:
        emit('system_message', "Need at least 3 players to start the session!")
        return

    #Clear previous match winner memory on startup
    game_winners = []

    #placeholder, will be removed after role_pool.py is ready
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
    
    #Max 90 seconds for night phase
    night_duration = min(60, 90)
    start_phase_timer(night_duration, auto_resolve_night)

@socketio.on('submit_day_vote')
def handle_day_vote(data):
    voter_name = connected_players.get(request.sid)
    target_name = data.get('target')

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
        
    #Check if the player wants to abstain
    if target_name and target_name.lower() == "abstain":
        votes[voter_name] = "Abstain"
        emit('system_message', "You chose to abstain from voting today.")
        if anonymous_voting:
            socketio.emit('system_message', f"[VOTE] {voter_name} has voted", broadcast=True)
        else:
            socketio.emit('system_message', f"[VOTE] {voter_name} has chosen to abstain!", broadcast=True)
        return

    if target_name not in gamelogic.session.players or not gamelogic.session.players[target_name].alive:
        emit('system_message', "Invalid target.")
        return
    
    #Save who voted for whom
    votes[voter_name] = target_name

    emit('system_message', f"You voted for {target_name} to be eliminated.")
    
    #Route real-time notification alerts depending on your anonymity toggle setting
    if anonymous_voting:
        socketio.emit('system_message', "[VOTE] An anonymous vote has been cast!", broadcast=True)
    else:
        socketio.emit('system_message', f"[VOTE] {voter_name} has cast a vote for {target_name}!", broadcast=True)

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
    global votes, day_sub_phase, game_winners
    votes = {} #Clean vote data for the next morning

    #First night no elimination condition
    if no_kill_first_night and gamelogic.session.night_count == 1:
        if hasattr(gamelogic.session, 'mafia_target'):
            gamelogic.session.mafia_target = None
            
        actors_to_block = []
        for actor_name in gamelogic.session.night_choices.keys():
            if actor_name in gamelogic.session.players:
                p_role = gamelogic.session.players[actor_name].role
                #Disable Mafia team actions and generic individual killing factions
                if p_role.team == "Mafia" or "killer" in p_role.name.lower() or "serial" in p_role.name.lower():
                    actors_to_block.append(actor_name)
                    
        for actor in actors_to_block:
            del gamelogic.session.night_choices[actor]

    winner = gamelogic.process_night_resolution()
    
    socketio.emit('system_message', "Morning breaks! Resolving nightly events...", broadcast=True)
    
    for story_line in gamelogic.session.latest_night_story:
        socketio.emit('system_message', story_line, broadcast=True)

    #Send updated live loop parameters back down to players
    for name, player in gamelogic.session.players.items():
        if not player.alive:
            socketio.emit('game_over_notification', f"You have been eliminated!", room=name)
            for sid, username in connected_players.items():
                if username == name:
                    join_room("dead_players", sid=sid) #Route dead player to afterlife chat
                    if player.role.team == "Mafia":
                        leave_room("mafia_team", sid=sid)

    if winner:
        #Explicitly restrict continuation to Jester and Executioner wins only
        if continue_after_neutral_win and winner.lower() in ["jester", "executioner"]:
            if winner not in game_winners:
                game_winners.append(winner)

            socketio.emit('system_message', f"[NOTICE] {winner} has met their victory condition and won! The game will continue for the remaining factions.", broadcast=True)
            gamelogic.session.phase = "Day" 
            
            raw_seconds = gamelogic.alive_players * 12
            total_day_time = int(math.ceil(raw_seconds / 10.0)) * 10
            
            voting_duration = 20
            #Max 120 seconds for discussion phase
            discussion_duration = min(max(10, total_day_time - voting_duration), 120)
            
            day_sub_phase = "Discussion"
            socketio.emit(
                'system_message', 
                f"It is now day. Remaining Alive: {gamelogic.alive_players} players.\n"
                f"Discussion Time: {discussion_duration} seconds. (Voting is LOCKED).", 
                broadcast=True
            )
            start_phase_timer(discussion_duration, transition_to_voting)
        else:
            if winner not in game_winners:
                game_winners.append(winner)
            unique_winners = ", ".join(game_winners)
            socketio.emit('system_message', f"GAME OVER! Winner Factions: {unique_winners}!", broadcast=True)
    else:
        #Shift state forward into Day phase
        gamelogic.session.phase = "Day" 
        
        raw_seconds = gamelogic.alive_players * 12
        total_day_time = int(math.ceil(raw_seconds / 10.0)) * 10
        
        voting_duration = 20
        #Max 120 seconds for discussion phase
        discussion_duration = min(max(10, total_day_time - voting_duration), 120)
        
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
        f"Cast your execution choices using: /vote Name (or use '/vote abstain')", 
        broadcast=True
    )
    start_phase_timer(20, auto_resolve_day)

def auto_resolve_day():
    global votes, day_sub_phase
    day_sub_phase = "None"
    gamelogic.session.phase = "Reveal"
    socketio.emit('system_message', "Day finished. Counting final execution votes...", broadcast=True)

    #count the actual weights of the votes that were cast
    tallied_weights = {}
    explicit_abstains = []
    afk_abstained_players = []

    for name, player in gamelogic.session.players.items():
        if player.alive:
            if name in votes:
                target = votes[name]
                if target == "Abstain":
                    explicit_abstains.append(name)
                else:
                    vote_weight = player.role.vote_value
                    tallied_weights[target] = tallied_weights.get(target, 0) + vote_weight
            else:
                afk_abstained_players.append(name)

    #Output who voted for whom and who abstained
    socketio.emit('system_message', "\n=== VOTING RESULTS BREAKDOWN ===", broadcast=True)
    if not votes:
        socketio.emit('system_message', "No votes were cast by any player today.", broadcast=True)
    else:
        for voter, target in votes.items():
            socketio.emit('system_message', f"- {voter} voted for: {target}", broadcast=True)
            
    if explicit_abstains:
        socketio.emit('system_message', f"- Voted to Abstain: {', '.join(explicit_abstains)}", broadcast=True)
    if afk_abstained_players:
        socketio.emit('system_message', f"- Did not vote (Timer expired): {', '.join(afk_abstained_players)}", broadcast=True)
    socketio.emit('system_message', "================================\n", broadcast=True)

    if not tallied_weights:
        socketio.emit('system_message', "[REVEAL] No elimination votes were cast today. Nobody was executed.\nYou have 10 seconds to think before night falls.", broadcast=True)
    else:
        #Find the player with the highest total vote weight
        highest_voted = max(tallied_weights, key=tallied_weights.get)
        max_votes = tallied_weights[highest_voted]

        #Enforce consensus logic (Must have received a collective weight greater than 1 to execute)
        if max_votes > 1:
            player = gamelogic.session.players[highest_voted]
            player.alive = False
            gamelogic.kill_player(player.name, player.role.name)

            socketio.emit('system_message', f"[REVEAL] By majority decision with {max_votes} total vote weight, {highest_voted} was executed! Their role was {player.role.name}.\nYou have 10 seconds to think before night falls.", broadcast=True)
            
            for sid, username in connected_players.items():
                if username == highest_voted:
                    join_room("dead_players", sid=sid) #Route day lynched player to afterlife chat
                    if player.role.team == "Mafia":
                        leave_room("mafia_team", sid=sid)
        else:
            socketio.emit('system_message', "[REVEAL] Voting tied or insufficient numbers. Nobody was executed.\nYou have 10 seconds to think before night falls.", broadcast=True)

    start_phase_timer(10, transition_to_night)

def transition_to_night():
    global game_winners
    winner = gamelogic.check_win_conditions()
    if winner:
        #Explicitly restrict continuation to Jester and Executioner wins only
        if continue_after_neutral_win and winner.lower() in ["jester", "executioner"]:
            if winner not in game_winners:
                game_winners.append(winner)

            socketio.emit('system_message', f"[NOTICE] {winner} has met their victory condition and won! The game will continue for the remaining factions.", broadcast=True)
            #Shift phase cycle state back to night
            gamelogic.session.phase = "Night" 
            socketio.emit('system_message', f"Night falls... It is now getting dangerous {gamelogic.session.night_count}. Submit your role actions.", broadcast=True)
            
            # Enforce max 90 seconds for Night phase duration
            night_duration = min(60, 90)
            start_phase_timer(night_duration, auto_resolve_night)
        else:
            if winner not in game_winners:
                game_winners.append(winner)
            unique_winners = ", ".join(game_winners)
            socketio.emit('system_message', f"GAME OVER! Winner Factions: {unique_winners}!", broadcast=True)
    else:
        #Shift phase cycle state back to night
        gamelogic.session.phase = "Night" 
        socketio.emit('system_message', f"Night falls... It is now getting dangerous {gamelogic.session.night_count}. Submit your role actions.", broadcast=True)
        
        # Enforce max 90 seconds for Night phase duration
        night_duration = min(60, 90)
        start_phase_timer(night_duration, auto_resolve_night)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)