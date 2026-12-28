"""Lines of cards that are played a great deal and say something that no other card does.

Each is read as a whole, word for word.
"""

import re

from ..parse import Parser, Refused, Text, line_rule, listing, rule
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


# ---- Counters ----

ANOTHER = 'PutCounters(kind: "=kind", count: N(1), on: Target(0))'


def any_counter(where: str = "Target(0)") -> str:
    return f'ChooseWord(from: CountersOn({where}), slot: "kind")'


@rule(r"choose a counter on target permanent( or player)?\. (?:Put an additional|Give that permanent(?: or player)? another) counter of that kind(?: on that permanent)?")  # fmt: skip
def one_more_counter(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 122.1]"""
    if t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [OneOf([In(Battlefield), Player])])" if m[1] else "(what: [])")
    t.players.append(False)
    return [any_counter(), ANOTHER]


@rule(r"choose a counter on target permanent or suspended card\. Remove that counter from that permanent or card or put another of those counters on it")  # fmt: skip
def clockspinning(t: Text, m: re.Match[str]) -> list[str]:
    waits = 'AllOf([In(Exile), Has(Suspend), HasCounter("time")])'
    t.targets.append(f"(what: [OneOf([In(Battlefield), {waits}])])")
    t.players.append(False)
    less = 'RemoveCounters(kind: "=kind", count: N(1), from: Target(0))'
    return [
        any_counter(),
        'ChooseWord(from: Named(["remove", "put"]), slot: "way")',
        f'If(cond: Chose("way", "remove"), then: [{less}], or_else: [{ANOTHER}])',
    ]


@rule(r"put ~'s counters on that creature and attach an Equipment that was attached to ~ to that creature")  # fmt: skip
def all_that_zack_had(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 608.2h]"""
    if len(t.targets) != 1:
        raise Refused(m[0])
    from_ = '[Among(AttachedTo(This)), In(Battlefield), Subtype("Equipment")]'
    return [
        "SameCounters(of: This, on: Target(0))",
        f'Choose(from: {from_}, slot: "worn")',
        'Attach(what: Slot("worn"), to: Target(0))',
    ]


@line_rule(r"Whenever an enchanted creature dies, draw a card for each Aura you controlled that was attached to it\.")  # fmt: skip
def auras_it_had(p: Parser, m: re.Match[str]) -> list[str]:
    when = 'Moves(what: [Type(Creature), Among(Host(All([Subtype("Aura")])))], from: Battlefield, to: Graveyard)'
    those = 'Those(AttachedTo(Triggering), [Subtype("Aura"), ControlledBy(You)])'
    return [f"Triggered(when: {when}, body: (effects: [Draw(who: You, count: Count({those}))]))"]


