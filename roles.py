import random

class Role:
    def __init__(self, name, team):
        self.name = name
        self.team = team
        self.can_vote = True
        self.vote_value = 1
        self.has_night_action = True
        self.last_target = None #Prevents back-to-back target selections

    def execute_night_action(self, game, actor, target, forced=False):
        '''Override this method in child classes for unique behaviors'''
        pass

# ==========================================
# THE FLOCK (VILLAGE)
# ==========================================

class Villager(Role):
    def __init__(self):
        super().__init__("Dove", "The Flock")
        self.has_night_action = False

class Companion(Role):
    def __init__(self):
        super().__init__("Lovebird", "The Flock")

    def execute_night_action(self, game, actor, target, **kwargs):
        """Creates a silent, one-sided link with the target player."""
        game.night_data['linked'][actor.name] = target.name
        print(f"[LOG] Lovebird ({actor.name}) silently linked to {target.name}")
        return True
    
class Mercenary(Role):
    def __init__(self):
        super().__init__("Chicken", "The Flock")

    def execute_night_action(self, game, actor, target):
        pass

class Doctor(Role):
    def __init__(self):
        super().__init__("Ducktor", "The Flock")

    def execute_night_action(self, game, actor, target):
        #Prevent protecting revealed Mayor
        if target.role.name == "Falcon" and getattr(target.role, 'is_revealed', False):
            print(f"[ERROR] Ducktor cannot protect a revealed Falcon!")
            return False

        game.night_data['healed'].append(target.name)
        print(f"[LOG] Ducktor protected {target.name}")
        return True

class Mayor(Role):
    def __init__(self):
        # Starts off undercover as a basic Dove
        super().__init__("Dove", "The Flock")
        self.has_night_action = False
        self.is_revealed = False

    def reveal_role(self, total_players, player_name):
        """Call this function when the player decides to reveal their card during the day."""
        if not self.is_revealed:
            self.is_revealed = True
            self.name = "Falcon"
            
            if total_players < 10:
                self.vote_value = 2
            elif total_players < 15:
                self.vote_value = 3
            else:
                self.vote_value = 4
        
            return f"[GAME] {player_name} has revealed their role as the Falcon!"
        return None

class Bodyguard(Role):
    def __init__(self):
        super().__init__("Robin", "The Flock")

    def execute_night_action(self, game, actor, target, forced=False):
        if not forced:
            if target.name == self.last_target:
                print(f"[ERROR] Robin cannot protect same target two nights in a row.")
                return False
        else:
            print(f"[LOG] Robin was forced to target {target.name}. Restriction bypassed!")

        game.night_data['guarded'][target.name] = actor.name
        self.last_target = target.name
        return True
    
class Detective(Role):
    def __init__(self, total_players):
        super().__init__("Owl", "The Flock")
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
                return f"{target.name}'s bird identity is {target.role.name}."
            else:
                return f"{target.name}'s bird identity is {target.role.name}."
        return "No investigations left."

class Politician(Role):
    def __init__(self):
        super().__init__("Mockingbird", "The Flock")
        self.has_night_action = False

class Sheriff(Role):
    def __init__(self):
        super().__init__("Blue Jay", "The Flock")

    def execute_night_action(self, game, actor, target):
        if target.role.team == "The Flock" or target.role.name == "Pigeon":
            return "Innocent"
        return "Suspicious"

# ==========================================
# BLACK BIRDS (MAFIA)
# ==========================================

class Pawn(Role):
    def __init__(self):
        super().__init__("Pawn", "Black Birds")
        self.has_night_action = False

class Kingpin(Role):
    def __init__(self):
        super().__init__("Turkey", "Black Birds")

    def execute_night_action(self, game, actor, target):
        game.night_data['attacked'].append((actor.name, target.name))
        print(f"[LOG] Turkey ordered execution on {target.name}")
        return True

class Crook(Role):
    def __init__(self):
        super().__init__("Pigeon", "Black Birds")
        self.has_night_action = True 

    def execute_night_action(self, game, actor, target, forced=False):
        turkey_alive = any(p.alive and p.role.name == "Turkey" for p in game.players.values())
        
        if not turkey_alive:
            game.night_data['attacked'].append((actor.name, target.name))
            print(f"[LOG] Turkey is dead. Pigeon ({actor.name}) took over execution on {target.name}")
            return True
        else:
            print(f"[LOG] Pigeon ({actor.name}) stands down; Turkey is handling the execution tonight.")
            return False

