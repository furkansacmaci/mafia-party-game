from roles import *

class Player:
    def __init__(self, name, role_obj, number=None):
        self.name = name
        self.role = role_obj
        self.alive = True
        self.number = number

class GameSession:
    def __init__(self):
        self.players = {}
        self.active_game = True
        self.night_count = 1
        self.phase = "Day"

        #Night tracker
        self.night_data = {
            'attacked': [],
            'healed': [],
            'guarded': {},
            'cleaned': [],
            'blackmailed': [],
            'doused': [],
            'linked': {},
            'converted': [],
            'scavengered': {},
            'visitors': {}
        }

        self.night_choices = {}
        self.latest_night_story = []

        #Tracks exactly who died this resolution round only
        self.latest_deaths = []

    def add_player(self, name, role_obj, number=None):
        self.players[name] = Player(name, role_obj, number)

    '''Analyzing all targets gathered during night'''
    def resolve_night(self):
        deaths = []
        self.latest_night_story = []

        #Find all unique players who were targeted for an attack tonight
        attacked_victims = set(victim for attacker, victim in self.night_data['attacked'])

        for attacked_name in attacked_victims:
            if attacked_name not in self.players or not self.players[attacked_name].alive:
                continue

            victim_role = self.players[attacked_name].role.name
            if victim_role in ["Turkey", "Pelican", "Birdwolf"]:
                self.latest_night_story.append(f"[LOG] {attacked_name} was too strong to kill!")
                continue

            #Find every player who launched an attack against specific victim tonight
            attackers_of_this_victim = [
                attacker for attacker, victim in self.night_data['attacked']
                if victim == attacked_name and attacker in self.players
            ]

            is_revealed_mayor = (
                self.players[attacked_name].role.name == "Mayor" and
                getattr(self.players[attacked_name].role, 'is_revealed', False)
            )

            #Doctor protection check
            if attacked_name in self.night_data['healed'] and not is_revealed_mayor:
                continue

            #Bodyguard protection check
            if attacked_name in self.night_data['guarded']:
                bg_name = self.night_data['guarded'][attacked_name]

                if bg_name in self.players and self.players[bg_name].alive:
                    #If the Bodyguard not saved by Doc, sacrifice
                    if bg_name not in self.night_data['healed']:
                        deaths.append(bg_name)

                    for attacker_name in attackers_of_this_victim:
                        attacker_role = self.players[attacker_name].role.name

                        #Night kill immunity bypass
                        if attacker_role in ["Pelican", "Birdwolf"]:
                            self.latest_night_story.append(f"[LOG] An attacker was intercepted by a Bodyguard but survived due to high defense.")
                            continue

                        #Standard attackers are marked for elimination without revealing the Bodyguard counter-kill
                        deaths.append(attacker_name)
                continue

            #If had no protection or built-in defense, they die
            deaths.append(attacked_name)

        #Process deaths and announcements
        unique_deaths = set(deaths)
        for dead_player in unique_deaths:
            player = self.players[dead_player]
            player.alive = False

            if dead_player in self.night_data['cleaned']:
                self.latest_night_story.append(f"[GAME] {dead_player} was killed. Role is unknown!")
            else:
                if hasattr(player.role, 'was_originally'):
                    self.latest_night_story.append(f"[GAME] {player.name} was killed! Their role was {player.role.name} (Originally a Pillager!).")
                else:
                    self.latest_night_story.append(f"[GAME] {player.name} was killed! Their role was {player.role.name}.")

        #Record exactly who died this round for the caller's bookkeeping
        self.latest_deaths = list(unique_deaths)

        #Scavenger reversion loop
        for player_name, original_role_obj in self.night_data['scavengered'].items():
            if player_name in self.players:
                self.players[player_name].role = original_role_obj
                print(f"[ENGINE] {player_name} recovered from Scavenger manipulation.")

        #Reset night tracking
        self.night_data = {
            'attacked': [],
            'healed': [],
            'guarded': {},
            'cleaned': [],
            'blackmailed': [],
            'doused': [],
            'linked': {},
            'converted': [],
            'scavengered': {},
            'visitors': {}
        }
        self.night_choices = {}

        self.night_count += 1
        self.phase = "Day"

        return self.latest_deaths