@line_rule(r"Whenever ~ attacks, for each creature you control with power greater than that creature's base power, put a number of \+1/\+1 counters on that creature equal to the difference\.")  # fmt: skip
def as_much_again(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 208.4b]"""
    more = 'Sum([Power(Slot("them")), Times(-1, BasePower(Slot("them")))])'
    on = "All([Type(Creature), ControlledBy(You), Pumped])"
    put = f'PutCounters(kind: "+1/+1", count: {more}, on: {on})'
    return [f"Triggered(when: Attacks(what: [This]), body: (effects: [{put}]))"]


@line_rule(r"At the beginning of each end step, if you gained life this turn, distribute up to that many \+1/\+1 counters among any number of other target creatures\.")  # fmt: skip
def life_to_counters(p: Parser, m: re.Match[str]) -> list[str]:
    """How many there will be is announced with the targets. [CR 601.2d, 603.3d]"""
    gained = "GainsLife(who: You)"
    many = f"HowMuch(when: {gained})"
    target = f"(what: [Type(Creature), Other], min: N(0), max: {many}, divide: {many}, up_to: true)"
    put = 'PutCounters(kind: "+1/+1", count: Divided, on: Target(0))'
    return [
        f"Triggered(when: {STEP.format('End')}, only_if: Happened(when: {gained}), "
        f"body: (targets: [{target}], effects: [{put}]))"
    ]


# ---- X ----


@line_rule(r"Whenever you cast a permanent spell with a mana cost that contains \{X\}, double the value of X\.")  # fmt: skip
def twice_x(p: Parser, m: re.Match[str]) -> list[str]:
    what = "[Not(OneOf([Type(Instant), Type(Sorcery)])), HasX]"
    return [
        f"Triggered(when: Casts(who: You, what: {what}), body: (effects: [DoubleX(Triggering)]))"
    ]


@line_rule(r"Whenever you cast an instant or sorcery spell or activate an ability, if that spell's mana cost or that ability's activation cost contains \{X\}, copy that spell or ability\. You may choose new targets for the copy\.")  # fmt: skip
def copy_with_x(p: Parser, m: re.Match[str]) -> list[str]:
    """What is activated is the other party to that, and its source is what it is about."""
    when = "AnyOf([Casts(who: You, what: [OneOf([Type(Instant), Type(Sorcery)])]), Activates(who: You)])"
    it = "Each([Those(Triggering, [Spell]), TriggeringOther])"
    copy = f"Copy(what: {it}, new_targets: true)"
    return [f"Triggered(when: {when}, only_if: Is({it}, [HasX]), body: (effects: [{copy}]))"]


@line_rule(r"\{X\}\{X\}, \{T\}: Copy target activated or triggered ability you control X times\. You may choose new targets for the copies\. This ability can't be copied and X can't be 0\.")  # fmt: skip
def gogo(p: Parser, m: re.Match[str]) -> list[str]:
    target = "(what: [In(Stack), OneOf([ActivatedAbility, TriggeredAbility]), ControlledBy(You)])"
    copy = "Copy(what: Target(0), count: X, new_targets: true)"
    cost = '[Mana("{X}{X}"), Tap, XIs(Ge, N(1))]'
    body = f"(targets: [{target}], effects: [{copy}], uncopiable: true)"
    return [f"Activated(cost: {cost}, body: {body})"]


@line_rule(r"Draw X cards, where X is the greatest power among creatures you controlled as you cast this spell\. If this spell was cast from exile, you gain twice X life\.")  # fmt: skip
def as_strong_as_then(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 601.2i]"""
    power = "Highest(Power, All([Type(Creature), ControlledBy(You)]))"
    x = 'AsCast("power")'
    life = f"GainLife(who: You, amount: Times(2, {x}))"
    does = [
        f"Draw(who: You, count: {x})",
        f"If(cond: Is(This, [CastFrom(Exile)]), then: [{life}])",
    ]
    return [f'NotesNumber(name: "power", number: {power})', f"Spell(effects: {listing(does)})"]


# ---- What can't be done, and what is done anyway ----


@line_rule(r"When ~ enters, exchange control of ~ and up to one target creature an opponent controls\. If you don't or can't make an exchange, sacrifice ~\. This ability still resolves if its target becomes illegal\.")  # fmt: skip
def gilded_drake(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 608.2b, 701.12b]"""
    target = "(what: [Type(Creature), ControlledBy(Opponents)], min: N(0))"
    does = [
        'ExchangeControl(what: Each([This, Target(0)]), slot: "both")',
        'If(cond: Compare(Count(Slot("both")), Eq, N(0)), then: [Sacrifice(who: You, what: [This])])',
    ]
    body = f"(targets: [{target}], effects: {listing(does)}, always_resolves: true)"
    return [f"Triggered(when: Moves(what: [This], to: Battlefield), body: {body})"]


@line_rule(r"Creatures your opponents control can be the targets of spells and abilities as though they didn't have hexproof\. Ward abilities of those creatures don't trigger\.")  # fmt: skip
def nowhere_to_run(p: Parser, m: re.Match[str]) -> list[str]:
    """Anybody's spells and abilities. [CR 603.2f, 702.11e]"""
    theirs = "[Type(Creature), ControlledBy(Opponents)]"
    return [
        f"TargetAsThough(what: {theirs}, lacks: Hexproof, by: Players)",
        f"Cant(what: TriggerWord(word: Ward, of: {theirs}))",
    ]


@rule(r"spells you control can't be countered by blue or black spells this turn, and creatures you control can't be the targets of blue or black spells this turn")  # fmt: skip
def autumns_veil(t: Text, m: re.Match[str]) -> list[str]:
    by = "[Spell, OneOf([Color(Blue), Color(Black)])]"
    rules = [
        f"Cant(what: BeCounteredBy(what: [Spell, ControlledBy(You)], by: {by}))",
        f"Cant(what: BeTargeted(what: [In(Battlefield), Type(Creature), ControlledBy(You)], from: {by}))",
    ]
    return [f"Rules(rules: {listing(rules)})"]


@line_rule(r"\{1\}, \{T\}: Untap target creature that has an activated ability with \{T\} in its cost\.")  # fmt: skip
def magewright(p: Parser, m: re.Match[str]) -> list[str]:
    target = "(what: [Type(Creature), HasActivatedAbility(tap: true)])"
    body = f"(targets: [{target}], effects: [Untap(Target(0))])"
    return [f'Activated(cost: [Mana("{{1}}"), Tap], body: {body})']


# ---- Several at once ----


