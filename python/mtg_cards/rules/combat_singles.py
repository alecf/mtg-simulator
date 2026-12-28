"""Damage, destruction, and combat in words that only one or two cards use."""

from __future__ import annotations

import re

from ..parse import AFTER_EVENT, NUM, Refused, Text, last_rule, listing, more, rule
from .combat import aim, either_player
from .triggers import n_of

HURT = "Happened(when: Damage(source: []), to: Other)"

#: Rounded up, "less than" is right for an odd number as well.
LESS_THAN_HALF = "Life(Lt, Half(of: StartingLife, up: true))"


def only_target(t: Text, kind: str = "") -> str:
    if len(t.targets) != 1 or t.players[0] or "max" in t.targets[0] or kind not in t.targets[0]:
        raise Refused("which one")
    return "Target(0)"


# ---- Targets that somebody else chooses ----


@rule(
    r"that creature's controller may have it deal damage equal to its power to any target of their choice"
)
def theirs_to_aim(t: Text, m: re.Match[str]) -> list[str]:
    """Its controller announces the target. [CR 603.3d]"""
    if t.it != "Triggering" or t.targets or t.together:
        raise Refused(m[0])
    t.targets.append("(what: [AnyTarget], by: Controller(Triggering))")
    t.players.append(True)
    hit = "Damage(source: Triggering, to: Target(0), amount: Power(Triggering))"
    return [f"May(who: Controller(Triggering), then: [{hit}])"]


