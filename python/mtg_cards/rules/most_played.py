"""Lines of cards that are played a great deal and say something that no other card does.

Each is read as a whole, word for word.
"""

import re

from ..parse import Parser, Text, line_rule, listing, rule
from .choices_latest import EXILES

#: What can be on the battlefield, apart from lands.
SPELL_TYPES = ("Artifact", "Creature", "Enchantment", "Planeswalker", "Battle")
MANA = ("White", "Blue", "Black", "Red", "Green", "Colorless")
STEP = "Step(step: {}, whose: Players)"


# ---- Entering as a copy ----


@line_rule(r"As ~ enters, you may have it become a copy of any creature on the battlefield until end of turn, except it has haste\.")  # fmt: skip
def copy_for_now(p: Parser, m: re.Match[str]) -> list[str]:
    """It is itself again afterwards, without entering again. [CR 611.2, 707.4]"""
    copy = 'CopyOf(of: Slot("it"), except: [Is([Gain([Keyword(Haste)])])], until: EndOfTurn)'
    choose = 'Choose(from: [Type(Creature)], min: N(0), slot: "it")'
    return [f"Replace(would: Enter(), does: [First([{choose}, Change([{copy}])])])"]


@line_rule(r"You may have ~ enter as a copy of another creature you control, except it has ~'s other abilities\.")  # fmt: skip
def with_its_own(p: Parser, m: re.Match[str]) -> list[str]:
    choose = 'Choose(from: [Type(Creature), ControlledBy(You), Other], min: N(0), slot: "it")'
    copy = 'CopyOf(of: Slot("it"), except: [OtherAbilities])'
    return [f"Replace(would: Enter(), does: [First([{choose}, Change([{copy}])])])"]


# ---- Casting and playing ----


@line_rule(r"While an opponent is searching their library, they exile each card they find\. You may play those cards for as long as they remain exiled, and you may spend mana as though it were mana of any color to cast them\.")  # fmt: skip
def found_for_you(p: Parser, m: re.Match[str]) -> list[str]:
    play = 'MayPlay(what: Slot("it"), name: "found by agents")'
    mana = 'AnyMana(of: Some(Spells(cast_by: Some(You), paid: Some("found by agents"))), colors_only: true)'
    does = [
        'Move(what: Triggering, to: Exile, slot: "it")',
        f"Rules(rules: [{play}, {mana}], until: Forever)",
    ]
    return [f"Replace(would: Find(who: Opponents), does: [Do({listing(does)})])"]


@line_rule(r"During each of your turns, you may play a land and cast a permanent spell of each permanent type from your graveyard\.")  # fmt: skip
def one_of_each_type(p: Parser, m: re.Match[str]) -> list[str]:
    """One permission for each type, and which of them is used is chosen. [CR 110.4, 601.3]"""
    one = "MayPlayFrom(from: Graveyard, what: [{}], once: true)"
    spells = [one.format(f"Type({t}), Not(Type(Land))") for t in SPELL_TYPES]
    return [one.format("Type(Land)"), *spells]


@rule(r"until end of turn, you may cast instant and sorcery spells from any graveyard\. If a spell cast this way would be put into a graveyard, exile it instead")  # fmt: skip
def from_any_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    what = "[OneOf([Type(Instant), Type(Sorcery)])]"
    return [f"Rules(rules: [MayPlayFrom(from: Graveyard, whose: Players, what: {what}, {EXILES})])"]


@line_rule(r"The first spell you cast each turn that mana from a Treasure was spent to cast has cascade\.")  # fmt: skip
def treasure_cascade(p: Parser, m: re.Match[str]) -> list[str]:
    """The first of those, whatever was cast before without a Treasure. [CR 702.85a]"""
    paid = 'Where(Compare(SpentFrom(of: Slot("candidate"), from: [Subtype("Treasure")]), Ge, N(1)))'
    first = (
        f'Where(Compare(EarlierCasts(of: Slot("candidate"), who: You, what: [{paid}]), Eq, N(0)))'
    )
    what = f"[In(Stack), Spell, ControlledBy(You), WasCast(You), {paid}, {first}]"
    return [f"Static(what: {what}, does: [Gain([Keyword(Cascade)])])"]


@line_rule(r"If you would copy a spell one or more times, instead copy it that many times plus an additional time\. You may choose new targets for the additional copy\.")  # fmt: skip
def one_more_copy(p: Parser, m: re.Match[str]) -> list[str]:
    return ["MoreCopies"]


# ---- Mana ----


@line_rule(r"\{T\}: Add four mana of the chosen color\. Spend this mana only to cast monocolored spells of that color\.")  # fmt: skip
def for_one_color(p: Parser, m: re.Match[str]) -> list[str]:
    only = 'Cast([ColorCount(Eq, N(1)), Chosen("color")])'
    add = f'AddManaOf(choices: Chosen("color"), count: N(4), only: [{only}])'
    return [f"Activated(cost: [Tap], body: (effects: [{add}]))"]