class Janitor(Role):
    def __init__(self, total_players):
        super().__init__("Vulture", "Black Birds")
        if total_players < 10:
            self.charges = 2
        elif total_players < 15:
            self.charges = 3
        else:
            self.charges = 4

    def execute_night_action(self, game, actor, target):
        blackbird_killers = [p for p in game.players.values() if p.alive and p.role.name in ["Turkey", "Pigeon"]]

        if len(blackbird_killers) > 0:
            if self.charges > 0:
                game.night_data['cleaned'].append(target.name)
                self.charges -= 1
                print(f"[LOG] Vulture cleaned {target.name}")
                return True
        else:
            game.night_data['attacked'].append((actor.name, target.name))
            return True
        return False

class Scout(Role):
    def __init__(self, total_players):
        super().__init__("Hawk", "Black Birds")
        if total_players < 10:
            self.charges = 2
        elif total_players < 15:
            self.charges = 3
        else:
            self.charges = 4

    def execute_night_action(self, game, actor, target, forced=False):
        blackbird_actives = [p for p in game.players.values() if p.alive and p.role.name in ["Turkey", "Pigeon", "Vulture"]]
        
        if len(blackbird_actives) > 0:
            if self.charges > 0:
                if not forced:
                    self.charges -= 1
                    return f"Hawk report: {target.name} is {target.role.name}."
                else:
                    return f"Hawk report: {target.name} is {target.role.name}."
        else:
            game.night_data['attacked'].append((actor.name, target.name))
        return None
    
class Blackmailer(Role):
    def __init__(self):
        super().__init__("Crow", "Black Birds")

    def execute_night_action(self, game, actor, target, forced=False):
        blackbird_actives = [p for p in game.players.values() if p.alive and p.role.name in ["Turkey", "Pigeon", "Vulture", "Hawk"]]
        
        if len(blackbird_actives) > 0:
            if not forced:
                if target.name == self.last_target:
                    print(f"[ERROR] Crow cannot target same player two nights in a row.")
                    return False
            else:
                print(f"[LOG] Crow was forced onto {target.name}. Restriction bypassed!")
            
            game.night_data['blackmailed'].append(target.name)
            self.last_target = target.name
            print(f"[LOG] Crow successfully silenced {target.name}")
            return True
        else:
            game.night_data['attacked'].append((actor.name, target.name))
            print(f"[LOG] No active Black Birds left. Crow attacked {target.name} instead.")
            return True
    
# ==========================================
# WILD FEATHERS (NEUTRAL)
# ==========================================

class Neutral(Role):
    def __init__(self):
        super().__init__("Neutral", "Wild Feathers")
        self.has_night_action = False

class Jester(Role):
    def __init__(self):
        super().__init__("Parrot", "Wild Feathers")
        self.has_night_action = False

class Executioner(Role):
    def __init__(self):
        super().__init__("Seagull", "Wild Feathers")
        self.has_night_action = True
        
    def execute_night_action(self, game, actor, target, forced=False):
        if game.night_count == 1:
            self.target_name = target.name
            self.has_night_action = False

            print(f"[LOG] Seagull target locked onto: {self.target_name}")
            return f"Your target is {self.target_name}."
        return None
            
class Lawyer(Role):
    def __init__(self):
        super().__init__("Leagle", "Wild Feathers")
        self.has_night_action = True
    
    def execute_night_action(self, game, actor, target, forced=False):
        if game.night_count == 1:
            self.client_name = target.name
            self.has_night_action = False

            client_role = game.players[self.client_name].role
            if client_role.name == "Leagle" and client_role.client_name == actor.name:
                print(f"[LOG] Mutual Leagle link detected between {actor.name} and {self.client_name}! Goal changed to survival.")
                
            print(f"[LOG] Leagle client locked onto: {self.client_name}")
            return f"Your client is {self.client_name}."

class Werewolf(Role):
    def __init__(self):
        super().__init__("Birdwolf", "Wild Feathers")

    def execute_night_action(self, game, actor, target, forced=False):
        if game.night_count % 2 == 0:
            game.night_data['attacked'].append((actor.name, target.name))

            player_list = list(game.players.keys())
            start_index = player_list.index(target.name)

            for offset in range(1, len(player_list)):
                next_index = (start_index + offset) % len(player_list)
                next_player = game.players[player_list[next_index]]
                if next_player.alive and next_player.role.name != "Birdwolf":
                    game.night_data['attacked'].append((actor.name, next_player.name))
                    break

            if actor.name in game.night_data.get('visitors', {}):
                for visitor_name in game.night_data['visitors'][actor.name]:
                    visitor_player = game.players[visitor_name]

                    if visitor_player.role.name == "Lovebird":
                        game.night_data['attacked'].append((actor.name, visitor_name))
                        comp_index = player_list.index(visitor_name)
                        for offset in range(1, len(player_list)):
                            next_seq_index = (comp_index + offset) % len(player_list)
                            next_seq_player = game.players[player_list[next_seq_index]]
                            
                            if next_seq_player.alive and next_seq_player.role.name != "Birdwolf":
                                game.night_data['attacked'].append((actor.name, next_seq_player.name))
                                print(f"[LOG] Birdwolf mauled Lovebird ({visitor_name}) and next sequential alive player ({next_seq_player.name})")
                                break
        return True

