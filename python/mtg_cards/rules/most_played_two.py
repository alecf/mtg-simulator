"""More lines of cards that are played a great deal and say something that no other card does.

Each is read as a whole, word for word, like those of `most_played`.
"""

import re

from ..parse import Parser, Refused, Text, line_rule, listing, rule

CARD_TYPES = ("Artifact", "Battle", "Creature", "Enchantment", "Instant", "Kindred", "Planeswalker", "Sorcery")  # fmt: skip
CREATURE = "Type(Creature)"
MINE = "ControlledBy(You)"
ENTERS = "Moves(what: [This], to: Battlefield)"
#: Not the ability that is resolving.
OTHERS = 'Not(Where(IsResolving(Slot("candidate"))))'
LOCKED = 'Where(Compare(UnlockedDoors(Slot("candidate")), Lt, N(2)))'
DIES = "Moves(what: [This], from: Battlefield, to: Graveyard)"


def aim(t: Text, target: str) -> None:
    """The one target of what is read as a whole."""
    if t.targets:
        raise Refused("another target")
    t.targets.append(target)
    t.players.append(False)


# ---- Casting ----


@rule(r"exile the top eight cards of your library\. You may put a land card from among them onto the battlefield\. Until end of turn, for each nonland card type, you may cast a spell of that type from among the exiled cards without paying its mana cost")  # fmt: skip
def augury(t: Text, m: re.Match[str]) -> list[str]:
    """A spell of several types uses up one of these permissions, whichever its caster likes."""
    if t.targets:
        raise Refused(m[0])
    those = 'Among(Slot("those"))'
    each = [
        f"MayPlayFrom(from: Exile, what: [{those}, Not(Type(Land)), Type({kind})], once: true, "
        "any_turn: true, paying: Some([]))"
        for kind in CARD_TYPES
    ]
    return [
        'Move(what: Top(count: N(8)), to: Exile, slot: "those")',
        f'Choose(from: [In(Exile), {those}, Type(Land)], min: N(0), slot: "land")',
        'Move(what: Slot("land"), to: Battlefield)',
        f"Rules(rules: {listing(each)})",
    ]


@rule(r"change the text of that creature by replacing all instances of one creature type with Vampire")  # fmt: skip
def all_vampires(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 612.1, 612.2]"""
    what = t.pronoun("that creature")
    return [
        f'ChangeText(what: {what}, kinds: [CreatureType], to: Subtype("Vampire"), until: Forever)'
    ]


@rule(r"counter target loyalty ability of a planeswalker")
def no_loyalty(t: Text, m: re.Match[str]) -> list[str]:
    aim(t, "(what: [In(Stack), LoyaltyAbility, SourceIs([Type(Planeswalker)])])")
    return ["Counter(Target(0))"]


@line_rule(r"Whenever you cast an Eldrazi spell, you may pay \{C\}\{C\}\. If you do, copy all spells you control, then copy all other activated and triggered abilities you control\. You may choose new targets for the copies\.")  # fmt: skip
def copy_everything(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 707.10]"""
    spells = f"All([In(Stack), Spell, {MINE}])"
    others = f"All([In(Stack), OneOf([ActivatedAbility, TriggeredAbility]), {MINE}, {OTHERS}])"
    does = f"Copy(what: {spells}, new_targets: true), Copy(what: {others}, new_targets: true)"
    pay = f'MayPay(cost: [Mana("{{C}}{{C}}")], then: [{does}])'
    when = 'Casts(who: You, what: [Subtype("Eldrazi")])'
    return [f"Triggered(when: {when}, body: (effects: [{pay}]))"]


