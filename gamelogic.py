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


#Night role processes
def process_night_resolution():
	"""Drives the loop iteration update cycle state forward manually with complete prioritizations."""
	global total_time, night
	
	night += 1
	
	if not hasattr(session, 'scavenger_blocked_next_night'):
		session.scavenger_blocked_next_night = set()
	
	#Set up dynamic single-night lists inside the game loop memory if missing
	for array_key in ['healed', 'blackmailed', 'doused', 'converted', 'cleaned']:
		if array_key not in session.night_data:
			session.night_data[array_key] = []
			
	if 'guarded' not in session.night_data:
		session.night_data['guarded'] = {}
	if 'linked' not in session.night_data:
		session.night_data['linked'] = {}

	#Erase actions of anyone who was target locked by a Scavenger last night
	for blocked_actor in list(session.scavenger_blocked_next_night):
		if blocked_actor in session.night_choices:
			del session.night_choices[blocked_actor]
	
	#Reset next night block tracker accumulator
	next_night_blocks = set()
	
	protected_targets = set()
	queued_kills = set()
	
	#Precise Mafia family tracking to avoid overlapping fallback actions
	kingpin_or_crook_alive = any(p.alive and p.role.name in ["Kingpin", "Crook"] for p in session.players.values())
	janitor_alive = any(p.alive and p.role.name == "Janitor" for p in session.players.values())
	scout_alive = any(p.alive and p.role.name == "Scout" for p in session.players.values())
	mafia_actives_alive = any(p.alive and p.role.name in ["Kingpin", "Crook", "Janitor", "Scout"] for p in session.players.values())

	#Companion
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Companion":
			target_name = choice_data.get('target')
			if target_name and target_name in session.night_choices:
				session.night_choices[target_name]['target'] = actor_name
			actor_obj.role.execute_night_action(session, actor_obj, session.players.get(target_name))

	#Scavenger steals and blocks
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Scavenger":
			stolen_target = choice_data.get('stolen_target')
			if stolen_target:
				next_night_blocks.add(stolen_target)
			#Runs structural code to alter targets for the next night
			target_obj = session.players.get(choice_data.get('target'))
			if target_obj:
				actor_obj.role.execute_night_action(session, actor_obj, target_obj)

	#Executioner, Lawyer
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name in ["Executioner", "Lawyer"]:
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

	#Pillager Transformation (Night 3 Specific)
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Pillager" and night == 3:
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				#Mutates class type dynamically
				actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

	#Doctor, Bodyguard
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name in ["Doctor", "Bodyguard"]:
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				success = actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])
				if success:
					protected_targets.add(target_name)

	#Blackmailer silencing
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Blackmailer":
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				#Only silence if there are other living active members to carry out standard operations
				if any(p.alive and p.role.name in ["Kingpin", "Crook", "Janitor", "Scout"] for p in session.players.values() if p.name != actor_name):
					actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

	#Arsonist
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Arsonist":
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

	#Cult Leader
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Cult Leader":
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

	#Mafia team, Serial Killer, Werewolf
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive:
			r_name = actor_obj.role.name
			target_name = choice_data.get('target')
			
			if target_name and target_name in session.players:
				#Kingpin
				if r_name == "Kingpin":
					if target_name not in protected_targets:
						queued_kills.add(target_name)
				#Crook (If Kingpin is dead)
				elif r_name == "Crook" and not kingpin_or_crook_alive:
					if target_name not in protected_targets:
						queued_kills.add(target_name)
				#Janitor (If Kingpin and Crook are dead)
				elif r_name == "Janitor" and not kingpin_or_crook_alive:
					if target_name not in protected_targets:
						queued_kills.add(target_name)
				#Scout (If Kingpin, Crook, and Janitor are dead)
				elif r_name == "Scout" and not kingpin_or_crook_alive and not janitor_alive:
					if target_name not in protected_targets:
						queued_kills.add(target_name)
				#Blackmailer (If all other active mafia are dead)
				elif r_name == "Blackmailer" and not kingpin_or_crook_alive and not janitor_alive and not scout_alive:
					if target_name not in protected_targets:
						queued_kills.add(target_name)
				#Serial Killer 
				elif r_name == "Serial Killer":
					if target_name not in protected_targets:
						queued_kills.add(target_name)
				#Werewolf (Only attacks on even nights)
				elif r_name == "Werewolf" and night % 2 == 0:
					if target_name not in protected_targets:
						queued_kills.add(target_name)
					#Handle sequential werewolf loop tracking mechanics
					player_list = list(session.players.keys())
					start_index = player_list.index(target_name)
					for offset in range(1, len(player_list)):
						next_index = (start_index + offset) % len(player_list)
						next_player = session.players[player_list[next_index]]
						if next_player.alive and next_player.role.name != "Werewolf":
							if next_player.name not in protected_targets:
								queued_kills.add(next_player.name)
							break

	#Janitor (Only cleans targets that are dying tonight)
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Janitor" and kingpin_or_crook_alive:
			target_name = choice_data.get('target')
			if target_name in queued_kills:
				actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

	#Resolve simultaneous deaths at combat boundary closure
	session.latest_night_story = []
	for victim_name in queued_kills:
		victim_obj = session.players.get(victim_name)
		if victim_obj and victim_obj.alive:
			victim_obj.alive = False
			if victim_name in session.night_data['cleaned']:
				session.latest_night_story.append(f"Someone was found dead this morning, but their identity was cleaned!")
			else:
				session.latest_night_story.append(f"{victim_name} was found dead this morning.")

	#Detective
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Detective":
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				result_string = actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])
				actor_obj.role.last_check_result = result_string

	#Sheriff
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Sherrif":
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				result_string = actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])
				actor_obj.role.last_check_result = f"Sheriff Radar: Target is {result_string}"

	#Scout 
	for actor_name, choice_data in list(session.night_choices.items()):
		actor_obj = session.players.get(actor_name)
		if actor_obj and actor_obj.alive and actor_obj.role.name == "Scout" and mafia_actives_alive:
			target_name = choice_data.get('target')
			if target_name and target_name in session.players:
				result_string = actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])
				actor_obj.role.last_check_result = result_string

	#Save fresh Scavenger blocks for the next night
	session.scavenger_blocked_next_night = next_night_blocks

	#Flush single-night structural action buffers
	session.night_choices = {}
	session.night_data['visitors'] = {}

	#Scan player dictionary to count who got eliminated tonight
	for name, player in session.players.items():
		if not player.alive:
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