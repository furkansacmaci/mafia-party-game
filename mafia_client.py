import socketio
import threading

sio = socketio.Client()

@sio.on('connect')
def on_connect():
    print("Connected to the server")
    username = input("Enter username: ")
    code = input("Enter room code to join (leave blank to host a new room): ").strip().upper()

    if code:
        sio.emit('join_room_code', {'username': username, 'room_code': code})
    else:
        sio.emit('create_room', {'username': username})

@sio.on('room_created')
def on_room_created(data):
    print(f"\n[ROOM] Created room {data['room_code']} as Player #{data['player_number']}. Share this code with friends!")

@sio.on('room_joined_success')
def on_room_joined(data):
    print(f"\n[ROOM] Joined room {data['room_code']} as Player #{data['player_number']}.")

@sio.on('roster_update')
def on_roster_update(data):
    names = ", ".join(p['username'] for p in data.get('players', []))
    print(f"\n[ROSTER] Players in room: {names}")

@sio.on('system_message')
def on_system(data):
    print(f"\n[SYSTEM]: {data}")

@sio.on('receive_chat')
def on_chat(data):
    print(f"\n[{data['sender']}]: {data['message']}")

@sio.on('role_assignment')
def on_role_assign(data):
    print(f"\n==========================================")
    print(f"[IDENTITY] You are assigned role: {data['role']} on Team: {data['team']}")
    print(f"==========================================")

@sio.on('teammate_roster')
def on_teammate_roster(data):
    print(f"\n[TEAM] Your Black Birds teammates:")
    for mate in data.get('teammates', []):
        print(f"  - {mate['username']}: {mate['role']}")

@sio.on('investigation_result')
def on_investigation_result(data):
    print(f"\n[INVESTIGATION] {data['result']}")

@sio.on('player_eliminated')
def on_player_eliminated(data):
    print(f"\n[ELIMINATED] {data['username']} was revealed as {data['role']} ({data['phase']})")

@sio.on('game_over_notification')
def on_game_over(data):
    print(f"\n[NOTICE]: {data}")

def send_messages():
    while True:
        msg = input()
        if msg.strip():
            if msg.startswith("/start"):
                sio.emit('start_game')
            elif msg.startswith("/vote"):
                #/vote PlayerName
                parts = msg.split(" ")
                if len(parts) > 1:
                    sio.emit('submit_day_vote', {'target': parts[1]})
            elif msg.startswith("/target"):
                #/target PlayerName
                parts = msg.split(" ")
                if len(parts) > 1:
                    sio.emit('submit_night_action', {'target': parts[1]})
            elif msg.startswith("/scavenge"):
                #/scavenge RobPlayerName StolenPowerTargetPlayerName
                parts = msg.split(" ")
                if len(parts) > 2:
                    sio.emit('submit_night_action', {'target': parts[1], 'stolen_target': parts[2]})
            elif msg.startswith("/reveal"):
                sio.emit('reveal_mayor')
            else:
                sio.emit('send_chat', {'message': msg})

if __name__ == '__main__':

    threading.Thread(target=send_messages, daemon=True).start()

    sio.wait()