import random

class Role:
    def __init__(self, name, team):
        self.name = name
        self.team = team
        self.can_vote = True
        self.vote_value = 1
        self.has_night_action = True
        self.last_target = None #preventing back-to-back selections

    def execute_night_action(self, game, actor, target, forced=False):
        '''Override this method in child classes for unique behaviors'''
        pass

# ==========================================
# VILLAGER TEAM ROLES
# ==========================================

class Villager(Role):
    def __init__(self):
        super().__init__("Villager", "Villager")
        self.has_night_action = False

class Companion(Role):
    def __init__(self):
        super().__init__("Companion", "Villager")

    def execute_night_action(self, game, actor, target, **kwargs):
        """Creates a silent, one-sided link with the target player."""
        game.night_data['linked'][actor.name] = target.name
        
        print(f"[LOG] Companion ({actor.name}) silently linked to {target.name}")
        return True
    
class Mercenary(Role):
    def __init__(self):
        super().__init__("Mercenary", "Villager")

    def execute_night_action(self, game, actor, target):
        pass

class Doctor(Role):
    def __init__(self):
        super().__init__("Doctor", "Villager")

    def execute_night_action(self, game, actor, target):
        #Prevent protecting revealed Mayor
        if target.role.name == "Mayor" and getattr(target.role, 'is_revealed', False):
            print(f"[ERROR] Doctor cannot protect a revealed Mayor!")
            return False

        game.night_data['healed'].append(target.name)
        print(f"[LOG] Doctor protected {target.name}")
        return True

class Mayor(Role):
    def __init__(self):
        #Starts off undercover as a basic Villager
        super().__init__("Villager", "Villager")
        self.has_night_action = False
        self.is_revealed = False

    def reveal_role(self, total_players, player_name):
        """Call this function when the player decides to reveal their card during the day."""
        if not self.is_revealed:
            self.is_revealed = True
            self.name = "Mayor"
            
            if total_players < 10:
                self.vote_value = 2
            elif total_players < 15:
                self.vote_value = 3
            else:
                self.vote_value = 4
        
            #Broadcast message back to the server engine to send to everyone
            return f"[GAME] {player_name} has revealed their role as the Mayor!"
        return None

class Bodyguard(Role):
    def __init__(self):
        super().__init__("Bodyguard", "Villager")

    def execute_night_action(self, game, actor, target, forced=False):
        if not forced:
            if target.name == self.last_target:
                print(f"[ERROR] Bodyguard cannot protect same target two nights in a row.")
                return False
        else:
            print(f"[LOG] Bodyguard was forced to target {target.name}. Back-to-back restriction bypassed!")

        game.night_data['guarded'][target.name] = actor.name
        self.last_target = target.name
        return True
    
class Detective(Role):
    def __init__(self, total_players):
        super().__init__("Detective", "Villager")
        if total_players < 10:
            self.charges = 2
        elif total_players < 15:
            self.charges = 3
        else: 
            self.charges = 4

    def execute_night_action(self, game, actor, target, forced=False):
        if self.charges > 0:
            if not forced:
                self.charges -= 1
                #send private message to detective
                return f"{target.name}'s role is {target.role.name}."
            else:
                return f"{target.name}'s role is {target.role.name}."
        return "No investigations left."

class Politician(Role):
    def __init__(self):
        super().__init__("Politician", "Villager")
        self.has_night_action = False

class Sherrif(Role):
    def __init__(self):
        super().__init__("Sherrif", "Villager")

    def execute_night_action(self, game, actor, target):
        if target.role.team == "Villager" or target.role.name == "Crook":
            return "Innocent"
        return "Suspicious"

# ==========================================
# MAFIA TEAM ROLES
# ==========================================

class Pawn(Role):
    def __init__(self):
        super().__init__("Pawn", "Mafia")
        self.has_night_action = False

        #Pawn can see the actions of mafia but cannot send chat or do anything for the night. Solely made for scavenger

class Kingpin(Role):
    def __init__(self):
        super().__init__("Kingpin", "Mafia")

    def execute_night_action(self, game, actor, target):
        game.night_data['attacked'].append((actor.name, target.name))
        print(f"[LOG] Kingpin order execution on {target.name}")
        return True

class Crook(Role):
    def __init__(self):
        super().__init__("Crook", "Mafia")
        self.has_night_action = True 

    def execute_night_action(self, game, actor, target, forced=False):
        #Check for alive Kingpin
        kingpin_alive = any(p.alive and p.role.name == "Kingpin" for p in game.players.values())
        
        if not kingpin_alive:
            game.night_data['attacked'].append((actor.name, target.name))
            print(f"[LOG] Kingpin is dead. Crook ({actor.name}) took over order execution on {target.name}")
            return True
        else:
            print(f"[LOG] Crook ({actor.name}) stands down; Kingpin is handling the execution tonight.")
            return False