@rule(r"Choose target nonlegendary creature\. The next time one or more creatures or planeswalkers enter this turn, they enter as copies of the chosen creature")  # fmt: skip
def reflection(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 614.1c, 707.5]"""
    aim(t, f"(what: [{CREATURE}, Not(Supertype(Legendary))])")
    enter = "Enter(what: [OneOf([Type(Creature), Type(Planeswalker)])])"
    return [
        f"Rules(rules: [Replace(would: {enter}, next: Time, does: [CopyOf(of: Target(0))])])"
    ]


# ---- Mana ----


@line_rule(r"\{1\}, \{T\}: Put a charge counter on ~\. Note the type of mana spent to pay this activation cost\. Activate only if there are no charge counters on ~\.")  # fmt: skip
def charged(p: Parser, m: re.Match[str]) -> list[str]:
    note = 'ChooseWord(from: ManaSpent, slot: "mana"), LinkAnew("mana")'
    put = 'PutCounters(kind: "charge", on: This)'
    none = 'Is(This, [Not(HasCounter("charge"))])'
    return [
        f'Activated(cost: [Mana("{{1}}"), Tap], only_if: {none}, body: (effects: [{put}, {note}]))'
    ]


@line_rule(r"\{T\}, Remove a charge counter from ~: Add one mana of ~'s last noted type\.")
def discharged(p: Parser, m: re.Match[str]) -> list[str]:
    cost = 'Tap, RemoveCounters(kinds: ["charge"])'
    return [f'Activated(cost: [{cost}], body: (effects: [AddManaOf(choices: Chosen("mana"))]))']


@line_rule(r"Mana abilities of ~ cost an additional 1 life to activate\.")
def life_for_mana(p: Parser, m: re.Match[str]) -> list[str]:
    return ["CostChange(of: Abilities(of: [This], only_mana: true), by: More([Life(N(1))]))"]


@line_rule(r"\{T\}: Add \{G\}\. When you spend this mana to cast a Dragon creature spell, it enters with an additional \+1/\+1 counter on it and gains hexproof until your next turn\.")  # fmt: skip
def dragon_mana(p: Parser, m: re.Match[str]) -> list[str]:
    """The spell gains it, and the permanent that it becomes keeps it. [CR 400.7a, 702.11b]"""
    enters = 'Replace(would: Enter(what: [Among(Triggering)]), next: Time, does: [Counters(kind: "+1/+1")])'
    does = [
        f"Rules(rules: [{enters}], until: Forever)",
        "Lasting(what: Triggering, does: [Gain([Keyword(Hexproof)])], until: NextTurn(You))",
    ]
    on = f'Cast([Subtype("Dragon"), {CREATURE}])'
    spent = f"when_spent: (on: {on}, body: (effects: {listing(does)}))"
    return [
        f"Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Green]), {spent})]))"
    ]


@line_rule(r"\{1\}\{U\}, \{T\}, Exile seven cards from your graveyard: Add \{U\}\. When you spend this mana to cast a spell or activate an ability, copy that spell or ability\. You may choose new targets for the copy\.")  # fmt: skip
def palace_mana(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 106.6, 707.10]"""
    what = "Each([Those(Triggering, [Spell]), TriggeringOther])"
    on = "AnyOf([Cast([]), Activate([])])"
    spent = f"when_spent: (on: {on}, body: (effects: [Copy(what: {what}, new_targets: true)]))"
    cost = 'Mana("{1}{U}"), Tap, Exile(what: [In(Graveyard), OwnedBy(You)], count: N(7))'
    return [
        f"Activated(cost: [{cost}], body: (effects: [AddManaOf(choices: These([Blue]), {spent})]))"
    ]


# ---- Abilities ----


@line_rule(r"The first activated ability you activate during your turn that targets a creature you control costs \{2\} less to activate\.")  # fmt: skip
def first_aimed(p: Parser, m: re.Match[str]) -> list[str]:
    of = f"Abilities(activated_by: You, targets: [{CREATURE}, {MINE}], first: true)"
    return [f'CostChange(of: {of}, by: Less(mana: "{{2}}"), only_if: TurnOf(You))']


@line_rule(r"\{T\}: Draw a card\. Activate only if you've paid or lost four or more \{E\} this turn\.")  # fmt: skip
def spent_energy(p: Parser, m: re.Match[str]) -> list[str]:
    """Paying them is losing them, too. [CR 107.14]"""
    lost = 'HowMuch(when: CountersRemoved(kind: "energy", what: [Among(You)]))'
    cond = f"Compare({lost}, Ge, N(4))"
    return [f"Activated(cost: [Tap], only_if: {cond}, body: (effects: [Draw(who: You)]))"]


