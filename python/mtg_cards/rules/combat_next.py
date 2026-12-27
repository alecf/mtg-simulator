"""Noncombat damage, the difference between two numbers, and phases that begin with something."""

import re

from ..parse import FINISH, Refused, Text, last_rule, listing, more, rule
from .combat import aim
from .combat_singles import only_target

# ---- Damage that isn't combat damage ----


def other_damage(p: str, found: str) -> str:
    """What was read of the same words about combat damage, for the damage that isn't. [CR 120.2]"""
    n = len(re.findall(r"\bnoncombat damage\b", p))
    if not n or found.count("combat_only: true") != n:
        raise Refused(p)
    return found.replace("combat_only: true", "combat: Some(false)")


def in_combat(p: str) -> str:
    if "excess" in p or re.search(r"(?<!non)\bcombat damage\b", p):
        raise Refused(p)
    return p.replace("noncombat damage", "combat damage")


@more("event", r".*\bnoncombat damage\b.*")
def event_out_of_combat(t: Text, m: re.Match[str]) -> str:
    return other_damage(m[0], t.event(in_combat(m[0])))


@more("condition", r".*\bnoncombat damage\b.*")
def condition_out_of_combat(t: Text, m: re.Match[str]) -> str:
    return other_damage(m[0], t.condition(in_combat(m[0])))


@more("value", r".*\bnoncombat damage\b.*")
def value_out_of_combat(t: Text, m: re.Match[str]) -> str:
    return other_damage(m[0], t.value(in_combat(m[0])))


@more("filters", r".*\bnoncombat damage\b.*")
def filters_out_of_combat(t: Text, m: re.Match[str]) -> list[str]:
    like = t.filters(in_combat(m[0]))
    told = other_damage(m[0], "\n".join(like))
    return told.split("\n")


@rule(r"([^\"]*)\bthat amount of damage\b([^\"]*)")
def that_amount(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]}that much damage{m[2]}")


@more(
    "event",
    r"(a source you control deals (?:non)?combat damage to a creature) equal to that creature's toughness",
)
def just_enough(t: Text, m: re.Match[str]) -> str:
    """[CR 120.9]"""
    found = t.event(m[1])
    t.provided.append("Compare(TriggeringAmount, Eq, Toughness(TriggeringOther))")
    return found


# ---- The difference ----


def apart(a: str, b: str) -> str:
    """How far one number is from another, whichever is greater."""
    return f"Max([Sum([{a}, Times(-1, {b})]), Sum([{b}, Times(-1, {a})])])"


@more(
    "value",
    r"the difference between (.+?'s) (power|mana value) and (its|.+'s) (toughness|mana value)",
)
@more(
    "value",
    r"the difference between (your|target player's) (life total) and (your|target player's) (life total)",
)
def between(t: Text, m: re.Match[str]) -> str:
    whose = m[1] if m[3] == "its" else m[3]
    if "target" in m[0]:
        life = {w: "You" if w == "your" else aim(t, w[:-2]) for w in (m[1], m[3])}
        if len(life) != 2:
            raise Refused(m[0])
        return apart(*(f"Life({w})" for w in life.values()))
    return apart(t.value(f"{m[1]} {m[2]}"), t.value(f"{whose} {m[4]}"))


@more("value", r"the difference")
def by_so_much(t: Text, m: re.Match[str]) -> str:
    """Between the two that were compared: "if the mana spent was less than its mana value"."""
    about = t.cards.about
    if about.count("the difference") != 1:
        raise Refused(m[0])
    if t.when.startswith("Casts(") and re.search(
        r"if the amount of mana spent to cast it was less than its mana value, [^.]* the difference\.",
        about,
    ):
        return "Sum([ManaValue(Triggering), Times(-1, SpentOn(Triggering))])"
    raise Refused(m[0])