@rule(
    r"that attacking player may (tap or untap|tap|untap|destroy) (target [^.,\"]+?) of their choice"
)
def attackers_aim(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("AttacksWith(") or t.targets:
        raise Refused(m[0])
    aim(t, m[2])
    if t.players != [False] or "You" in t.targets[0]:
        raise Refused(m[0])
    t.targets[0] = t.targets[0][:-1] + ", by: TriggeringPlayer)"
    if m[1] == "tap or untap":
        does = "May(who: TriggeringPlayer, then: [Tap(Target(0))], or_else: [Untap(Target(0))])"
    else:
        does = f"{m[1].title()}(Target(0))"
    return [f"May(who: TriggeringPlayer, then: [{does}])"]


# ---- That much ----


@last_rule(r"(target (?:player|opponent) loses [^.\"]+)\. You gain that much life")
def and_you_gain_it(t: Text, m: re.Match[str]) -> list[str]:
    """What was lost, not what should have been. [CR 119.3]"""
    does = t.clause(m[1])
    if len(does) != 1 or not does[0].startswith("LoseLife(") or "slot: " in does[0]:
        raise Refused(m[0])
    return [f'{does[0][:-1]}, slot: "lost")', 'GainLife(who: You, amount: Stored("lost"))']


@rule(
    rf"(target player|target opponent|each opponent|you) loses? ({NUM}) life plus ({NUM}) life for each ([^.\"]+)"
)
def some_and_more(t: Text, m: re.Match[str]) -> list[str]:
    n = f"Sum([N({n_of(m[2])}), Times({n_of(m[3])}, {t.each(m[4])})])"
    if re.search(r"\b(?:they|their)\b", m[4]):
        raise Refused(m[0])
    return [f"LoseLife(who: {t.player(m[1])}, amount: {n})"]


def its_worth(t: Text, event: str, effect: str) -> None:
    """ "A spell with mana value equal to the number of counters on ~ ... deals that much damage"."""
    if t.when.startswith("Casts(") and re.search(
        r" with mana value equal to the number of ", event
    ):
        t.much = t.much or "ManaValue(Triggering)"


AFTER_EVENT.append(its_worth)


@rule(r"(~|it) deals damage to ([^.\"]+?) equal to (\d+) or (the [^.,\"]+), whichever is greater")
def the_greater(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(m[4])
    [hit] = t.clause(f"~ deals {m[3]} damage to {m[2]}")
    if hit.count(f"amount: N({m[3]})") != 1:
        raise Refused(m[0])
    more_ = hit.replace(f"amount: N({m[3]})", f"amount: {n}")
    return [f"If(cond: Compare({n}, Gt, N({m[3]})), then: [{more_}], or_else: [{hit}])"]


@rule(
    r"(?:~|it) deals half X damage, rounded down, to any target, and half X damage, rounded up, to you"
)
def both_halves(t: Text, m: re.Match[str]) -> list[str]:
    ref, x = aim(t, "any target"), t.x()
    return [
        f"Damage(to: {ref}, amount: Half(of: {x}))",
        f"Damage(to: You, amount: Half(of: {x}, up: true))",
    ]


# ---- How much there was ----


@rule(
    r"(?:~|it) deals damage to (target creature) equal to the damage (?:already )?dealt to it this turn"
)
def as_much_as_before(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    ref = aim(t, m[1])
    n = f"HowMuch(when: Damage(source: [], to: [Among({ref})]))"
    return [f"Damage(to: {ref}, amount: {n})"]


@more(
    "value",
    r"the number of (artifacts|creatures|enchantments|lands) that were put into graveyards from the battlefield this turn",
)
def gone_this_turn(t: Text, m: re.Match[str]) -> str:
    kind = m[1][:-1].title()
    return f"HowOften(when: Moves(what: [Type({kind})], from: Battlefield, to: Graveyard))"


@more("value", r"the card's (mana value|power|toughness)")
def of_the_card(t: Text, m: re.Match[str]) -> str:
    return t.value(f"that card's {m[1]}")


@more("value", r"the amount of unspent mana you have")
def in_the_pool(t: Text, m: re.Match[str]) -> str:
    kinds = ("White", "Blue", "Black", "Red", "Green", "Colorless")
    return f"Sum([{', '.join(f'Unspent({k}, You)' for k in kinds)}])"


@more("each", r"player")
def every_player(t: Text, m: re.Match[str]) -> str:
    return "Count(Players)"


@more(
    "each", r"opponent whose life total is less than half (?:their|his or her) starting life total"
)
def nearly_dead(t: Text, m: re.Match[str]) -> str:
    return f"Count(All([Opponent, {LESS_THAN_HALF}]))"


@more("condition", r"an opponent's life total is less than half their starting life total")
def one_nearly_dead(t: Text, m: re.Match[str]) -> str:
    return f"Exists([Opponent, {LESS_THAN_HALF}])"


# ---- What is so ----


@more("condition", r"that (?:creature|permanent) wasn't dealt damage this turn")
def unhurt(t: Text, m: re.Match[str]) -> str:
    """If there is such a creature."""
    ref = only_target(t)
    return f"AllOf([Compare(Count(Now({ref})), Ge, N(1)), Not(Is({ref}, [{HURT}]))])"


@more("condition", r"that player or that planeswalker's controller has (more|less) life than you")
def than_you(t: Text, m: re.Match[str]) -> str:
    return f"Compare(Life({either_player(t, m)}), {'Gt' if m[1] == 'more' else 'Lt'}, Life(You))"


@more("condition", r"they lost life this turn")
def the_target_lost(t: Text, m: re.Match[str]) -> str:
    if t.players != [True] or not re.match(r"\(what: \[(?:Opponent|Player)\]\)", t.targets[0]):
        raise Refused(m[0])
    return "Is(Target(0), [Happened(when: LosesLife(who: Players), to: Player)])"


# ---- What is destroyed ----


@rule(r"(destroy|tap|exile) any of them that are ([^.\"]+)")
def those_like_that(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or t.players[0]:
        raise Refused(m[0])
    those = f"All([Among(Target(0)), {', '.join(t.filters(m[2]))}])"
    return [f"Move(what: {those}, to: Exile)" if m[1] == "exile" else f"{m[1].title()}({those})"]


@rule(r"destroy one of them at random")
def any_one(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or t.players[0] or "max: N(" not in t.targets[0]:
        raise Refused(m[0])
    return ['Choose(from: [Among(Target(0))], random: true, slot: "one")', 'Destroy(Slot("one"))']


@rule(r"destroy up to one (Equipment|Aura) attached to that creature")
def what_it_wears(t: Text, m: re.Match[str]) -> list[str]:
    ref = only_target(t, "Type(Creature)")
    worn = f'Subtype("{m[1]}"), AttachedTo([Among({ref})])'
    return [f'Choose(from: [{worn}], min: N(0), slot: "worn")', 'Destroy(Slot("worn"))']


@rule(r"destroy all other creatures that share a color with it(\. They can't be regenerated)?")
def of_its_color(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "Triggering" or t.together or t.targets:
        raise Refused(m[0])
    those = "All([Type(Creature), Not(Among(Triggering)), SharesColor(Triggering)])"
    return [f"{'DestroyForGood' if m[1] else 'Destroy'}({those})"]


@rule(r"destroy (all|target) (permanents?|creatures?|artifacts?) with that spell's mana value")
def as_dear(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    worth = "ManaValue(Eq, ManaValue(Triggering))"
    if m[1] == "all":
        return [f"Destroy(All({listing([*t.filters(m[2]), worth, 'In(Battlefield)'])}))"]
    ref = aim(t, f"target {m[2]}")
    t.targets[-1] = t.targets[-1].replace(
        "])", f"{', ' if '[]' not in t.targets[-1] else ''}{worth}])", 1
    )
    return [f"Destroy({ref})"]


@rule(r"destroy it")
def the_host(t: Text, m: re.Match[str]) -> list[str]:
    """ "When enchanted creature becomes tapped or is dealt damage": what did the damage isn't it."""
    if not re.fullmatch(
        r"AnyOf\(\[Tapped\(what: \[Among\(Host\(This\)\)\]\), Damage\(source: \[\], to: \[Among\(Host\(This\)\)\]\)\]\)",
        t.when,
    ):
        raise Refused(m[0])
    return ["Destroy(Host(This))"]


@rule(
    r"target opponent chooses (an? [^.,\"]+?) they control\. (Destroy|Exile|Tap|Sacrifice) (?:that \w+|it)"
)
def they_point_at(t: Text, m: re.Match[str]) -> list[str]:
    """They choose without targeting. [CR 115.10a]"""
    if t.targets or m[2] == "Sacrifice":
        raise Refused(m[0])
    who = t.player("target opponent")
    kind = t.filters(re.sub(r"^an? ", "", m[1]))
    does = 'Move(what: Slot("one"), to: Exile)' if m[2] == "Exile" else f'{m[2]}(Slot("one"))'
    return [
        f'Choose(who: {who}, from: {listing([*kind, f"ControlledBy({who})"])}, slot: "one")',
        does,
    ]


@rule(rf"(you|target opponent|target player) destroys? ({NUM}) ([^.,\"]+?) (?:you|they) control")
def by_their_choice(t: Text, m: re.Match[str]) -> list[str]:
    """Who destroys them chooses them."""
    who, n = t.player(m[1]), n_of(m[2])
    kind = listing([*t.filters(m[3]), f"ControlledBy({who})"])
    slot = t.new_slot()
    return [
        f'Choose(who: {who}, from: {kind}, min: N({n}), max: N({n}), slot: "{slot}")',
        f'Destroy(Slot("{slot}"))',
    ]


@rule(r"destroy that planeswalker")
def that_walker(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Damage\(source: \[This\], to: \[Type\(Planeswalker\)\]", t.when) or t.targets:
        raise Refused(m[0])
    return ["Destroy(TriggeringOther)"]


@rule(r"((?:~|it) deals (?:\d+ damage|damage equal to that card's mana value)) to that creature")
def to_the_chosen(t: Text, m: re.Match[str]) -> list[str]:
    """What was drawn or revealed since is a card, not a creature."""
    if not re.search(r"(?:^|\n)Choose target (?:[a-z]+ )*creature\.", t.cards.about) or t.when:
        raise Refused(m[0])
    if "onto the battlefield" in t.cards.about or " token" in t.cards.about:
        raise Refused(m[0])
    ref = only_target(t, "Type(Creature)")
    does = t.clause(f"{m[1]} to you")
    if len(does) != 1 or does[0].count("to: You") != 1:
        raise Refused(m[0])
    return [does[0].replace("to: You", f"to: {ref}", 1)]


@more("each", r"([a-z]+ card) put into your graveyard this way")
def that_got_there(t: Text, m: re.Match[str]) -> str:
    """After milling. Something may have sent them somewhere else."""
    found = re.fullmatch(r"Count\(Those\((.+?), \[(.+)\]\)\)", t.each(f"{m[1]} milled this way"))
    if not found:
        raise Refused(m[0])
    return f"Count(All([In(Graveyard), Among({found[1]}), {found[2]}]))"


@last_rule(
    r"(.+ damage to [^.\"]+\. If a creature is dealt damage this way, it loses indestructible until end of turn)"
    r"\. If that creature would die this turn, exile it instead"
)
def for_good_measure(t: Text, m: re.Match[str]) -> list[str]:
    does = t.effects(m[1] + ".")
    hurt = 'Those(Slot("hurt"), [Type(Creature)])'
    if hurt not in str(does):
        raise Refused(m[0])
    return [
        *does,
        f"Rules(rules: [Replace(would: Move(what: [Among({hurt})], from: Battlefield, to: Graveyard), "
        "does: [To(zone: Exile)])])",
    ]


@last_rule(
    r"If (you have \d+ or less life), (tap all [^.,\"]+\. Those creatures don't untap during their controller's next untap step)"
)
def both_if_so(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition(m[1])
    return [f"If(cond: {cond}, then: {listing(t.effects(m[2][:1].upper() + m[2][1:] + '.'))})"]


# ---- What was sacrificed ----


@rule(
    r"(target player|target opponent) (sacrifices an? [^.\"]+)\. "
    r"(?:~ deals damage to that player equal to that permanent's mana value|(You gain life equal to its power))"
)
def for_what_they_gave(t: Text, m: re.Match[str]) -> list[str]:
    """As it last was on the battlefield. [CR 608.2h]"""
    if t.targets:
        raise Refused(m[0])
    does = t.clause(f"{m[1]} {m[2]}")
    if not does[-1].startswith("Sacrifice(") or "slot: " in does[-1] or len(t.targets) != 1:
        raise Refused(m[0])
    if m[3] and "creature" not in m[2]:
        raise Refused(m[0])
    gave = 'Slot("gave")'
    then = (
        f"GainLife(who: You, amount: Power({gave}))"
        if m[3]
        else f"Damage(to: Target(0), amount: ManaValue({gave}))"
    )
    return [*does[:-1], f'{does[-1][:-1]}, slot: "gave")', then]


@last_rule(
    r"sacrifice (an? [a-z]+) other than ~, then ([^.\"]+)\. If you can't sacrifice (an? [a-z]+), ([^.\"]+)"
)
def or_suffer(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 609.3]"""
    if m[1] != m[3] or t.targets:
        raise Refused(m[0])
    kind = t.filters(m[1].split(" ", 1)[1])
    state = t.copy()
    state.paid_for = {**t.paid_for, "sacrificed": f"Sacrifice(what: {listing(kind)})"}
    then = state.effects(m[2] + ".")
    or_else = t.copy().effects(m[4] + ".")
    if state.targets:
        raise Refused(m[0])
    gave = f'Sacrifice(who: You, what: {listing([*kind, "Not(This)"])}, slot: "sacrificed")'
    there = f"Exists({listing([*kind, 'ControlledBy(You)', 'Not(This)'])})"
    return [f"If(cond: {there}, then: {listing([gave, *then])}, or_else: {listing(or_else)})"]


# ---- May ----


@last_rule(r"that player may pay (\d+) life\. If (?:they don't|the player doesn't), ([^.\"]+)")
def life_or_else(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    or_else = t.clause(m[2].replace("the player ", "they ", 1))
    return [f"MayPay(who: {who}, cost: [Life(N({m[1]}))], or_else: {listing(or_else)})"]


@last_rule(
    r"you may have it deal (\d+) damage to another creature you control\. If you do, ([^\"]+)"
)
def hurts_a_friend(t: Text, m: re.Match[str]) -> list[str]:
    """It isn't a target. [CR 115.10a]"""
    if t.it != "This":
        raise Refused(m[0])
    then = t.effects(m[2].rstrip(".") + ".")
    if t.targets:
        raise Refused(m[0])
    hit = f'Damage(to: Slot("friend"), amount: N({m[1]}))'
    return [
        'Choose(from: [Type(Creature), ControlledBy(You), Other], min: N(0), slot: "friend")',
        f'If(cond: Compare(Count(Slot("friend")), Ge, N(1)), then: {listing([hit, *then])})',
    ]


@last_rule(
    r"you may reveal the top card of your library and put it into your hand\. If you do, you lose life equal to its mana value"
)
def dear_card(t: Text, m: re.Match[str]) -> list[str]:
    then = t.effects(
        "Reveal the top card of your library and put that card into your hand. You lose life equal to its mana value."
    )
    return [f"May(then: {listing(then)})"]


@rule(r"(?:that player|they) returns? an? ([^.,\"]+?) they control to its owner's hand")
def returns_one(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    from_ = listing([*t.filters(m[1]), f"ControlledBy({who})"])
    return [
        f'Choose(who: {who}, from: {from_}, slot: "returned")',
        'Move(what: Slot("returned"), to: Hand)',
    ]


@last_rule(r"you may pay (\d+) life and exile it\. If you do, ([^\"]+)")
def both_or_nothing(t: Text, m: re.Match[str]) -> list[str]:
    """What isn't there any more can't be exiled. [CR 608.2d]"""
    [does] = t.effects(f"You may exile it. If you do, {m[2].rstrip('.')}.")
    inner = re.fullmatch(r"May\(then: (\[Move\(.+\])\)", does)
    if not inner:
        raise Refused(m[0])
    return [f"MayPay(cost: [Life(N({m[1]}))], then: {inner[1]})"]


# ---- Combat ----


@more("thing", r"that attacking creature")
def that_attacker(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith(("BecomesBlocked(what: [", "Attacks(what: [")) or t.together:
        raise Refused(m[0])
    return "Triggering"


@rule(r"(target creature an opponent controls) blocks that ([A-Z]\w+) this (combat|turn) if able")
def blocks_that_one(t: Text, m: re.Match[str]) -> list[str]:
    if f'Subtype("{m[2]}")' not in t.when or not t.when.startswith("Attacks(what: ") or t.together:
        raise Refused(m[0])
    return t.clause(f"{m[1]} blocks it this {m[3]} if able")


@rule(
    r"another target creature attacking the same player or planeswalker gains ([a-z ]+) until end of turn"
)
def beside_it(t: Text, m: re.Match[str]) -> list[str]:
    if t.when != "Attacks(what: [This])" or t.targets:
        raise Refused(m[0])
    does = t.clause(f"another target attacking creature gains {m[1]} until end of turn")
    # Whoever attacks a battle attacks no player or planeswalker. [CR 508.1b]
    same = "AttackingWhom(Those(TriggeringOther, [OneOf([Player, Type(Planeswalker)])]))"
    t.targets[0] = t.targets[0].replace("Attacking", same, 1)
    if same not in t.targets[0]:
        raise Refused(m[0])
    return does


@rule(r"((?:~ and )?[^.\"]+?), where X is the number of players being attacked")
def by_those_attacked(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 508.6]"""
    if not re.search(r"\bX\b", m[1]) or t.has_x:
        raise Refused(m[0])
    state = t.copy()
    state.has_x = True
    does = state.clause(m[1])
    if state.targets != t.targets or not re.search(r"\bX\b", str(does)):
        raise Refused(m[0])
    hit = 'Exists([Type(Creature), AttackingWhom(Slot("p"))])'
    noted = 'Note(what: Each([Slot("attacked"), Slot("p")]), slot: "attacked")'
    return [
        f'ForEach(what: Players, slot: "p", do: [If(cond: {hit}, then: [{noted}])])',
        *(re.sub(r"\bX\b", 'Count(Slot("attacked"))', d) for d in does),
    ]


# ---- Prevention ----


@rule(
    r"untap (any number of target creatures)\. Prevent all combat damage that would be dealt to and dealt by those creatures this turn"
)
def out_of_the_fight(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 615.1]"""
    if t.targets:
        raise Refused(m[0])
    does = t.clause(f"untap {m[1]}")
    if t.players != [False]:
        raise Refused(m[0])
    shields = ", ".join(
        f"Replace(would: Damage({way}: [Among(Target(0))], combat: true), does: [Prevent(None)])"
        for way in ("to", "by")
    )
    return [*does, f"Rules(rules: [{shields}])"]


@rule(
    r"prevent all (combat )?damage that ([a-z]+) sources and ([a-z]+) sources would deal this turn"
)
def from_two_colors(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [f for i in (2, 3) for f in t.filters(f"{m[i]} permanent") if f.startswith("Color(")]
    if len(kinds) != 2:
        raise Refused(m[0])
    combat = ", combat: true" if m[1] else ""
    return [
        f"Rules(rules: [Replace(would: Damage(by: [OneOf([{', '.join(kinds)}])]{combat}), does: [Prevent(None)])])"
    ]


@rule(
    r"the next time damage would be dealt to target creature this turn, destroy that creature instead"
)
def it_breaks(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 614.9]"""
    ref = aim(t, "target creature")
    would = f"Damage(to: [Among({ref})], whole: true)"
    return [f"Rules(rules: [Replace(would: {would}, next: Time, does: [Do([Destroy({ref})])])])"]


@last_rule(
    r"((?s:.+))\. If you attacked this turn, instead ~ deals (\d+) damage to that permanent or player and the damage can't be prevented"
)
def sure_if_raiding(t: Text, m: re.Match[str]) -> list[str]:
    [first] = t.clause(m[1])
    if not re.fullmatch(r"Damage\(to: Target\(0\), amount: N\(\d+\)\)", first):
        raise Refused(m[0])
    better = [
        "Rules(rules: [Cant(what: PreventDamage(by: [This]))])",
        f"Damage(to: Target(0), amount: N({m[2]}))",
    ]
    return [
        f"If(cond: {t.condition('you attacked this turn')}, then: {listing(better)}, or_else: [{first}])"
    ]


@rule(
    r"if that player or that planeswalker's controller would gain life this turn, that player gains no life instead"
)
def no_life(t: Text, m: re.Match[str]) -> list[str]:
    who = either_player(t, m)
    return [f"Rules(rules: [Replace(would: GainLife(who: {who}), does: [Do([])])])"]


# ---- Auras that burn ----


@rule(
    r"each Aura attached to a (creature|land|permanent) deals (\d+) damage to the \1 it's attached to"
)
def every_aura(t: Text, m: re.Match[str]) -> list[str]:
    worn = f"[Type({m[1].title()})]" if m[1] != "permanent" else "[]"
    auras = f'All([Subtype("Aura"), AttachedTo({worn})])'
    return [f'Damage(source: {auras}, to: Host(Slot("source")), amount: N({m[2]}))']