@line_rule(r"Whenever you attack with creatures with total power (\d+) or greater, (.+)")
def strong_attack(p: Parser, m: re.Match[str]) -> list[str]:
    when = f"AttacksWith(who: You, power: {m[1]})"
    return [f"Triggered(when: {when}, body: {Text(p).body(m[2])})"]


@line_rule(r"Whenever you sacrifice a nontoken Elemental, create a token that's a copy of it\. The token gains haste until end of turn\. At the beginning of your next end step, sacrifice it unless you pay \{W\}\{U\}\{B\}\{R\}\{G\}\.")  # fmt: skip
def limitless(p: Parser, m: re.Match[str]) -> list[str]:
    made = 'Slot("made")'
    gone = f"Sacrifice(who: You, what: [Among({made})], count: N(1000))"
    pay = f'MayPay(cost: [Mana("{{W}}{{U}}{{B}}{{R}}{{G}}")], or_else: [{gone}])'
    later = "Step(step: End, whose: You)"
    does = [
        'Create(token: CopyOf(of: Triggering), slot: "made")',
        f"Lasting(what: {made}, does: [Gain([Keyword(Haste)])])",
        f"Delayed(next: true, ability: (when: {later}, body: (effects: [{pay}])))",
    ]
    when = 'Sacrifices(who: You, what: [Not(Token), Subtype("Elemental")])'
    return [f"Triggered(when: {when}, body: (effects: {listing(does)}))"]


@line_rule(r"When ~ dies, you may pay \{X\}\. If you do, return another target Zombie creature card with mana value X from your graveyard to the battlefield\.")  # fmt: skip
def relentless(p: Parser, m: re.Match[str]) -> list[str]:
    """Whoever chooses the target chooses X with it, and pays as this resolves."""
    target = f'(what: [In(Graveyard), OwnedBy(You), {CREATURE}, Subtype("Zombie"), Other])'
    pay = "MayPay(cost: [Generic(ManaValue(Target(0)))], then: [Move(what: Target(0), to: Battlefield)])"
    return [f"Triggered(when: {DIES}, body: (targets: [{target}], effects: [{pay}]))"]


@line_rule(r"\{T\}: Until end of turn, target creature gains \"If ~ would deal combat damage to a player, prevent that damage\. ~'s controller and that player each draw half that many cards, rounded down\.\"")  # fmt: skip
def dialogue(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 121.2, 615.5]"""
    many = 'Half(of: Stored("prevented"))'
    draw = f"Draw(who: Each([You, TriggeringPlayer]), count: {many})"
    would = "Damage(by: [This], to: [Player], combat: Some(true))"
    has = f"Replace(would: {would}, does: [Prevent(None), Also([{draw}])])"
    does = f"Lasting(what: Target(0), does: [Gain([{has}])])"
    return [f"Activated(cost: [Tap], body: (targets: [(what: [{CREATURE}])], effects: [{does}]))"]


@line_rule(r"Equipped creature has \"\{1\}\{R\}, \{T\}, Unattach ([^:\"]+): It deals 3 damage to any target\. Return \1 to its owner's hand\.\"")  # fmt: skip
def thrown(p: Parser, m: re.Match[str]) -> list[str]:
    """The Equipment is what deals the damage, by the ruling."""
    if m[1] not in ("~", "Toralf's Hammer"):
        raise Refused(m[0])
    cost = 'Mana("{1}{R}"), Tap, Unattach(Giver)'
    does = "Damage(source: Giver, to: Target(0), amount: N(3)), Move(what: Giver, to: Hand)"
    ability = f"Activated(cost: [{cost}], body: (targets: [(what: [AnyTarget])], effects: [{does}]))"  # fmt: skip
    return [f"Static(what: [Among(Host(This))], does: [Gain([{ability}])])"]


# ---- Entering ----


@line_rule(r"As ~ enters, you may exchange (?:his|her|its|their) text box and another creature's\.")
def other_words(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 612.5, 614.1c, 701.12h]"""
    choose = f'Choose(from: [{CREATURE}, Other], min: N(0), slot: "it")'
    return [f'Replace(would: Enter(), does: [First([{choose}, Change([ExchangeText(Slot("it"))])])])']  # fmt: skip