@rule(
    r"~ deals damage to each opponent who controls more ([a-z]+) than you equal to the difference"
    r"(?:\. Then create a number of (\w+) tokens equal to the damage dealt this way)?"
)
def to_who_has_more(t: Text, m: re.Match[str]) -> list[str]:
    """Each of them is dealt another amount, and what was dealt to all of them counts."""
    kind = t.filters(m[1])
    theirs, yours = (
        f"Count(All({listing([*kind, f'ControlledBy({who})'])}))" for who in ('Slot("who")', "You")
    )
    total = ', total: Some("dealt")' if m[2] else ""
    hit = f'Damage(to: Slot("who"), amount: Sum([{theirs}, Times(-1, {yours})]){total})'
    then = [hit]
    if m[2]:
        then.append('Remember(slot: "all", value: Sum([Stored("all"), Stored("dealt")]))')
    each = (
        f'ForEach(what: Opponents, slot: "who", do: [If(cond: Compare({theirs}, Gt, {yours}), '
        f"then: {listing(then)})])"
    )
    if not m[2]:
        return [each]
    [made] = t.clause(f"create two {m[2]} tokens")
    if made.count("N(2)") != 1:
        raise Refused(m[0])
    return [each, made.replace("N(2)", 'Stored("all")')]


@rule(
    r"~ deals damage to target creature equal to the number of (creatures) you control in excess of the number of "
    r"\1 target opponent controls"
)
def in_excess(t: Text, m: re.Match[str]) -> list[str]:
    ref, who = aim(t, "target creature"), t.player("target opponent")
    n = f"Count(All([Type(Creature), ControlledBy({who})]))"
    return [
        f"Damage(to: {ref}, amount: Sum([Count(All([Type(Creature), ControlledBy(You)])), Times(-1, {n})]))"
    ]


# ---- Excess damage ----

GOES_OVER = r"excess damage (?:was|is) dealt to|is dealt excess damage"


@rule(
    r"([^.\"]*\bfights (target [^.,\"]+))\. (?:When excess damage is dealt to (the creature [^.,\"]+?) this way|"
    r"If (the creature [^.,\"]+?) is dealt excess damage this way), ([^\"]+)"
)
def beaten_soundly(t: Text, m: re.Match[str]) -> list[str]:
    """It may have been dealt some before: only what this adds counts. [CR 120.10]"""
    before = len(t.targets)
    does = t.clause(m[1])
    last = f"Target({len(t.targets) - 1})"
    whose = (
        (m[3] or m[4])
        .removeprefix("the creature ")
        .replace("the opponent controls", "an opponent controls")
    )
    if (
        whose != "an opponent controls"
        or not does[-1].startswith("Fight(")
        or not does[-1].endswith(f", {last})")
        or len(t.targets) <= before
        or "ControlledBy(Opponents)" not in t.targets[-1]
        or "max" in t.targets[-1]
    ):
        raise Refused(m[0])
    so_far = f"HowMuch(when: Excess(what: [Among({last})]))"
    first = f'Remember(slot: "before", value: {so_far})'
    then = f'Remember(slot: "excess", value: Sum([{so_far}, Times(-1, Stored("before"))]))'
    some = 'Compare(Stored("excess"), Ge, N(1))'
    if m[3]:
        own = Text(t.cards)
        after = [f"Reflexive(body: {own.body(m[5].rstrip('.') + '.')})"]
    else:
        t.much = 'Stored("excess")'
        after = t.effects(m[5].rstrip(".") + ".")
    return [*does[:-1], first, does[-1], then, f"If(cond: {some}, then: {listing(after)})"]


@rule(
    r"(~ deals \d+ damage to target creature or planeswalker)\. When it deals excess damage this way, ([^\"]+?) with mana value "
    r"less than or equal to that amount of excess damage"
)
def for_the_excess(t: Text, m: re.Match[str]) -> list[str]:
    [hit] = t.clause(m[1])
    own = Text(t.cards, has_x=True)
    body = own.body(f"{m[2]} with mana value X or less.")
    if len(re.findall(r"\bX\b", body)) != 1 or "excess: " in hit:
        raise Refused(m[0])
    then = f'Reflexive(body: {body}, x: Stored("excess"))'
    return [
        f'{hit[:-1]}, excess: Some("excess"))',
        f'If(cond: Compare(Stored("excess"), Ge, N(1)), then: [{then}])',
    ]