class Janitor(Role):
    def __init__(self, total_players):
        super().__init__("Janitor", "Mafia")
        if total_players < 10:
            self.charges = 2
        elif total_players < 15:
            self.charges = 3
        else:
            self.charges = 4

    def execute_night_action(self, game, actor, target):
        mafia_killers = [p for p in game.players.values() if p.alive and p.role.name in ["Kingpin", "Crook"]]

        if len(mafia_killers) > 0:
            if self.charges > 0:
                game.night_data['cleaned'].append(target.name)
                self.charges -= 1
                print(f"[LOG] Janitor cleaned {target.name}")
                return True
        else:
            game.night_data['attacked'].append((actor.name, target.name))
            return True
        return False

class Scout(Role):
    def __init__(self, total_players):
        super().__init__("Scout", "Mafia")
        if total_players < 10:
            self.charges = 2
        elif total_players < 15:
            self.charges = 3
        else:
            self.charges = 4

    def execute_night_action(self, game, actor, target, forced=False):
        mafia_actives = [p for p in game.players.values() if p.alive and p.role.name in ["Kingpin", "Crook", "Janitor"]]
        
        if len(mafia_actives) > 0:
            if self.charges > 0:
                if not forced:
                    self.charges -= 1
                    return f"Scout report: {target.name} is {target.role.name}."
                else:
                    return f"Scout report: {target.name} is {target.role.name}."
        else:
            game.night_data['attacked'].append((actor.name, target.name))
        return None
    
class Blackmailer(Role):
    def __init__(self):
        super().__init__("Blackmailer", "Mafia")

    def execute_night_action(self, game, actor, target, forced=False):
        mafia_actives = [p for p in game.players.values() if p.alive and p.role.name in ["Kingpin", "Crook", "Janitor", "Scout"]]
        
        if len(mafia_actives) > 0:
            if not forced:
                if target.name == self.last_target:
                    print(f"[ERROR] Blackmailer cannot target same player two nights in a row.")
                    return False
            else:
                print(f"[LOG] Blackmailer was forced onto {target.name}. Restriction bypassed!")
            
            #Apply the blackmailing effect
            game.night_data['blackmailed'].append(target.name)
            
            #Remember this target for the next night's restriction
            self.last_target = target.name
            print(f"[LOG] Blackmailer successfully silenced {target.name}")
            return True
        else:
            #If all other active mafia members are dead, the Blackmailer resorts to an attack
            game.night_data['attacked'].append((actor.name, target.name))
            print(f"[LOG] No active Mafia left. Blackmailer attacked {target.name} instead.")
            return True
    
# ==========================================
# NEUTRAL ROLES
# ==========================================

class Neutral(Role):
    def __init__(self):
        super().__init__("Neutral", "Neutral")
        self.has_night_action = False

class Jester(Role):
    def __init__(self):
        super().__init__("Jester", "Neutral")
        self.has_night_action = False

class Executioner(Role):
    def __init__(self):
        super().__init__("Executioner", "Neutral")
        self.has_night_action = True
        
    def execute_night_action(self, game, actor, target, forced=False):
        if game.night_count == 1:
            self.target_name = target.name
            self.has_night_action = False #Deactivated after setup night

            print(f"[LOG] Executioner target successfully locked onto: {self.target_name}")
            return f"Your target is {self.target_name}."
        return None
            
class Lawyer(Role):
    def __init__(self):
        super().__init__("Lawyer", "Neutral")
        self.has_night_action = True
    
    def execute_night_action(self, game, actor, target, forced=False):
        if game.night_count == 1:
            self.client_name = target.name
            self.has_night_action = False #Deactivated after setup night

            client_role = game.players[self.client_name].role
            if client_role.name == "Lawyer" and client_role.client_name == actor.name:
                print(f"[LOG] Mutual Lawyer link detected between {actor.name} and {self.client_name}! Goal changed to survival.")
                
            print(f"[LOG] Lawyer client locked onto: {self.client_name}")
            return f"Your client is {self.client_name}."

class Werewolf(Role):
    def __init__(self):
        super().__init__("Werewolf", "Neutral")

    def execute_night_action(self, game, actor, target, forced=False):
        if game.night_count % 2 == 0:
            game.night_data['attacked'].append((actor.name, target.name))

            #Find next sequential alive player
            player_list = list(game.players.keys())
            start_index = player_list.index(target.name)

            for offset in range(1, len(player_list)):
                next_index = (start_index + offset) % len(player_list)
                next_player = game.players[player_list[next_index]]
                if next_player.alive and next_player.role.name != "Werewolf":
                    game.night_data['attacked'].append((actor.name, next_player.name))
                    break

            if actor.name in game.night_data.get('visitors', {}):
                for visitor_name in game.night_data['visitors'][actor.name]:
                    visitor_player = game.players[visitor_name]

                    if visitor_player.role.name == "Companion":
                        #Attack companion if visited on even night
                        game.night_data['attacked'].append((actor.name, visitor_name))
                        comp_index = player_list.index(visitor_name)
                        for offset in range(1, len(player_list)):
                            next_seq_index = (comp_index + offset) % len(player_list)
                            next_seq_player = game.players[player_list[next_seq_index]]
                            
                            #Make sure they are alive, and that the Werewolf doesn't target itself
                            if next_seq_player.alive and next_seq_player.role.name != "Werewolf":
                                game.night_data['attacked'].append((actor.name, next_seq_player.name))
                                print(f"[LOG] Werewolf mauled Companion ({visitor_name}) and next sequential alive player ({next_seq_player.name})")
                                break
        return True