@line_rule(r"\{3\}, \{T\}: Draw two cards\. Spend only mana of the chosen color to activate this ability\.")  # fmt: skip
def with_one_color(p: Parser, m: re.Match[str]) -> list[str]:
    draw = "body: (effects: [Draw(who: You, count: N(2))])"
    return [f'Activated(cost: [Mana("{{3}}"), Tap], {draw}, only_mana: "color")']


@line_rule(r"\{3\}, \{T\}: Double the amount of each type of unspent mana you have\.")
def double_mana(p: Parser, m: re.Match[str]) -> list[str]:
    """As much of each as there is, once the cost has been paid. [CR 701.10f]"""
    each = [f"AddManaOf(choices: These([{t}]), count: Unspent({t}, You))" for t in MANA]
    return [f'Activated(cost: [Mana("{{3}}"), Tap], body: (effects: {listing(each)}))']


@line_rule(r"~ has all activated abilities of all creatures your opponents control\. You may spend mana as though it were mana of any color to activate those abilities\.")  # fmt: skip
def abilities_of_theirs(p: Parser, m: re.Match[str]) -> list[str]:
    gain = "GainActivated(All([Type(Creature), ControlledBy(Opponents)]))"
    return [
        f"Static(what: [This], does: [{gain}])",
        "AnyMana(of: Some(OwnGiven), colors_only: true)",
    ]


# ---- Turns ----


@line_rule(r"When you cast this spell, you gain control of target opponent during that player's next turn\. After that turn, that player takes an extra turn\.")  # fmt: skip
def their_next_turn(p: Parser, m: re.Match[str]) -> list[str]:
    body = (
        "(targets: [(what: [Opponent])], effects: [ControlNextTurn(who: Target(0), extra: true)])"
    )
    return [f"Triggered(when: Casts(who: You, what: [This]), zone: Stack, body: {body})"]


# ---- Triggers of triggers ----


@line_rule(r"Whenever a creature you control attacking causes a triggered ability of that creature to trigger, put a quest counter on ~\. Then if it has four or more quest counters on it, you may copy that ability\. You may choose new targets for the copy\.")  # fmt: skip
def copy_firebending(p: Parser, m: re.Match[str]) -> list[str]:
    when = "TriggersOwn(Attacks(what: [Type(Creature), ControlledBy(You)]))"
    then = "May(then: [Copy(what: Triggering, new_targets: true)])"
    quest = 'Compare(Counters("quest", This), Ge, N(4))'
    does = [
        'PutCounters(on: This, kind: "quest", count: N(1))',
        f"If(cond: {quest}, then: [{then}])",
    ]
    return [f"Triggered(when: {when}, body: (effects: {listing(does)}))"]


@line_rule(r"Whenever a creature entering under an opponent's control causes a triggered ability of that creature to trigger, you may copy that ability\. You may choose new targets for the copy\.")  # fmt: skip
def copy_theirs(p: Parser, m: re.Match[str]) -> list[str]:
    when = "TriggersOwn(Moves(what: [Type(Creature), ControlledBy(Opponents)], to: Battlefield))"
    then = "May(then: [Copy(what: Triggering, new_targets: true)])"
    return [f"Triggered(when: {when}, body: (effects: [{then}]))"]


@line_rule(r"If a creature dying causes a triggered ability of ~ or an emblem you own to trigger, that ability triggers an additional time\.")  # fmt: skip
def deaths_count_twice(p: Parser, m: re.Match[str]) -> list[str]:
    dying = "Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard)"
    of = "[OneOf([This, AllOf([Emblem, OwnedBy(You)])])]"
    return [f"TriggersAgain(when: {dying}, of: {of})"]


# ---- Tokens ----


