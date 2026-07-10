import socketio
import threading

sio = socketio.Client()

@sio.on('connect')
def on_connect():
    print("Connected to the server")
    username = input("Enter username: ")
    sio.emit('join_game', {'username': username})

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

def send_messages():
    while True:
        msg = input()
        if msg.strip():
            if msg.startswith("/start"):
                sio.emit('start_game')
            elif msg.startswith("/vote"):
                # Use: /vote PlayerName
                parts = msg.split(" ")
                if len(parts) > 1:
                    sio.emit('submit_day_vote', {'target': parts[1]})
            elif msg.startswith("/target"):
                # Use: /target PlayerName
                parts = msg.split(" ")
                if len(parts) > 1:
                    sio.emit('submit_night_action', {'target': parts[1]})
            elif msg.startswith("/scavenge"):
                # Use: /scavenge RobPlayerName StolenPowerTargetPlayerName
                parts = msg.split(" ")
                if len(parts) > 2:
                    sio.emit('submit_night_action', {'target': parts[1], 'stolen_target': parts[2]})
            else:
                sio.emit('send_chat', {'message': msg})

if __name__ == '__main__':
    #REPLACE 'YOUR_LAPTOP_IP_ADDRESS' below with your actual local IPv4 network address
    #sio.connect('http://YOUR_LAPTOP_IP_ADDRESS:5000')

    threading.Thread(target=send_messages, daemon=True).start()

    sio.wait()