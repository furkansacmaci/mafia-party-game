from game_engine import GameSession

#Changed to class so different game session do not collide
class GameRoom:

	def __init__(self):
		self.session = GameSession()

		self.active_game = True

		self.alive_players = 0
		self.alive_blackbirds = 0
		self.alive_flock = 0
		self.alive_mindflock = 0
		self.alive_jester = 0
		self.alive_executioner = 0

		self.night = 0
		self.day = 0
		self.total_time = 1

		self.votes = {}  #{voter_name: target_name}
		self.day_sub_phase = "None"
		self.game_winners = []

	def initialize_lobby_roles(self):
		"""Sets up role-count tracking for the current connected player list."""
		self.alive_players = len(self.session.players)
		self.alive_blackbirds = sum(1 for p in self.session.players.values() if p.role.team == "Black Birds")
		self.alive_flock = sum(1 for p in self.session.players.values() if p.role.team == "The Flock")
		self.alive_mindflock = sum(1 for p in self.session.players.values() if p.role.team == "The Mindflock")
		self.alive_jester = sum(1 for p in self.session.players.values() if p.role.name == "Parrot")
		self.alive_executioner = sum(1 for p in self.session.players.values() if p.role.name == "Seagull")

	def process_night_resolution(self):
		self.night += 1
		session = self.session

		if not hasattr(session, 'scavenger_blocked_next_night'):
			session.scavenger_blocked_next_night = set()

		for array_key in ['healed', 'blackmailed', 'doused', 'converted', 'cleaned', 'attacked']:
			if array_key not in session.night_data:
				session.night_data[array_key] = []

		if 'guarded' not in session.night_data:
			session.night_data['guarded'] = {}
		if 'linked' not in session.night_data:
			session.night_data['linked'] = {}

		#Erase actions of anyone target-locked by a Sparrow (Scavenger) last night
		for blocked_actor in list(session.scavenger_blocked_next_night):
			if blocked_actor in session.night_choices:
				del session.night_choices[blocked_actor]

		next_night_blocks = set()

		turkey_or_pigeon_alive = any(p.alive and p.role.name in ["Turkey", "Pigeon"] for p in session.players.values())
		vulture_alive = any(p.alive and p.role.name == "Vulture" for p in session.players.values())
		hawk_alive = any(p.alive and p.role.name == "Hawk" for p in session.players.values())
		blackbird_actives_alive = any(p.alive and p.role.name in ["Turkey", "Pigeon", "Vulture", "Hawk"] for p in session.players.values())

		#Lovebird (Companion)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Lovebird":
				target_name = choice_data.get('target')
				if target_name and target_name in session.night_choices:
					session.night_choices[target_name]['target'] = actor_name
				actor_obj.role.execute_night_action(session, actor_obj, session.players.get(target_name))

		#Sparrow (Scavenger)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Sparrow":
				stolen_target = choice_data.get('stolen_target')
				if stolen_target:
					next_night_blocks.add(stolen_target)
				target_obj = session.players.get(choice_data.get('target'))
				if target_obj:
					actor_obj.role.execute_night_action(session, actor_obj, target_obj)

		#Seagull (Executioner) & Leagle (Lawyer)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name in ["Seagull", "Leagle"]:
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

		#Goose (Pillager) Transformation (Night 3 Specific)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Goose" and self.night == 3:
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

		#Ducktor (Doctor) & Robin (Bodyguard) -- just record their choice here;
		#GameSession.resolve_night() below is what actually applies the save.
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name in ["Ducktor", "Robin"]:
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

		#Crow (Blackmailer)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Crow":
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					if any(p.alive and p.role.name in ["Turkey", "Pigeon", "Vulture", "Hawk"] for p in session.players.values() if p.name != actor_name):
						actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

		#Phoenix (Arsonist)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Phoenix":
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

		#Peacock (Cult Leader)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Peacock":
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

		#Queue into night_data['attacked'] so Doctor/Bodyguard protection and kill immunity are applied  by resolve_night()

		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive:
				r_name = actor_obj.role.name
				target_name = choice_data.get('target')

				if target_name and target_name in session.players:
					if r_name == "Turkey":
						session.night_data['attacked'].append((actor_name, target_name))
					elif r_name == "Pigeon" and not turkey_or_pigeon_alive:
						session.night_data['attacked'].append((actor_name, target_name))
					elif r_name == "Vulture" and not turkey_or_pigeon_alive:
						session.night_data['attacked'].append((actor_name, target_name))
					elif r_name == "Hawk" and not turkey_or_pigeon_alive and not vulture_alive:
						session.night_data['attacked'].append((actor_name, target_name))
					elif r_name == "Crow" and not turkey_or_pigeon_alive and not vulture_alive and not hawk_alive:
						session.night_data['attacked'].append((actor_name, target_name))
					elif r_name == "Pelican":
						session.night_data['attacked'].append((actor_name, target_name))
					elif r_name == "Birdwolf" and self.night % 2 == 0:
						session.night_data['attacked'].append((actor_name, target_name))
						player_list = list(session.players.keys())
						start_index = player_list.index(target_name)
						for offset in range(1, len(player_list)):
							next_index = (start_index + offset) % len(player_list)
							next_player = session.players[player_list[next_index]]
							if next_player.alive and next_player.role.name != "Birdwolf":
								session.night_data['attacked'].append((actor_name, next_player.name))
								break

		#Vulture (Janitor) cleaning -- can clean any player who was attacked tonight
		attacked_names_tonight = set(victim for _, victim in session.night_data['attacked'])
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Vulture" and turkey_or_pigeon_alive:
				target_name = choice_data.get('target')
				if target_name in attacked_names_tonight:
					actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])

		#Owl (Detective)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Owl":
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					result_string = actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])
					actor_obj.role.last_check_result = result_string

		#Blue Jay (Sheriff)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Blue Jay":
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					result_string = actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])
					actor_obj.role.last_check_result = f"Blue Jay Inspection: Target is {result_string}"

		#Hawk (Scout)
		for actor_name, choice_data in list(session.night_choices.items()):
			actor_obj = session.players.get(actor_name)
			if actor_obj and actor_obj.alive and actor_obj.role.name == "Hawk" and blackbird_actives_alive:
				target_name = choice_data.get('target')
				if target_name and target_name in session.players:
					result_string = actor_obj.role.execute_night_action(session, actor_obj, session.players[target_name])
					actor_obj.role.last_check_result = result_string

		#resets night_data night_choices for the next round.
		newly_dead = session.resolve_night()

		session.scavenger_blocked_next_night = next_night_blocks
		session.night_data['visitors'] = {}

		#Bug fix only keep count of players who died in THIS round.
		for dead_name in newly_dead:
			player = session.players[dead_name]
			self.kill_player(player.name, player.role.name)

		self.total_time += 1
		return self.check_win_conditions()

	def check_win_conditions(self):
		"""Evaluates if any faction has met their victory thresholds."""
		alive_pelican = sum(1 for p in self.session.players.values() if p.alive and p.role.name == "Pelican")
		alive_birdwolf = sum(1 for p in self.session.players.values() if p.alive and p.role.name == "Birdwolf")
		alive_phoenix = sum(1 for p in self.session.players.values() if p.alive and p.role.name == "Phoenix")

		if alive_pelican > 0 and alive_pelican >= (self.alive_players - alive_pelican) and self.alive_blackbirds == 0 and alive_birdwolf == 0:
			self.active_game = False
			return "Pelican"
		if alive_birdwolf > 0 and alive_birdwolf >= (self.alive_players - alive_birdwolf) and self.alive_blackbirds == 0 and alive_pelican == 0:
			self.active_game = False
			return "Birdwolf"
		if alive_phoenix > 0 and alive_phoenix >= (self.alive_players - alive_phoenix) and self.alive_blackbirds == 0 and alive_pelican == 0 and alive_birdwolf == 0:
			self.active_game = False
			return "Phoenix"
		if self.alive_blackbirds > 0 and self.alive_blackbirds >= (self.alive_players - self.alive_blackbirds):
			self.active_game = False
			return "Black Birds"
		if self.alive_flock > 0 and self.alive_flock == (self.alive_players - (self.alive_jester + self.alive_executioner + self.alive_mindflock)):
			self.active_game = False
			return "The Flock"
		if self.alive_mindflock > 0 and self.alive_mindflock == (self.alive_players - (self.alive_blackbirds + self.alive_flock)):
			self.active_game = False
			return "The Mindflock"
		return None

	def kill_player(self, username, player_role):
		self.alive_players -= 1

		if player_role in ["Dove", "Lovebird", "Chicken", "Ducktor", "Falcon", "Robin", "Owl", "Mockingbird", "Blue Jay"]:
			self.alive_flock -= 1
		elif player_role in ["Turkey", "Pigeon", "Vulture", "Hawk", "Crow"]:
			self.alive_blackbirds -= 1
		elif player_role == "Parrot":
			self.alive_jester -= 1
		elif player_role == "Seagull":
			self.alive_executioner -= 1
		elif player_role == "Peacock" or getattr(player_role, 'team', None) == "The Mindflock":
			self.alive_mindflock -= 1