@line_rule(r"Whenever ~ attacks, choose target creature you control, then roll a d20\.\n1—14 \| Create a tapped and attacking token that's a copy of that creature, except it's not legendary and it has \"At end of combat, exile this token\.\"\n15—20 \| Create one of those tokens\. You may roll again\.")  # fmt: skip
def delina(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 706.3c]"""
    exile = f"Triggered(when: {STEP.format('EndCombat')}, body: (effects: [Move(what: This, to: Exile)]))"
    but = f"except: [Is([Supertypes(lose: [Legendary]), Gain([{exile}])])]"
    create = f"Create(token: CopyOf(of: Target(0), {but}), tapped: true, combat: Attacking())"
    again = 'May(then: [Note(what: You, slot: "again")])'
    rows = f"[(from: 1, to: 14, does: [{create}]), (from: 15, to: 20, does: [{create}, {again}])]"
    does = [
        'Note(what: Each([]), slot: "again")',
        'RollDice(sides: 20, slot: "roll")',
        f'Table(of: Stored("roll"), rows: {rows})',
    ]
    process = f'Process(does: {listing(does)}, again: Compare(Count(Slot("again")), Ge, N(1)))'
    target = "(what: [Type(Creature), ControlledBy(You)])"
    return [
        f"Triggered(when: Attacks(what: [This]), body: (targets: [{target}], effects: [{process}]))"
    ]


@line_rule(r'Whenever a nontoken Equipment you control enters, create a token that\'s a copy of it, except it has "~\'s equip abilities cost \{2\} less to activate\." Sacrifice that token at the beginning of the next upkeep\.')  # fmt: skip
def another_weapon(p: Parser, m: re.Match[str]) -> list[str]:
    less = 'CostChange(of: Abilities(of: [This], word: Equip), by: Less(mana: "{2}"))'
    token = f"CopyOf(of: Triggering, except: [Is([Gain([{less}])])])"
    gone = 'Sacrifice(who: You, what: [Among(Slot("made"))], count: N(1000))'
    does = [
        f'Create(token: {token}, slot: "made")',
        f"Delayed(ability: (when: {STEP.format('Upkeep')}, body: (effects: [{gone}])))",
    ]
    when = 'Moves(what: [Subtype("Equipment"), Not(Token), ControlledBy(You)], to: Battlefield)'
    return [f"Triggered(when: {when}, body: (effects: {listing(does)}))"]


@line_rule(r"\{2\}, \{T\}: Choose target enchantment you control that doesn't have the same name as another permanent you control\. Create a token that's a copy of it, except it isn't legendary\. If the token is an Aura, untap ~, then scry 2\. Activate only as a sorcery\.")  # fmt: skip
def the_only_one(p: Parser, m: re.Match[str]) -> list[str]:
    it = 'Slot("candidate")'
    like = f"[In(Battlefield), ControlledBy(You), NameOf({it}), Not(Among({it}))]"
    target = f"(what: [Type(Enchantment), ControlledBy(You), Where(Not(Exists({like})))])"
    copy = "CopyOf(of: Target(0), except: [Is([Supertypes(lose: [Legendary])])])"
    aura = 'Is(Slot("made"), [Subtype("Aura")])'
    does = [
        f'Create(token: {copy}, slot: "made")',
        f"If(cond: {aura}, then: [Untap(This), Act(act: Scry, count: N(2))])",
    ]
    body = f"(targets: [{target}], effects: {listing(does)})"
    return [f'Activated(cost: [Mana("{{2}}"), Tap], sorcery_speed: true, body: {body})']


# ---- Spells ----


@line_rule(r"Proliferate, then choose any number of permanents you control that had a counter put on them this way\. Those permanents phase out\.")  # fmt: skip
def counted_and_gone(p: Parser, m: re.Match[str]) -> list[str]:
    got = '[Among(Slot("got")), In(Battlefield), ControlledBy(You)]'
    does = [
        'Act(act: Proliferate, slot: "got")',
        f'Choose(from: {got}, min: N(0), max: N(1000), slot: "out")',
        'Phase(out: Slot("out"))',
    ]
    return [f"Spell(effects: {listing(does)})"]


@line_rule(r"Turn target creature face down\. It's a 2/2 Cyberman artifact creature\.")
def cybermen(p: Parser, m: re.Match[str]) -> list[str]:
    being = [
        "CardTypes(types: [Artifact, Creature])",
        'Subtypes(types: ["Cyberman"])',
        "Base(power: N(2), toughness: N(2))",
    ]
    down = f"TurnFaceDownAs(what: Target(0), being: {listing(being)})"
    return [f"Spell(targets: [(what: [Type(Creature)])], effects: [{down}])"]


@line_rule(r"Choose target spell or ability with one or more targets\. Roll a d20 and add the greatest power among creatures you control\.\n1—14 \| You may choose new targets for that spell or ability\.\n15\+ \| You may choose new targets for that spell or ability\. Then copy it\. You may choose new targets for the copy\.")  # fmt: skip
def reversal(p: Parser, m: re.Match[str]) -> list[str]:
    plus = "Highest(Power, All([Type(Creature), ControlledBy(You)]))"
    new = "ChangeTargets(what: Target(0), how: New)"
    copy = "Copy(what: Target(0), new_targets: true)"
    rows = f"[(from: 1, to: 14, does: [{new}]), (from: 15, does: [{new}, {copy}])]"
    does = [
        f'RollDice(sides: 20, plus: {plus}, slot: "roll")',
        f'Table(of: Stored("roll"), rows: {rows})',
    ]
    return [f"Spell(targets: [(what: [In(Stack), TargetCount(Ge, 1)])], effects: {listing(does)})"]