@last_rule(
    r"(~ deals [^.\"]+ to any target)\. If excess damage was dealt to a creature this way, ([^.\"]+)"
)
def if_it_was_a_creature(t: Text, m: re.Match[str]) -> list[str]:
    [hit] = t.clause(m[1])
    if not hit.startswith("Damage(to: Target(0), ") or "excess: " in hit or len(t.targets) != 1:
        raise Refused(m[0])
    t.unclear = True
    then = t.clause(m[2])
    so = 'AllOf([Compare(Stored("excess"), Ge, N(1)), Is(Target(0), [Type(Creature)])])'
    return [f'{hit[:-1]}, excess: Some("excess"))', f"If(cond: {so}, then: {listing(then)})"]


# ---- What an earlier ability did ----

IN_AND_OUT = re.compile(
    r"When ~ enters, target player loses (\d+) life\.\n(?:.*\n)*?When ~ leaves the battlefield, that player gains \1 life\."
)


def whom_it_was(t: Text, found: list[str]) -> list[str]:
    """ "When this leaves the battlefield, that player gains 3 life": the target of the other one.
    [CR 607.2]"""
    if t.when == "Moves(what: [This], to: Battlefield)" and IN_AND_OUT.search(t.cards.about):
        return [*found, 'Note(what: Target(0), slot: "whom")', 'Link("whom")']
    return found


FINISH.append(whom_it_was)


@rule(r"that player gains (\d+) life")
def gives_it_back(t: Text, m: re.Match[str]) -> list[str]:
    if t.when != "Moves(what: [This], from: Battlefield)" or not IN_AND_OUT.search(t.cards.about):
        raise Refused(m[0])
    return [f'GainLife(who: Linked("whom"), amount: N({m[1]}))']


@rule(r"you lose all but 1 life")
def almost_all(t: Text, m: re.Match[str]) -> list[str]:
    return ['LoseLife(who: You, amount: Sum([Life(You), N(-1)]), slot: "lost")', 'Link("lost")']


@more("value", r"the life you lost when it entered")
def what_it_took(t: Text, m: re.Match[str]) -> str:
    if "When ~ enters, you lose all but 1 life." not in t.cards.about:
        raise Refused(m[0])
    return 'Stored("lost")'


# ---- One after another ----


@more(
    "event", r"an opponent draws a card except the first one they draw in each of their draw steps"
)
def another_card(t: Text, m: re.Match[str]) -> str:
    return "Draws(who: Opponents, but_first: true)"


@more("event", r"combat damage is dealt to you or a planeswalker you control")
def you_or_yours(t: Text, m: re.Match[str]) -> str:
    """Once for you and once for each planeswalker, however many deal it. [CR 603.2c]"""
    t.together = True
    yours = "Damage(source: [], to: [Type(Planeswalker), ControlledBy(You)], combat_only: true)"
    return f"AnyOf([Damage(source: [], to: [Among(You)], combat_only: true), {yours}])"


@more(
    "event",
    r"you attack with at least (two|three) (creatures) that have ((?:[a-z ]+, )+)and/or ([a-z ]+)",
)
def with_such(t: Text, m: re.Match[str]) -> str:
    each = [
        f
        for w in (*m[3].rstrip(", ").split(", "), m[4])
        for f in t.filters(f"creature with {w}")[1:]
    ]
    if len(each) != m[3].count(",") + 1:
        raise Refused(m[0])
    n = {"two": 2, "three": 3}[m[1]]
    return f"AttacksWith(who: You, what: [Type(Creature), OneOf({listing(each)})], least: {n})"


