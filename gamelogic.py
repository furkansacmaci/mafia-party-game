from game_engine import GameSession

active_game = True
total_time = 1

connected_player = {}

alive_players = 0
alive_mafia = 0
alive_villager = 0
alive_cult = 0
alive_jester = 0
alive_executioner = 0

night = 0
day = 0

#Create the master game session instance to link operations
session = GameSession()

def initialize_lobby_roles():
	"""Sets up role assignments for the current connected player list."""
	global alive_players, alive_mafia, alive_villager, alive_cult
	
	#Dynamically scan players from the session map to establish structural globals
	alive_players = len(session.players)
	alive_mafia = sum(1 for p in session.players.values() if p.role.team == "Mafia")
	alive_villager = sum(1 for p in session.players.values() if p.role.team == "Villager")
	alive_cult = sum(1 for p in session.players.values() if p.role.team == "Neutral" and p.role.name in ["Cult Leader", "Converted"])

def process_night_resolution():
	"""Drives the loop iteration update cycle state forward manually."""
	global total_time, night
	
	night += 1
	session.resolve_night()
	
	#Scan player dictionary to count who passed away tonight
	for name, player in session.players.items():
		#If the player was flagged dead by the engine but counter hasn't adjusted yet
		if not player.alive:
			#Call team logic to decrease team capacities dynamically
			kill_player(player.name, player.role.name)
			
	total_time += 1
	return check_win_conditions()

def check_win_conditions():
	"""Evaluates if any faction has met their victory thresholds."""
	global active_game, alive_players, alive_mafia, alive_villager, alive_cult, alive_jester, alive_executioner
	
	if alive_mafia == alive_players - alive_mafia:
		active_game = False
		print("Mafia won!")
		return "Mafia"
	if alive_villager == alive_players - (alive_jester + alive_executioner + alive_cult):
		active_game = False
		print("Villagers won!")
		return "Villager"
	if alive_cult == alive_players - (alive_mafia + alive_villager):
		active_game = False
		print("Cult won!")
		return "Cult"
	return None

def kill_player(username, player_role):
	global alive_players, alive_villager, alive_mafia, alive_cult

	alive_players -= 1

	if player_role == "Villager":
		alive_villager -= 1
	elif player_role == "Mafia":
		alive_mafia -= 1
	elif player_role in ["Cult Leader", "Converted"]:
		alive_cult -= 1