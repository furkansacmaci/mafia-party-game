import random
from roles import *

ROLE_POOLS = {
    6: [
        [Doctor(), Bodyguard(), Detective(6), Villager(), Kingpin(), Crook()],
        [Doctor(), Bodyguard(), Detective(6), Villager(), Kingpin(), SerialKiller()],
        [Doctor(), Bodyguard(), Sheriff(), Villager(), Kingpin(), Janitor(6)],
        [Doctor(), Detective(6), Villager(), Kingpin(), Crook(), Jester()],
        [Doctor(), Detective(6), Villager(), Kingpin(), Crook(), Scavenger()]
    ],
    7: [
        [Doctor(), Bodyguard(), Detective(7), Villager(), Kingpin(), Crook(), Jester()],
        [Doctor(), Bodyguard(), Detective(7), Villager(), Kingpin(), Crook(), SerialKiller()],
        [Doctor(), Bodyguard(), Detective(7), Sheriff(), Villager(), Kingpin(), Janitor(7)],
        [Companion(), Doctor(), Detective(7), Villager(), Villager(), Kingpin(), Blackmailer()],
        [Doctor(), Bodyguard(), Detective(7), Villager(), Kingpin(), Crook(), Scavenger()]
    ],
    8: [
        [Doctor(), Bodyguard(), Detective(8), Sheriff(), Villager(), Kingpin(), Crook(), Jester()],
        [Doctor(), Bodyguard(), Detective(8), Sheriff(), Villager(), Kingpin(), Crook(), Werewolf()],
        [Companion(), Doctor(), Bodyguard(), Detective(8), Villager(), Kingpin(), Crook(), Blackmailer()],
        [Doctor(), Bodyguard(), Detective(8), Sheriff(), Villager(), Kingpin(), Crook(), Janitor(8)],
        [Doctor(), Bodyguard(), Detective(8), Villager(), Kingpin(), Crook(), Executioner(), Pillager()]
    ],
    9: [
        [Doctor(), Bodyguard(), Detective(9), Sheriff(), Villager(), Kingpin(), Crook(), Janitor(9), SerialKiller()],
        [Doctor(), Bodyguard(), Detective(9), Sheriff(), Villager(), Kingpin(), Crook(), Jester(), Executioner()],
        [Doctor(), Bodyguard(), Detective(9), Sheriff(), Villager(), Villager(), Kingpin(), Crook(), Jester()],
        [Companion(), Doctor(), Bodyguard(), Detective(9), Sheriff(), Villager(), Kingpin(), Crook(), Werewolf()],
        [Companion(), Doctor(), Bodyguard(), Detective(9), Villager(), Kingpin(), Crook(), Scout(9), Scavenger()]
    ],
    10: [
        [Doctor(), Bodyguard(), Detective(10), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Janitor(10), Jester()],
        [Companion(), Doctor(), Bodyguard(), Detective(10), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), SerialKiller()],
        [Doctor(), Bodyguard(), Detective(10), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Blackmailer(), Arsonist()],
        [Doctor(), Bodyguard(), Detective(10), Sheriff(), Mayor(), Villager(), Villager(), Kingpin(), Crook(), Scout(10)],
        [Doctor(), Bodyguard(), Detective(10), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Werewolf(), Pillager()]
    ],
    11: [
        [Doctor(), Bodyguard(), Detective(11), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Janitor(11), Scout(11), SerialKiller()],
        [Companion(), Doctor(), Bodyguard(), Detective(11), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Blackmailer(), Executioner()],
        [Companion(), Doctor(), Bodyguard(), Detective(11), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Janitor(11), Arsonist()],
        [Doctor(), Bodyguard(), Detective(11), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Scout(11), Werewolf(), Jester()],
        [Companion(), Doctor(), Bodyguard(), Detective(11), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Blackmailer(), Scavenger()]
    ],
    12: [
        [Companion(), Doctor(), Bodyguard(), Detective(12), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Janitor(12), Blackmailer(), SerialKiller()],
        [Companion(), Doctor(), Bodyguard(), Detective(12), Sheriff(), Mayor(), Politician(), Villager(), Kingpin(), Crook(), Scout(12), Werewolf()],
        [Companion(), Doctor(), Bodyguard(), Detective(12), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Janitor(12), Executioner(), Lawyer()],
        [Companion(), Doctor(), Bodyguard(), Detective(12), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Janitor(12), Scout(12), Arsonist()],
        [Companion(), Doctor(), Bodyguard(), Detective(12), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Kingpin(), Crook(), Scout(12)]
    ],
    13: [
        [Companion(), Doctor(), Bodyguard(), Detective(13), Sheriff(), Mayor(), Politician(), Villager(), Kingpin(), Crook(), Janitor(13), Blackmailer(), SerialKiller()],
        [Companion(), Doctor(), Bodyguard(), Detective(13), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Scout(13), Werewolf(), Jester(), Executioner()],
        [Companion(), Doctor(), Bodyguard(), Detective(13), Sheriff(), Mayor(), Villager(), Kingpin(), Crook(), Janitor(13), Pillager(), Scavenger(), Arsonist()],
        [Companion(), Doctor(), Bodyguard(), Detective(13), Sheriff(), Mayor(), Politician(), Villager(), Kingpin(), Crook(), Janitor(13), Scout(13), Jester()],
        [Companion(), Doctor(), Bodyguard(), Detective(13), Sheriff(), Mayor(), Politician(), Villager(), Kingpin(), Crook(), Janitor(13), Blackmailer(), Werewolf()]
    ],
	14: [
		[Companion(), Doctor(), Bodyguard(), Detective(14), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Kingpin(), Crook(), Janitor(14), Blackmailer(), SerialKiller()],
		[Companion(), Doctor(), Bodyguard(), Detective(14), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Kingpin(), Crook(), Scout(14), Werewolf(), Jester()],
		[Companion(), Doctor(), Bodyguard(), Detective(14), Sheriff(), Mayor(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Janitor(14), Executioner(), Lawyer()],
		[Companion(), Doctor(), Bodyguard(), Detective(14), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Kingpin(), Crook(), Janitor(14), Scout(14), Arsonist()],
		[Companion(), Doctor(), Bodyguard(), Detective(14), Sheriff(), Mayor(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Blackmailer(), Pillager(), Scavenger()]
	],
	15: [
		[Companion(), Doctor(), Bodyguard(), Detective(15), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Janitor(15), Blackmailer(), SerialKiller()],
		[Companion(), Doctor(), Bodyguard(), Detective(15), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Scout(15), Werewolf(), Jester()],
		[Companion(), Doctor(), Bodyguard(), Detective(15), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Janitor(15), Executioner(), Lawyer()],
		[Companion(), Doctor(), Bodyguard(), Detective(15), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Janitor(15), Scout(15), Arsonist()],
		[Companion(), Doctor(), Bodyguard(), Detective(15), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Blackmailer(), Pillager(), Scavenger()]
	],
	16: [
		[Companion(), Doctor(), Bodyguard(), Detective(16), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Janitor(16), Blackmailer(), SerialKiller()],
		[Companion(), Doctor(), Bodyguard(), Detective(16), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Scout(16), Werewolf(), Jester()],
		[Companion(), Doctor(), Bodyguard(), Detective(16), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Janitor(16), Executioner(), Lawyer()],
		[Companion(), Doctor(), Bodyguard(), Detective(16), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Janitor(16), Scout(16), Arsonist()],
		[Companion(), Doctor(), Bodyguard(), Detective(16), Sheriff(), Mayor(), Politician(), Villager(), Villager(), Villager(), Villager(), Kingpin(), Crook(), Blackmailer(), Pillager(), Scavenger()]
	]
}

def get_balanced_roles(num_players):
    """Selects and instantiates a clean, balanced role configuration layout."""
    if num_players in ROLE_POOLS:
        return random.choice(ROLE_POOLS[num_players])
    
    #Dynamic automated fallback generator if player count goes above handled dictionary indexes
    fallback_roles = [Doctor(), Bodyguard(), Detective(num_players)]
    while len(fallback_roles) < (num_players - 3):
        fallback_roles.append(Villager())
        
    fallback_roles.extend([Kingpin(), Crook()])
    
    while len(fallback_roles) < num_players:
        fallback_roles.append(Villager())
        
    return fallback_roles