@line_rule(r"You may have ~ enter as a copy of any creature on the battlefield, except if ~ was embalmed, the token has no mana cost, it's white, and it's a Zombie in addition to its other types\.")  # fmt: skip
def many_faces(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.128b, 707.9b]"""
    zombie = 'Is([Colors(colors: [White]), Subtypes(types: ["Zombie"], keep: true)])'
    out = []
    for cond, more in (("Not(Is(This, [Designated(Embalmed)]))", ""), ("Is(This, [Designated(Embalmed)])", f", except: [NoManaCost, {zombie}]")):  # fmt: skip
        choose = f'Choose(from: [{CREATURE}], min: N(0), slot: "it")'
        copy = f'Change([CopyOf(of: Slot("it"){more})])'
        out.append(f"Replace(would: Enter(), only_if: {cond}, does: [First([{choose}, {copy}])])")
    return out


@line_rule(r"When ~ enters, return an enchantment card from your graveyard to your hand or unlock a locked door of a Room you control\.")  # fmt: skip
def dancers(p: Parser, m: re.Match[str]) -> list[str]:
    """One that can be done, if only one can. [CR 608.2d]"""
    card = "[In(Graveyard), OwnedBy(You), Type(Enchantment)]"
    room = f'[In(Battlefield), Subtype("Room"), {MINE}, {LOCKED}]'
    back = f'Choose(from: {card}, slot: "card"), Move(what: Slot("card"), to: Hand)'
    door = f'Choose(from: {room}, slot: "room"), Door(what: Slot("room"), unlock: true)'
    either = 'ChooseWord(from: Named(["return a card", "unlock a door"]), slot: "way")'
    ask = f'{either}, If(cond: Chose("way", "return a card"), then: [{back}], or_else: [{door}])'
    does = f"If(cond: AllOf([Exists({card}), Exists({room})]), then: [{ask}], or_else: [{back}, {door}])"  # fmt: skip
    return [f"Triggered(when: {ENTERS}, body: (effects: [{does}]))"]


@line_rule(r"When you cast this spell, for each opponent, choose a creature that player controls\. Create a token that's a copy of one of those creatures, except its power is equal to the total power of those creatures, its toughness is equal to the total toughness of those creatures, and it's a colorless Eldrazi creature\.")  # fmt: skip
def anomaly(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 707.9b]"""
    those = 'Slot("those")'
    pick = f'Choose(from: [In(Battlefield), {CREATURE}, ControlledBy(Slot("they"))], slot: "it")'
    each = f'ForEach(what: Opponents, slot: "they", do: [{pick}, Note(what: Each([{those}, Slot("it")]), slot: "those")])'
    like = [
        f"Base(power: Power({those}), toughness: Toughness({those}))",
        "Colors(colors: [])",
        "CardTypes(types: [Creature])",
        'Subtypes(types: ["Eldrazi"])',
    ]
    does = [
        each,
        f'Choose(from: [Among({those})], slot: "one")',
        f'Create(token: CopyOf(of: Slot("one"), except: [Is({listing(like)})]))',
    ]
    return [f"Triggered(when: Casts(who: You, what: [This]), zone: Stack, body: (effects: {listing(does)}))"]


# ---- Combat ----


@rule(r"remove all attacking creatures from combat and untap them\. After this phase, there is an additional combat phase\. Each of those creatures attacks that combat if able\. They can't attack you or planeswalkers you control that combat")  # fmt: skip
def gambit(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 500.8, 506.4, 508.1c, 508.1d]"""
    if t.targets:
        raise Refused(m[0])
    those = 'Among(Slot("those"))'
    me = f"Each([You, All([Type(Planeswalker), {MINE}])])"
    rules = f"Must(what: Attack(what: [{those}])), Cant(what: Attack(what: [{those}], whom: {me}))"
    return [
        f'Note(what: All([{CREATURE}, Attacking]), slot: "those")',
        'RemoveFromCombat(Slot("those"))',
        'Untap(Slot("those"))',
        "Extra(what: [Combat])",
        f"Rules(rules: [{rules}], until: DuringNextPhase)",
    ]


@line_rule(r"~ can't be blocked unless all creatures defending player controls block it\.")
def by_all_or_none(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 509.1b]"""
    return ["Cant(what: BeBlockedByFewerThanAll([This]))"]