@line_rule(r"((?:.+ — )?Whenever one or more lands) enter under (an opponent's|your) control without being played, (.+)")  # fmt: skip
def unplayed_lands(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 305.4]"""
    out = p.abilities(f"{m[1]} enter under {m[2]} control, {m[3]}", False, False)
    if str(out).count("to: Battlefield), ") != 1:
        raise Refused(m[0])
    return [x.replace("to: Battlefield), ", "to: Battlefield, unplayed: true), ") for x in out]


PIRATES = 'Damage(source: [Subtype("Pirate"), ControlledBy(You)], to: [Opponent])'


@line_rule(r"Whenever one or more Pirates you control deal damage to your opponents, you create a Treasure token for each opponent dealt damage\.")  # fmt: skip
def malcolm(p: Parser, m: re.Match[str]) -> list[str]:
    """Once, however many players it is. [CR 603.2c]"""
    does = ["Create(count: Count(TriggeringPlayers), token: Named(Treasure))"]
    return [
        f"Triggered(when: {PIRATES}, together: true, to_all: true, body: (effects: {listing(does)}))"
    ]


@line_rule(r"Whenever one or more Pirates you control deal damage to your opponents, exile the top card of each of those opponents' libraries\. You may play those cards this turn, and you may spend mana as though it were mana of any color to cast those spells\.")  # fmt: skip
def breeches(p: Parser, m: re.Match[str]) -> list[str]:
    cast = 'Spells(cast_by: Some(You), what: [Among(Now(Slot("it")))])'
    does = [
        'Move(what: Top(of: TriggeringPlayers), to: Exile, slot: "it")',
        f'Rules(rules: [MayPlay(what: Slot("it")), AnyMana(of: Some({cast}), colors_only: true)])',
    ]
    return [
        f"Triggered(when: {PIRATES}, together: true, to_all: true, body: (effects: {listing(does)}))"
    ]


# ---- Attacking ----


@line_rule(r"~ can only attack alone\.")
def only_alone(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 506.5]"""
    return ["Cant(what: AttackBeside([This]))"]


@line_rule(r"At the beginning of combat on your turn, each player rolls a d20\. If one or more opponents had the highest result, ~ can't attack those players or planeswalkers they control this combat\.")  # fmt: skip
def chaos_dragon(p: Parser, m: re.Match[str]) -> list[str]:
    """All of those with the highest result are in the slot. [CR 706.2]"""
    keep = 'Remember(slot: "best", value: Stored("roll"))'
    also = 'Note(what: Each([Slot("high"), Slot("they")]), slot: "high")'
    more = f'If(cond: Compare(Stored("roll"), Eq, Stored("best")), then: [{also}])'
    new = f'Note(what: Slot("they"), slot: "high"), {keep}'
    each = [
        'RollDice(who: Slot("they"), sides: 20, slot: "roll")',
        f'If(cond: Compare(Stored("roll"), Gt, Stored("best")), then: [{new}], or_else: [{more}])',
    ]
    those = 'Those(Slot("high"), [Opponent])'
    whom = f"Each([{those}, All([Type(Planeswalker), ControlledBy({those})])])"
    does = [
        'Remember(slot: "best", value: N(0))',
        f'ForEach(what: Players, slot: "they", do: {listing(each)})',
        f"Rules(rules: [Cant(what: Attack(what: [This], whom: {whom}))], until: EndOfCombat)",
    ]
    when = "Step(step: BeginCombat, whose: You)"
    return [f"Triggered(when: {when}, body: (effects: {listing(does)}))"]


# ---- What is destroyed, exiled or countered ----


@line_rule(r"Whenever a spell or ability an opponent controls destroys a noncreature permanent you control, you may destroy target permanent that opponent controls\.")  # fmt: skip
def karmic_justice(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 701.8b]"""
    when = "Destroyed(what: [Not(Type(Creature)), ControlledBy(You)], by: Opponents)"
    target = "(what: [ControlledBy(TriggeringPlayer)])"
    does = "May(then: [Destroy(Target(0))])"
    return [f"Triggered(when: {when}, body: (targets: [{target}], effects: [{does}]))"]


@rule(r"exile target creature an opponent controls until an opponent becomes the monarch")
def until_crowned(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 610.3]"""
    if t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [Type(Creature), ControlledBy(Opponents)])")
    t.players.append(False)
    return ["ExileUntilMonarch(what: Target(0), who: Opponents)"]


