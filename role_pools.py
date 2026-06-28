import random
from roles import *

#Advanced role pools with multiple random setup options per lobby size
ROLE_POOLS = {
    4: [
        [Kingpin(), Doctor(), Bodyguard(), Villager()],
        [Kingpin(), SerialKiller(), Doctor(), Villager()]
    ],
    5: [
        [Kingpin(), Crook(), Doctor(), Bodyguard(), Villager()],
        [Kingpin(), Doctor(), Detective(5), Companion(), SerialKiller()]
    ],
    6: [
        [Kingpin(), Crook(), Doctor(), Bodyguard(), Detective(6), Villager()],
        [Kingpin(), Janitor(6), Doctor(), Bodyguard(), Sherrif(), Villager()]
    ],
    7: [
        [Kingpin(), Crook(), Doctor(), Bodyguard(), Detective(7), Scavenger(), Villager()],
        [Kingpin(), Crook(), Janitor(7), Doctor(), Detective(7), Jester(), Villager()]
    ],
    8: [
        [Kingpin(), Crook(), Janitor(8), Doctor(), Bodyguard(), Detective(8), Villager(), Villager()],
        [Kingpin(), Crook(), Doctor(), Bodyguard(), Detective(8), Sherrif(), Werewolf(), Villager()]
    ]
}

def get_balanced_roles(num_players):
    """Selects and instantiates a clean, balanced role configuration layout."""
    if num_players in ROLE_POOLS:
        #random.choice picks exactly ONE internal list variant out of the options list
        return random.choice(ROLE_POOLS[num_players])
    
    #Dynamic automated fallback generator if player count goes above handled dictionary indexes
    fallback_roles = [Kingpin(), Crook(), Janitor(num_players), Doctor(), Bodyguard(), Detective(num_players)]
    while len(fallback_roles) < num_players:
        fallback_roles.append(Villager())
        
    return fallback_roles