class SerialKiller(Role):
    def __init__(self):
        super().__init__("Pelican", "Wild Feathers")

    def execute_night_action(self, game, actor, target):
        game.night_data['attacked'].append((actor.name, target.name))
        return True

class Arsonist(Role):
    def __init__(self):
        super().__init__("Phoenix", "Wild Feathers")

    def execute_night_action(self, game, actor, target):
        if target.name not in game.night_data['doused']:
            game.night_data['doused'].append(target.name)
        return True

class Pillager(Role):
    def __init__(self):
        super().__init__("Goose", "The Flock")
        self.has_night_action = True 
        self.can_execute_stolen_action_tonight = True

    def execute_night_action(self, game, actor, target, forced=False):
        if game.night_count != 3:
            return False

        if not target.alive:
            only_flock_left = all(
                p.role.team == "The Flock" 
                for p in game.players.values() if p.alive and p != actor
            )
            
            stolen_role = target.role
            
            if only_flock_left and stolen_role.team == "The Flock":
                print(f"[ERROR] Only Flock birds are alive! Goose must choose a Black Bird or Wild Feathers role.")
                return False 

            print(f"[LOG] Goose successfully transforming into {stolen_role.name}")
            original_identity = "Goose"
            #Bug fix: this flag lives on the OLD (Pillager) __dict__, which is
            #about to be entirely replaced by the stolen role's __dict__ below.
            #Reading it AFTER the swap raised AttributeError every single time
            #a Pillager transformed, since the stolen role never has this
            #attribute -- crashing that night's resolution outright. Capture
            #it before the swap instead.
            should_execute_stolen_action_tonight = self.can_execute_stolen_action_tonight

            self.__class__ = stolen_role.__class__
            self.__dict__ = stolen_role.__dict__.copy()

            self.was_originally = original_identity
            
            if should_execute_stolen_action_tonight:
                living_target_name = game.night_choices.get(actor.name, {}).get('secondary_target')
                
                if living_target_name and living_target_name in game.players:
                    living_target_obj = game.players[living_target_name]
                    print(f"[LOG] Goose morphed into {self.name} and targeted {living_target_name}")
                    self.execute_night_action(game, actor, living_target_obj, forced)
            else:
                print(f"[LOG] Goose transformed but action is suppressed tonight.")

            return True
        return False

class Scavenger(Role):
    def __init__(self):
        super().__init__("Sparrow", "Wild Feathers")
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

        if target.role.team == "The Flock":
            original_role = target.role
            game.night_data['scavengered'][target.name] = original_role
            target.role = Villager()
            
        elif target.role.team == "Black Birds":
            original_role = target.role
            game.night_data['scavengered'][target.name] = original_role
            target.role = Pawn()
            
        else:
            original_role = target.role
            game.night_data['scavengered'][target.name] = original_role
            target.role = Neutral()

        self.stolen_role = original_role
        self.last_target = target.name
        print(f"[LOG] Sparrow stole {target.name}'s {true_role_name} power for next night.")
        return True
        
# ==========================================
# THE MINDFLOCK (CULT)
# ==========================================

class Converted(Role):
    def __init__(self, original_role):
        super().__init__(original_role.name, "The Mindflock")
        self.has_night_action = False
        self.is_hooded = True
        self.original_bird = original_role.name

    def execute_night_action(self, game, actor, target):
        if target.name not in game.night_data['converted']:
            game.night_data['converted'].append(target.name)
        return True

class Cult_Leader(Role):
    def __init__(self):
        super().__init__("Peacock", "The Mindflock")
        self.has_night_action = True

    def execute_night_action(self, game, actor, target, forced=False):
        if target.role.team in ["Wild Feathers", "The Mindflock"]:
            print(f"[LOG] Peacock's conversion attempt on {target.name} ({target.role.name}) failed -- immune to conversion.")
            return False

        if target.name not in game.night_data['converted']:
            game.night_data['converted'].append(target.name)
            
            #Convert target to The Mindflock while keeping their bird species and adding the hood flag
            target.role = Converted(target.role)
            print(f"[LOG] Peacock converted {target.name} ({target.role.name}) into The Mindflock!")
            return True
        return False
        return False