class SerialKiller(Role):
    def __init__(self):
        super().__init__("Serial Killer", "Neutral")

    def execute_night_action(self, game, actor, target):
        game.night_data['attacked'].append((actor.name, target.name))
        return True

class Arsonist(Role):
    def __init__(self):
        super().__init__("Arsonist", "Neutral")

    def execute_night_action(self, game, actor, target):
        if target.name not in game.night_data['doused']:
            game.night_data['doused'].append(target.name)
        return True

class Pillager(Role):
    def __init__(self):
        #Starts on Villager team, Sheriff sees as innocent
        super().__init__("Pillager", "Villager")
        self.has_night_action = True 
        self.can_execute_stolen_action_tonight = True

    def execute_night_action(self, game, actor, target, forced=False):
        if game.night_count != 3:
            return False

        if not target.alive:
            #Check if the ONLY alive players are on the Villager team
            only_villagers_left = all(
                p.role.team == "Villager" 
                for p in game.players.values() if p.alive and p != actor
            )
            
            stolen_role = target.role
            
            #If only Villagers are alive, force a non-Villager pick
            if only_villagers_left and stolen_role.team == "Villager":
                print(f"[ERROR] Only Villagers are alive! Pillager must choose a Mafia or Neutral role.")
                return False # Reject selection, forcing a repick

            print(f"[LOG] Pillager successfully transforming into {stolen_role.name}")
            original_identity = "Pillager"
            
            #Perform the dynamic class swap
            self.__class__ = stolen_role.__class__
            self.__dict__ = stolen_role.__dict__.copy()

            self.was_originally = original_identity
            
            #Night 3 stolen action execution
            if self.can_execute_stolen_action_tonight:
                #Pull the separate living player target submitted by the client
                living_target_name = game.night_choices.get(actor.name, {}).get('secondary_target')
                
                if living_target_name and living_target_name in game.players:
                    living_target_obj = game.players[living_target_name]
                    
                    #Execute the newly stolen night power on the living target
                    print(f"[LOG] Pillager morphed into {self.name} and targeted {living_target_name}")
                    self.execute_night_action(game, actor, living_target_obj, forced)
            else:
                print(f"[LOG] Pillager transformed but action is suppressed tonight.")

            return True
        return False

class Scavenger(Role):
    def __init__(self):
        super().__init__("Scavenger", "Neutral")
        self.has_night_action = True
        self.stolen_role = None

    def execute_night_action(self, game, actor, target, forced=False):
        if not forced and target.name == self.last_target:
            return False
            
        if 'scavengered' not in game.night_data:
            game.night_data['scavengered'] = {}
            
        true_role_name = target.role.name
        
        if self.stolen_role and hasattr(game, 'night_choices'):
            stolen_action_target_name = game.night_choices.get(actor.name, {}).get('stolen_target')
            if stolen_action_target_name in game.players:
                stolen_target_obj = game.players[stolen_action_target_name]
                self.stolen_role.execute_night_action(game, actor, stolen_target_obj, forced)

        if target.role.team == "Villager":
            original_role = target.role
            game.night_data['scavengered'][target.name] = original_role
            target.role = Villager()
            
        elif target.role.team == "Mafia":
            original_role = target.role
            game.night_data['scavengered'][target.name] = original_role
            target.role = Pawn()
            
        else:
            original_role = target.role
            game.night_data['scavengered'][target.name] = original_role
            target.role = Neutral()

        self.stolen_role = original_role

        self.last_target = target.name
        print(f"[LOG] Scavenger stole {target.name}'s {true_role_name} for the next night.")
        return True
        
# ==========================================
# CULT
# ==========================================

class Converted(Role):
    def __init__(self):
        super().__init__("Converted", "Neutral")
        self.has_night_action = False

    def execute_night_action(self, game, actor, target):
        if target.name not in game.night_data['converted']:
            game.night_data['converted'].append(target.name)
        return True

class Cult_Leader(Role):
    def __init__(self):
        super().__init__("Cult Leader", "Neutral")
        self.has_night_action = True

    def execute_night_action(self, game, actor, target, forced=False):
        if target.name not in game.night_data['converted']:
            game.night_data['converted'].append(target.name)
            print(f"[LOG] {actor.name} converted {target.name}")
            return True
        return False