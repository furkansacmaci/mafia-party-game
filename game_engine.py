from roles import *
    
class Player:
    def __init__(self, name, role_obj):
        self.name = name
        self.role = role_obj
        self.alive = True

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

    def add_player(self, name, role_obj):
        self.players[name] = Player(name, role_obj)

    '''Analyzing all targets gathered during night'''
    def resolve_night(self):
        deaths = []
        self.latest_night_story = []

        #Find all unique players who were targeted for an attack tonight
        attacked_victims = set(victim for attacker, victim in self.night_data['attacked'])

        #Using set() ensures we evaluate each unique victim exactly once,
        #meaning one heal or guard covers them from all attacks that night.
        for attacked_name in attacked_victims:
            if attacked_name not in self.players or not self.players[attacked_name].alive:
                continue

            victim_role = self.player[attacked_name].role.name
            if victim_role in ["Kingpin", "Serial Killer", "Werewolf"]:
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
                        if attacker_role in ["Serial Killer", "Werewolf"]:
                            self.latest_night_story.append(f"[LOG] An attacker was intercepted by a Bodyguard but survived due to high defense.")
                            continue

                        #Standard attackers (like Mafia Kingpin/Crook) are taken down by the Bodyguard
                        deaths.append(attacker_name)
                        self.latest_night_story.append(f"[LOG] Bodyguard ({bg_name}) successfully counter-killed attacker: {attacker_name}")
                continue

            #If had no protection or built-in defense, they die
            deaths.append(attacked_name)

        #Process deaths and announcements
        for dead_player in set(deaths):
            player = self.players[dead_player]
            player.alive = False
            
            if dead_player in self.night_data['cleaned']:
                self.latest_night_story.append(f"[GAME] {dead_player} was killed. Role is unknown!")
            else:
                if hasattr(player.role, 'was_originally'):
                    self.latest_night_story.append(f"[GAME] {player.name} was killed! Their role was {player.role.name} (Originally a Pillager!).")
                else:
                    self.latest_night_story.append(f"[GAME] {player.name} was killed! Their role was {player.role.name}.")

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