@rule(r"counter up to one target activated or triggered ability\. If an ability of an artifact, creature, or planeswalker is countered this way, that permanent loses all abilities for as long as ~ remains on the battlefield")  # fmt: skip
def tidebinder(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 113.7a]"""
    if t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [In(Stack), OneOf([ActivatedAbility, TriggeredAbility])], min: N(0))")
    t.players.append(False)
    kinds = "OneOf([Type(Artifact), Type(Creature), Type(Planeswalker)])"
    those = f'Those(SourceOf(Slot("it")), [In(Battlefield), {kinds}])'
    return [
        "Counter(Target(0))",
        'ThisWay("it")',
        f"Lasting(what: {those}, does: [LoseAbilities], until: While(Exists([This])))",
    ]


@line_rule(r"Imprint — When ~ enters, you may exile target nontoken creature\.")
def duplicant(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 607.2a]"""
    target = "(what: [Type(Creature), Not(Token)])"
    away = 'Move(what: Target(0), to: Exile, slot: "exiled")'
    does = f'May(then: [{away}, Link("exiled")])'
    when = "Moves(what: [This], to: Battlefield)"
    return [f"Triggered(when: {when}, body: (targets: [{target}], effects: [{does}]))"]


@line_rule(r"As long as a card exiled with ~ is a creature card, ~ has the power, toughness, and creature types of the last creature card exiled with it\. It's still a Shapeshifter\.")  # fmt: skip
def as_the_last_exiled(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 607.2a]"""
    last = 'Last(Those(Linked("exiled"), [In(Exile), Type(Creature)]))'
    does = [
        f"Base(power: Power({last}), toughness: Toughness({last}))",
        f"CreatureTypesOf({last})",
        'Subtypes(types: ["Shapeshifter"], keep: true)',
    ]
    there = 'Exists([In(Exile), Type(Creature), Among(Linked("exiled"))])'
    return [f"Static(what: [This], does: {listing(does)}, only_if: {there})"]


@line_rule(r"Triggered abilities you control can't cause you to sacrifice or exile creature tokens you control\.")  # fmt: skip
def the_master(p: Parser, m: re.Match[str]) -> list[str]:
    what = "[In(Battlefield), Type(Creature), Token, ControlledBy(You)]"
    return [f"Cant(what: TriggersRemove(by: You, what: {what}))"]


@line_rule(r"Stun counters can't be removed from permanents your opponents control\.")
def stunned_for_good(p: Parser, m: re.Match[str]) -> list[str]:
    return ['Cant(what: RemoveCounters(kind: "stun", from: [ControlledBy(Opponents)]))']


@rule(r"return each Aura card from your graveyard to the battlefield\. Only creatures can be enchanted this way")  # fmt: skip
def retether(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 303.4f, 303.4g]"""
    what = 'All([In(Graveyard), OwnedBy(You), Subtype("Aura")])'
    return [f"Move(what: {what}, to: Battlefield, onto: Some([Type(Creature)]))"]


@rule(r"the next time target creature adapts this turn, it adapts as though it had no \+1/\+1 counters on it")  # fmt: skip
def adapts_again(t: Text, m: re.Match[str]) -> list[str]:
    """That is what adapting does then. [CR 701.46a]"""
    if t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [Type(Creature)])")
    t.players.append(False)
    put = 'PutCounters(kind: "+1/+1", count: TriggeringAmount, on: Triggering)'
    would = "Act(act: Adapt, what: [Among(Target(0))])"
    return [f"Rules(rules: [Replace(would: {would}, next: Time, does: [Do([{put}])])])"]


# ---- Companions ----

EACH_CARD = {
    "Each permanent card in your starting deck has an activated ability": (
        "Not(OneOf([Type(Instant), Type(Sorcery)]))",
        "HasActivatedAbility()",
    ),
    "No card in your starting deck has more than one of the same mana symbol in its mana cost": (
        "",
        "Not(RepeatedSymbol)",
    ),
}


@line_rule(rf"Companion — ({'|'.join(EACH_CARD)})\.")
def companion_of(p: Parser, m: re.Match[str]) -> list[str]:
    each, what = EACH_CARD[m[1]]
    return [f"Companion(each: [{each}], is: [{what}])"]


@line_rule(r"\{T\}: Add \{W\}\{U\}\{B\}\{R\}\{G\}\. This mana can't be spent to pay generic mana costs\.")  # fmt: skip
def for_colors_only(p: Parser, m: re.Match[str]) -> list[str]:
    each = [
        f"AddManaOf(choices: These([{t}]), only: [NotGeneric])" for t in MANA if t != "Colorless"
    ]
    return [f"Activated(cost: [Tap], body: (effects: {listing(each)}))"]


@line_rule(r"~ can attack players who attacked you during their last turn as though it didn't have defender\.")  # fmt: skip
def against_attackers(p: Parser, m: re.Match[str]) -> list[str]:
    whom = "Those(Players, [AttackedLastTurn(You)])"
    return [f"AttackAsThough(what: [This], lacks: Defender, whom: {whom})"]