# ---- Equipment and counters ----


@line_rule(r"Equipped permanent isn't a planeswalker and is a creature in addition to its other types\.")  # fmt: skip
def pacified(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 205.1b, 301.5c]"""
    does = "LoseCardTypes([Planeswalker]), CardTypes(types: [Creature], keep: true)"
    return [f"Static(what: [Among(Host(This))], does: [{does}])"]


@line_rule(r"\{T\}: Move a counter of each kind not on ~ from another target permanent you control onto ~\.")  # fmt: skip
def one_of_each(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 122.5]"""
    move = "MoveCounters(count: N(1), from: Target(0), onto: This, lacking: true)"
    return [f"Activated(cost: [Tap], body: (targets: [(what: [Other, {MINE}])], effects: [{move}]))"]  # fmt: skip


@line_rule(r"\{U\}, \{T\}: Move one or more counters from ~ onto another target permanent you control\. If you do, draw a card\.")  # fmt: skip
def river_gifts(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 122.5]"""
    does = [
        'Remember(slot: "before", value: AllCounters(This))',
        'If(cond: Compare(Stored("before"), Ge, N(1)), then: ['
        'ChooseNumber(min: 1, max: Stored("before"), slot: "n"), '
        'MoveCounters(count: Stored("n"), from: This, onto: Target(0)), '
        'If(cond: Compare(AllCounters(This), Lt, Stored("before")), then: [Draw(who: You)])])',
    ]
    return [
        f'Activated(cost: [Mana("{{U}}"), Tap], body: (targets: [(what: [Other, {MINE}])], effects: {listing(does)}))'
    ]


# ---- Companions ----


@line_rule(r"Companion — Your starting deck contains at least twenty cards more than the minimum deck size\.")  # fmt: skip
def sky_nomad(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Companion(larger: 20)"]


@line_rule(r"When ~ enters, exile any number of other nonland permanents you own and control\. Return those cards to the battlefield at the beginning of the next end step\.")  # fmt: skip
def all_blink(p: Parser, m: re.Match[str]) -> list[str]:
    """Not targeted. They return under their owner's control, who is the same player. [CR 603.7]"""
    from_ = f"[In(Battlefield), Other, Not(Type(Land)), OwnedBy(You), {MINE}]"
    back = 'Move(what: Slot("gone"), to: Battlefield, under: Owner)'
    does = [
        f'Choose(from: {from_}, min: N(0), max: Count(All({from_})), slot: "those")',
        'Move(what: Slot("those"), to: Exile, slot: "gone")',
        f"Delayed(next: true, ability: (when: Step(step: End, whose: Players), body: (effects: [{back}])))",
    ]
    return [f"Triggered(when: {ENTERS}, body: (effects: {listing(does)}))"]


@rule(r"turn a face-down creature you control face up")
def one_face_up(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 708.8]"""
    return [
        f'Choose(from: [In(Battlefield), {CREATURE}, FaceDown, {MINE}], slot: "hidden")',
        'TurnFaceUp(Slot("hidden"))',
    ]


@line_rule(r"Whenever one or more creatures you control become the target of an activated ability, (.+?)( This ability triggers only once each turn\.)?")  # fmt: skip
def aimed_at_mine(p: Parser, m: re.Match[str]) -> list[str]:
    when = f"Targeted(what: [In(Battlefield), {CREATURE}, {MINE}], by: [ActivatedAbility])"
    often = "per_turn: 1, " if m[2] else ""
    return [f"Triggered(when: {when}, together: true, {often}body: {Text(p).body(m[1])})"]