@more("filters", r"(.+? (?:you control )?)that (?:was|were) turned face up this turn")
def shown_today(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1].strip()), "Happened(when: TurnedFaceUp(what: []))"]


@rule(r"defending player sacrifices a creature of their choice that's blocking it")
def one_that_blocks(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("BecomesBlocked(what: ") or t.together:
        raise Refused(m[0])
    return ["Sacrifice(who: Defender, what: [Type(Creature), BlockingWhat(Triggering)])"]


@rule(
    r"(destroy target blocking creature)\. Creatures that were blocked by that creature this combat gain ([a-z ]+) until end of turn"
)
def freed(t: Text, m: re.Match[str]) -> list[str]:
    [first] = t.clause(m[1])
    [gains] = t.clause(f"creatures gain {m[2]} until end of turn")
    if len(t.targets) != 1 or gains.count("[Type(Creature)]") != 1:
        raise Refused(m[0])
    met = "Happened(when: BecomesBlocked(what: [], by: [Among(Target(0))]), during: Combat)"
    return [first, gains.replace("[Type(Creature)]", f"[Type(Creature), {met}]")]


@rule(r"it deals (\d+) damage to each creature it blocked this combat")
def to_each_it_blocked(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Moves\(what: \[This\], from: Battlefield, to: Graveyard\)", t.when):
        raise Refused(m[0])
    met = "Happened(when: BecomesBlocked(what: [], by: [Among(Triggering)]), during: Combat)"
    return [f"Damage(to: All([Type(Creature), {met}]), amount: N({m[1]}))"]


# ---- Who is meant ----


@more("player", r"the chosen player")
def chosen_as_target(t: Text, m: re.Match[str]) -> str:
    if not re.search(r"(?:^|\n)Choose target (?:opponent|player)\.", t.cards.about):
        raise Refused(m[0])
    if len(t.targets) != 1 or not t.players[0] or "max" in t.targets[0]:
        raise Refused(m[0])
    return "Target(0)"


@rule(r"(~ deals \d+ damage to) that player")
def to_its_controller(t: Text, m: re.Match[str]) -> list[str]:
    """ "Whenever a creature an opponent controls enters, ~ deals 1 damage to that player"."""
    if (
        t.together
        or t.targets
        or not re.fullmatch(
            r"Moves\(what: \[Type\(\w+\), ControlledBy\(Opponents\)\], to: Battlefield\)", t.when
        )
    ):
        raise Refused(m[0])
    [hit] = t.clause(f"{m[1]} you")
    return [hit.replace("to: You", "to: Controller(Triggering)")]


@rule(r"you gain (\d+) life for each of those creatures")
def for_each_of_them(t: Text, m: re.Match[str]) -> list[str]:
    those = t.thing("those creatures")
    if not re.match(r"(?:All|Slot|Target)\(", those):
        raise Refused(m[0])
    return [
        f"GainLife(who: You, amount: {'' if m[1] == '1' else f'Times({m[1]}, '}Count({those}){'' if m[1] == '1' else ')'})"
    ]


@rule(r"up to one other (target attacking creature gets [^\"]+)")
def another_attacker(t: Text, m: re.Match[str]) -> list[str]:
    """Other than what attacks, which isn't a target."""
    if t.when != "Attacks(what: [This])" or any("Attacking" in x for x in t.targets):
        raise Refused(m[0])
    n = len(t.targets)
    does = t.clause(f"up to one {m[1]}")
    if len(t.targets) != n + 1 or "Other" in t.targets[n]:
        raise Refused(m[0])
    t.targets[n] = t.targets[n].replace("Attacking", "Attacking, Other", 1)
    return does


# ---- The rest, each of which one card says ----


@last_rule(
    r"you may have ~ deal damage to that creature equal to the exiled card's mana value\. "
    r"If you don't, you may play that card until end of turn"
)
def burn_or_play(t: Text, m: re.Match[str]) -> list[str]:
    ref = only_target(t, "Type(Creature)")
    play = t.clause("you may play that card until end of turn")
    slot = re.fullmatch(r'Rules\(rules: \[MayPlay\(what: (Slot\("[^"]+"\))\)\]\)', play[0])
    if len(play) != 1 or not slot:
        raise Refused(m[0])
    hit = f"Damage(to: {ref}, amount: ManaValue({slot[1]}))"
    return [f"May(then: [{hit}], or_else: {listing(play)})"]


@more("value", r"the total mana value of those cards")
def all_their_worth(t: Text, m: re.Match[str]) -> str:
    if len(t.targets) != 1 or t.players[0] or " cards in graveyards. " not in t.cards.about:
        raise Refused(m[0])
    return "ManaValue(Target(0))"


@more(
    "value",
    r"the number of (white|blue|black|red|green) mana symbols in the sacrificed creature's mana cost",
)
def its_symbols(t: Text, m: re.Match[str]) -> str:
    """[CR 107.4e]"""
    if "sacrificed" not in t.paid_for:
        raise Refused(m[0])
    return f'ManaSymbols([{m[1].title()}], Slot("sacrificed"))'


@rule(r"~ deals damage equal to the sacrificed creature's (power) to each creature")
def to_all_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if "sacrificed" not in t.paid_for:
        raise Refused(m[0])
    return ['Damage(to: All([Type(Creature)]), amount: Power(Slot("sacrificed")))']


@rule(
    r"until end of turn, (creatures you control with toughness greater than their power assign combat damage equal to their toughness rather than their power)"
)
def stand_firm(t: Text, m: re.Match[str]) -> list[str]:
    """Which creatures these are is asked as they assign it: nothing about them changes. [CR 611.2c]"""
    [static] = t.cards.static(
        "Each creature you control with toughness greater than its power assigns combat damage equal to its "
        "toughness rather than its power."
    )
    if not static.startswith("UsesToughness("):
        raise Refused(m[0])
    return [f"Rules(rules: [{static}])"]


@rule(r"~ (target nonwhite attacking creature)")
def named_exile(t: Text, m: re.Match[str]) -> list[str]:
    """The card is called Exile, and its first word is that word."""
    return t.clause(f"exile {m[1]}")


@rule(
    r"each opponent loses life equal to the life that player lost this turn\. You gain life equal to the life lost this way"
)
def as_much_again(t: Text, m: re.Match[str]) -> list[str]:
    """What each loses is known before any of them loses it."""
    lose = 'LoseLife(who: Slot("who"), amount: LifeLost(Slot("who")), slot: "lost")'
    add = 'Remember(slot: "all", value: Sum([Stored("all"), Stored("lost")]))'
    return [
        f'ForEach(what: Opponents, slot: "who", do: [{lose}, {add}])',
        'GainLife(who: You, amount: Stored("all"))',
    ]


@rule(r"the active player adds ((?:\{C\})+) for each of your opponents who lost life this turn")
def for_the_active(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Step\(step: \w+, whose: Players\)", t.when):
        raise Refused(m[0])
    n = m[1].count("C")
    lost = "Count(All([Opponent, Happened(when: LosesLife(who: Players), to: Player)]))"
    return [
        f"AddManaOf(who: TriggeringPlayer, choices: These([Colorless]), count: Times({n}, {lost}))"
    ]


@rule(r"~ deals that much damage to each other creature defending player controls")
def all_beside_it(t: Text, m: re.Match[str]) -> list[str]:
    """Other than the one that was dealt damage."""
    if not re.match(
        r"Damage\(source: \[Among\(Host\(This\)\)\], to: \[Type\(Creature\), Blocking\]", t.when
    ):
        raise Refused(m[0])
    who = "ControlledBy(Controller(TriggeringOther))"
    return [
        f"Damage(to: All([Type(Creature), {who}, Not(Among(TriggeringOther))]), amount: TriggeringAmount)"
    ]


@rule(
    r"each player loses life and discards cards equal to the number of permanents they control but don't own"
)
def for_what_was_given(t: Text, m: re.Match[str]) -> list[str]:
    who = 'Slot("who")'
    n = f"Count(All([In(Battlefield), ControlledBy({who}), Not(OwnedBy({who}))]))"
    return [
        f'ForEach(what: Players, slot: "who", do: [LoseLife(who: {who}, amount: {n})])',
        f'ForEach(what: Players, slot: "who", do: [Discard(who: {who}, count: {n})])',
    ]


# ---- Another combat ----


@rule(
    r"there's an additional combat phase after this phase\. At the beginning of that combat, ([^\"]+)"
)
def begins_with(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 500.8, 603.7]"""
    own = Text(t.cards, it="This")
    body = own.body(m[1].rstrip(".") + ".")
    if "Target" in body or "Trigger" in body:
        raise Refused(m[0])
    begins = f"Triggered(when: Step(step: BeginCombat, whose: Players), body: {body})"
    return [f"Extra(what: [Combat], with: [{begins[9:]}])"]


# ---- Attacking somebody else ----


@rule(r"you may reselect which player(?: or permanent)? (~|target attacking creature) is attacking")
def look_elsewhere(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 508.7]"""
    ref = "This" if m[1] == "~" else aim(t, m[1])
    return [f"May(then: [Reselect(who: You, what: {ref})])"]


@rule(
    r"for each attacking creature, you may reselect which player or permanent that creature is attacking"
)
def all_elsewhere(t: Text, m: re.Match[str]) -> list[str]:
    one = 'May(then: [Reselect(who: You, what: Slot("one"))])'
    return [f'ForEach(what: All([Type(Creature), Attacking]), slot: "one", do: [{one}])']


# ---- More of noncombat damage ----


@more("condition", r"an opponent has been dealt noncombat damage this turn")
def has_been_dealt(t: Text, m: re.Match[str]) -> str:
    return t.condition("an opponent was dealt noncombat damage this turn")


@more("condition", r"it was dealt noncombat damage this turn")
def burnt_already(t: Text, m: re.Match[str]) -> str:
    ref = only_target(t)
    if "Type(Creature)" not in t.targets[0]:
        raise Refused(m[0])
    return f"Is({ref}, [Happened(when: Damage(source: [], combat: Some(false)), to: Other)])"


@more("value", r"the total amount of noncombat damage dealt to your opponents this turn")
def all_the_burns(t: Text, m: re.Match[str]) -> str:
    return "HowMuch(when: Damage(source: [], to: [Opponent], combat: Some(false)))"


@more("event", r"one or more opponents are dealt noncombat damage")
def some_are_burnt(t: Text, m: re.Match[str]) -> str:
    """Once, however many opponents there are and whatever deals it. [CR 603.2c]"""
    t.together = True
    never = "Casts(who: You, what: [Spell, Not(Spell)])"  # Any of several is one event for all.
    return f"AnyOf([Damage(source: [], to: [Opponent], combat: Some(false)), {never}])"


@more(
    "event",
    r"a source you control deals noncombat damage to one or more of your opponents during your turn",
)
def burns_in_your_turn(t: Text, m: re.Match[str]) -> str:
    if "This ability triggers only once each turn." not in t.cards.about:
        raise Refused(m[0])
    t.provided.append("TurnOf(You)")
    return "Damage(source: [ControlledBy(You)], to: [Opponent], combat: Some(false))"


# ---- A few more that one card says ----


@last_rule(
    r"if (the difference between [^.,\"]+) is (\d+) or less, exchange life totals with that player"
)
def near_enough(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 119.7]"""
    n = t.value(m[1])
    if t.players != [True] or t.targets != ["(what: [Player])"]:
        raise Refused(m[0])
    return [f"If(cond: Compare({n}, Le, N({m[2]})), then: [ExchangeLife(Each([You, Target(0)]))])"]


@rule(
    r"~ deals damage to that player equal to the number of (white|blue|black|red|green) cards in their hand"
)
def by_their_hand(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    if who != "Target(0)" or t.players != [True]:
        raise Refused(m[0])
    cards = f"[Color({m[1].title()}), In(Hand), OwnedBy({who})]"
    return [f"Damage(to: {who}, amount: Count(All({cards})))"]


@last_rule(
    r"you gain life equal to that creature card's toughness, (then that player discards that card)"
)
def before_it_goes(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"You gain life equal to that card's toughness, {m[1]}.")


@more("condition", r"a creature is attacking and a creature is blocking")
def in_the_fray(t: Text, m: re.Match[str]) -> str:
    return "AllOf([Exists([Type(Creature), Attacking]), Exists([Type(Creature), Blocking])])"


@last_rule(
    r"(choose target creature you control)\. Turn it face up if it's face down\. Then it deals damage equal to its power to "
    r"each other creature"
)
def surprise(t: Text, m: re.Match[str]) -> list[str]:
    """What is face up already isn't turned."""
    return t.effects(
        f"{m[1]}. Turn it face up. It deals damage equal to its power to each other creature."
    )


@rule(r"choose a creature at random that attacked this turn\. Destroy that creature")
def one_of_the_attackers(t: Text, m: re.Match[str]) -> list[str]:
    return [
        'Choose(from: [Type(Creature), Attacked], random: true, slot: "one")',
        'Destroy(Slot("one"))',
    ]


@rule(r"until end of turn, you don't lose unspent (red|green) mana as steps and phases end")
def kept_today(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 106.4]"""
    return [f"Rules(rules: [KeepsMana(who: You, kinds: [{m[1].title()}])])"]


@more("filters", r"([^,\"]+) crewed by ~ this turn")
def crewed_by_this(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.122b]"""
    return [*t.filters(m[1]), "Happened(when: Does(act: Crew, what: [This]), to: Other)"]


@more("condition", r"(equipped creature) didn't deal combat damage to a creature this turn")
def drew_no_blood(t: Text, m: re.Match[str]) -> str:
    hit = "Happened(when: Damage(source: [], to: [Type(Creature)], combat_only: true))"
    t.it = "Host(This)"
    return f"AllOf([Exists([Among(Host(This))]), Not(Is(Host(This), [{hit}]))])"


@rule(
    r"for each (attacking [^.,\"]*creature you control), create a tapped and attacking token that's a copy of that creature"
    r"(\. Exile those tokens at end of combat)?"
)
def beside_each(t: Text, m: re.Match[str]) -> list[str]:
    [made] = t.clause(f"for each {m[1]}, create a token that's a copy of that creature")
    if not re.fullmatch(r"Create\(token: CopyOf\(of: All\(\[.+\]\)\)\)", made):
        raise Refused(m[0])
    out = f'{made[:-1]}, tapped: true, combat: Attacking(), slot: "made")'
    if not m[2]:
        return [out]
    end = "Step(step: EndCombat, whose: Players)"
    gone = 'Move(what: Slot("made"), to: Exile)'
    return [out, f"Delayed(ability: (when: {end}, body: (effects: [{gone}])))"]


@more("filters", r"(.+?) with toughness greater than their power")
def sturdy(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "TougherThanStrong"]


@rule(
    r"([^\".]*\bonto the battlefield under your control tapped and attacking) that player or a planeswalker they control"
)
def at_them_or_theirs(t: Text, m: re.Match[str]) -> list[str]:
    does = t.clause(m[1])
    if str(does).count("Some(Attacking())") != 1 or not t.when.startswith("Attacks("):
        raise Refused(m[0])
    return [d.replace("Some(Attacking())", "Some(AttackingEach(Defender))") for d in does]
