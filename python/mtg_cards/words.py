"""Lists of words that several files of rules need. Nothing here registers a rule, so importing it
doesn't change the order in which the rules are tried."""

#: What a number of a card is called in the text, and in a filter.
STATS = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}
COLOR_NAMES = ("White", "Blue", "Black", "Red", "Green")
BASIC_LANDS = ("Plains", "Island", "Swamp", "Mountain", "Forest")
PERMANENT_TYPES = ("Artifact", "Battle", "Creature", "Enchantment", "Land", "Planeswalker")
NTH = {"second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7}

DIES = "Moves(what: [This], from: Battlefield, to: Graveyard)"
#: Combat damage to a player.
HITS = "Damage(source: [This], to: [Player], combat: true)"

#: What an Aura or Equipment is attached to.
WORN = r"(?:enchanted|equipped) (?:creature|permanent|land|artifact)"

#: Whose library, hand, or graveyard.
POSS = (
    r"(?:your|their|his or her|its owner's|their owner's|their owners'|that card's owner's|that player's|"
    r"its controller's|that library's owner's|target player's|target opponent's|an opponent's|"
    r"each player's|each opponent's|defending player's|the player's|the owner's)"
)
