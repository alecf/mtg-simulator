"""Events, conditions and kinds of things that only one card or two ask about."""

from __future__ import annotations

import re

from ..parse import COLORS, NUM, Parser, Refused, Text, line_rule, listing, more, number, rule
from .library import exiled_before
from .triggers_conditions import settled

AURA = 'Host(All([Subtype("Aura")]))'
EQUIPMENT = 'Host(All([Subtype("Equipment")]))'
NOT_HAND = "[Library, Graveyard, Exile, Command, Outside]"
SIDE = {"you": "You", "an opponent": "Opponents", "a player": "Players"}


def about_spell(t: Text) -> bool:
    """Whether the event is about a spell, or a copy of one."""
    return bool(
        re.match(r"(?:AnyOf\(\[)?(?:Casts|Copies)\(", t.when or "")
    ) and "PlaysLand" not in (t.when or "")


# ---- Kinds of things ----


@more("filters", r"double-faced (.+)")
def double_faced(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "DoubleFaced"]


@more("filters", r"(lands?|creatures?|permanents?) of the chosen (type|color) an opponent controls")
def theirs_of_chosen(t: Text, m: re.Match[str]) -> list[str]:
    kind = [] if m[1].startswith("permanent") else t.filters(m[1])
    return [*kind, f'Chosen("{t.chosen(m[2])}")', "ControlledBy(Opponents)"]


# ---- Damage ----


@more(
    "event",
    r"(an? (?:red )?(?:instant or sorcery |creature or )?spell(?: you control)?) deals damage",
)
def spell_hits(t: Text, m: re.Match[str]) -> str:
    """Once for all that it deals at the same time."""
    kinds = {
        "an instant or sorcery spell you control": [
            "OneOf([Type(Instant), Type(Sorcery)])", "ControlledBy(You)",
        ],  # A copy as well.
        "a spell you control": ["Spell", "ControlledBy(You)"],
        "a red creature or spell": ["OneOf([Type(Creature), Spell])", "Color(Red)"],
    }  # fmt: skip
    if m[1] not in kinds:
        raise Refused(m[0])
    t.together, t.it, t.much = True, "Triggering", "TriggeringAmount"
    return f"Damage(source: {listing(kinds[m[1]])})"


@more("event", r"a red source you control deals damage to one or more permanents and/or players")
def red_hits(t: Text, m: re.Match[str]) -> str:
    t.together, t.it, t.much = True, "Triggering", "TriggeringAmount"
    return "Damage(source: [Color(Red), ControlledBy(You)])"


@more(
    "event",
    r"a source you control deals noncombat damage to a creature equal to that creature's toughness",
)
def exactly_enough(t: Text, m: re.Match[str]) -> str:
    t.provided.append("Compare(TriggeringAmount, Eq, Toughness(TriggeringOther))")
    t.it = t.that_player = None
    return "Damage(source: [ControlledBy(You)], to: [Type(Creature)], combat: false)"


@more("event", r"combat damage is dealt to you or a planeswalker you control")
def you_or_yours_hit(t: Text, m: re.Match[str]) -> str:
    """Once for each of those, however many deal it. [CR 603.2c]"""
    t.together, t.it = True, None
    to = "[OneOf([Among(You), AllOf([Type(Planeswalker), ControlledBy(You)])])]"
    return f"Damage(source: [], to: {to}, combat_only: true)"


@more(
    "event",
    r"an opponent is dealt damage by a (red) instant or sorcery spell you control or by a \1 planeswalker "
    r"you control",
)
def hit_by_either(t: Text, m: re.Match[str]) -> str:
    t.much, t.that_player, t.it = "TriggeringAmount", "TriggeringPlayer", None
    kinds = "OneOf([Type(Instant), Type(Sorcery), Type(Planeswalker)])"
    return f"Damage(source: [{kinds}, Color(Red), ControlledBy(You)], to: [Opponent])"


@more("event", r"a creature of the chosen color deals damage to you or (an? .+ you control)")
def chosen_color_hits(t: Text, m: re.Match[str]) -> str:
    t.much, t.it = "TriggeringAmount", "Triggering"
    to = f"OneOf([Among(You), AllOf({listing(t.filters(m[1].partition(' ')[2]))})])"
    return f'Damage(source: [Type(Creature), Chosen("{t.chosen("color")}")], to: [{to}])'


# ---- Spells and abilities ----


@more(
    "event",
    r"you play a land or cast a spell from (?:anywhere other than your hand|exile)|you play a card from exile",
)
def plays_from_elsewhere(t: Text, m: re.Match[str]) -> str:
    """ "From anywhere other than your hand" is said of both. [CR 305.1, 601.1a]"""
    t.it = "Triggering"
    if m[0].endswith("exile"):
        return (
            "AnyOf([PlaysLand(who: You, from: [Exile]), Casts(who: You, what: [CastFrom(Exile)])])"
        )
    return f"AnyOf([PlaysLand(who: You, from: {NOT_HAND}), Casts(who: You, what: [Not(CastFrom(Hand))])])"


@more("event", r"you cast an? (.*?)spell from your library")
def casts_from_library(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"you cast {'an' if m[1][:1] in 'aeiou' else 'a'} {m[1]}spell")
    if t.provided or not re.fullmatch(r"Casts\(who: You(, what: \[.*\])?\)", when):
        raise Refused(m[0])
    if ", what: [" in when:
        return when.removesuffix("])") + ", CastFrom(Library)])"
    return "Casts(who: You, what: [CastFrom(Library)])"


@more(
    "event",
    r"enchanted player casts a spell other than the first spell they cast each turn or copies a spell",
)
def not_the_first_or_copy(t: Text, m: re.Match[str]) -> str:
    often = "Compare(HowOften(when: Casts(who: Host(This))), Ge, N(2))"
    t.provided.append(f"AnyOf([Is(Triggering, [SpellCopy]), {often}])")
    t.it, t.that_player = "Triggering", "TriggeringPlayer"
    return "AnyOf([Casts(who: Host(This)), Copies(who: Host(This))])"


@more("event", r"you activate an ability that targets an? (creature or player|creature|player)")
def ability_that_targets(t: Text, m: re.Match[str]) -> str:
    """Never a mana ability, as those have no targets. [CR 605.1a]"""
    kinds = {"creature": "Type(Creature)", "player": "Player"}
    what = [kinds[k] for k in m[1].split(" or ")]
    aims = what[0] if len(what) == 1 else f"OneOf({listing(what)})"
    t.provided.append(f"Is(TriggeringOther, [Targets([{aims}])])")
    t.it = "TriggeringOther"
    return "Activates(who: You)"


@more("event", r"a spell you've cast is countered")
def yours_is_countered(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return "Countered(what: [Spell, WasCast(You)])"


@more("event", r"a permanent entering causes a triggered ability to trigger")
def entering_triggers(t: Text, m: re.Match[str]) -> str:
    t.it, t.that_player = "Triggering", "Controller(Triggering)"
    return "Triggers(Moves(to: Battlefield))"


@more("event", r"a spell or ability causes a player to shuffle their library")
def made_to_shuffle(t: Text, m: re.Match[str]) -> str:
    """Nothing else ever does, once the game has begun. [CR 701.24]"""
    t.that_player = "TriggeringPlayer"
    return "Shuffles(who: Players)"


@more(
    "event",
    r"you and/or at least one permanent you control becomes the target of a spell or ability an opponent controls",
)
def you_or_yours_targeted(t: Text, m: re.Match[str]) -> str:
    t.together, t.it, t.that_player = True, None, "Controller(TriggeringOther)"
    what = "OneOf([Among(You), AllOf([In(Battlefield), ControlledBy(You)])])"
    return f"Targeted(what: [{what}], by: [ControlledBy(Opponents)])"


# ---- What is done ----


@more("event", r"you foretell a card")
def foretells(t: Text, m: re.Match[str]) -> str:
    return "Does(act: Foretell, who: You)"


@more("event", r"an? (.+?) explores a (land|nonland) card")
def explores_such(t: Text, m: re.Match[str]) -> str:
    what, land = t.filters(m[1]), "Type(Land)"
    t.it = "Triggering"
    return (
        f"Does(act: Explore, what: {listing(what)}, "
        f"to: [{land if m[2] == 'land' else f'Not({land})'}])"
    )


@more("event", r"an? (.+?) exploits a non-Human creature")
def exploits_no_human(t: Text, m: re.Match[str]) -> str:
    t.it, t.that_other = None, "TriggeringOther"
    what = listing(t.filters(m[1]))
    return f'Does(act: Exploit, what: {what}, to: [Type(Creature), Not(Subtype("Human"))])'


@more("event", r"you put an? (?:(ability|art|name|power and toughness) )?sticker on an? (.+)")
def puts_sticker(t: Text, m: re.Match[str]) -> str:
    kinds = {
        "ability": "Ability",
        "art": "Art",
        "name": "Name",
        "power and toughness": "PowerToughness",
    }
    kind = f", kind: {kinds[m[1]]}" if m[1] else ""
    t.it = "Triggering"
    return f"PutsSticker(who: You{kind}, on: {listing(t.filters(m[2]))})"


# ---- Attacks ----


@more("event", r"you attack with ~ and/or your commander")
def with_commander(t: Text, m: re.Match[str]) -> str:
    t.it = None
    return "AttacksWith(who: You, what: [OneOf([This, AllOf([Commander, OwnedBy(You)])])])"


@more(
    "event",
    r"you attack enchanted opponent or a planeswalker they control or when they attack you or a planeswalker "
    r"you control",
)
def truce_broken(t: Text, m: re.Match[str]) -> str:
    def at(who: str) -> str:
        return f"[OneOf([Among({who}), AllOf([Type(Planeswalker), ControlledBy({who})])])]"

    t.it = None
    return (
        f"AnyOf([AttacksWith(who: You, whom: {at('Host(This)')}), "
        f"AttacksWith(who: Host(This), whom: {at('You')})])"
    )


@rule(
    r"that attacking player creates a tapped (\d+/\d+ .+? creature token(?: with \w+| named [A-Z][\w ]+)?) "
    r"that's attacking that opponent"
)
def attackers_token(t: Text, m: re.Match[str]) -> list[str]:
    if not (t.when or "").startswith("AttacksWith(who: Players, whom: [Opponent]"):
        raise Refused(m[0])
    made = t.effects(f"create a tapped {m[1]}.")
    if len(made) != 1 or not made[0].startswith("Create(token: ") or "tapped: true" not in made[0]:
        raise Refused(m[0])
    return [
        made[0].replace("Create(", "Create(who: TriggeringPlayer, ").removesuffix(")")
        + ", combat: Attacking(whom: TriggeringOther))"
    ]


@more("condition", r"that player has another opponent who isn't being attacked")
def someone_spared(t: Text, m: re.Match[str]) -> str:
    if not (t.when or "").startswith("AttacksWith(who: Players, whom: [Among(You)]"):
        raise Refused(m[0])
    spared = "[Player, Not(Among(You)), Not(AttackedBy(TriggeringPlayer))]"
    return f"Compare(Count(Those(OpponentsOf(TriggeringPlayer), {spared})), Ge, N(1))"


@more("condition", r"you or a player you're attacking has the initiative")
def initiative_at_stake(t: Text, m: re.Match[str]) -> str:
    theirs = "Those(Players, [Player, AttackedBy(You), Holds(Initiative)])"
    return f"AnyOf([Is(You, [Holds(Initiative)]), Compare(Count({theirs}), Ge, N(1))])"


@more("condition", r"an? ([A-Z]\w+) and an? ([A-Z]\w+) attacked this combat")
def both_attacked(t: Text, m: re.Match[str]) -> str:
    each = [f"Happened(when: Attacks(what: [{t.subtype(m[i])}]), during: Combat)" for i in (1, 2)]
    return f"AllOf({listing(each)})"


@more(
    "condition",
    r"at least one other ([A-Z]\w+) creature is blocking that creature and no non-\1 creatures are blocking "
    r"that creature",
)
def only_such_block(t: Text, m: re.Match[str]) -> str:
    if not re.fullmatch(r"Blocks\(what: \[This\], whom: .*each: true\)", t.when or ""):
        raise Refused(m[0])
    kind, there = t.subtype(m[1]), "BlockingWhat(TriggeringOther)"
    return (
        f"AllOf([Exists([Type(Creature), {kind}, {there}, Other]), "
        f"Not(Exists([Type(Creature), Not({kind}), {there}]))])"
    )


# ---- What it is, or was ----


@more("condition", r"it was (enchanted|equipped|enchanted or equipped)")
def was_worn(t: Text, m: re.Match[str]) -> str:
    """As it died: by the time that the ability resolves, its Auras are gone too. [CR 603.10a]"""
    if "from: Battlefield" not in (t.when or "") or t.it not in ("Triggering", "This"):
        raise Refused(m[0])
    by = {"enchanted": AURA, "equipped": EQUIPMENT}
    each = [f"Among({by[w]})" for w in m[1].split(" or ")]
    one = each[0] if len(each) == 1 else f"OneOf({listing(each)})"
    return settled(t, f"Is(Triggering, [{one}])")


@more("condition", r"an Aura you controlled was attached to it")
def wore_aura_of_yours(t: Text, m: re.Match[str]) -> str:
    if "from: Battlefield" not in (t.when or "") or t.it != "Triggering":
        raise Refused(m[0])
    return settled(t, 'Is(Triggering, [Among(Host(All([Subtype("Aura"), ControlledBy(You)])))])')


@more("condition", r"it wasn't sacrificed")
def not_sacrificed(t: Text, m: re.Match[str]) -> str:
    if "from: Battlefield, to: Graveyard" not in (t.when or "") or t.it != "Triggering":
        raise Refused(m[0])
    return settled(t, "Not(Is(Triggering, [Happened(when: Sacrifices(who: Players, what: []))]))")


@more("condition", r"its power was different from its base power")
def power_was_changed(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering" or "from: Battlefield" not in (t.when or ""):
        raise Refused(m[0])
    return "Not(Is(Triggering, [BasePower(Eq, Power(Triggering))]))"


@more("condition", r"it has (mutate|flash|convoke|delve|cascade|storm)")
def it_has(t: Text, m: re.Match[str]) -> str:
    return f"Is({t.thing('it')}, [Has({m[1].title()})])"


@more("condition", r"that spell targets only ~")
def only_this_is_targeted(t: Text, m: re.Match[str]) -> str:
    if not about_spell(t):
        raise Refused(m[0])
    return "Is(Triggering, [TargetsOnly([This])])"


@more(
    "condition",
    r"you cast it from (your hand|anywhere other than your hand)",
)
def cast_from_where(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering":
        raise Refused(m[0])
    hand = "WasCastFrom(Hand)" if m[1] == "your hand" else "Not(WasCastFrom(Hand))"
    return f"Is(Triggering, [WasCast(You), {hand}])"


@more("condition", r"it shares a card type with the exiled card")
def shares_with_exiled(t: Text, m: re.Match[str]) -> str:
    cards = exiled_before(t, "the exiled card")
    if not cards or not re.match(r"AnyOf\(\[PlaysLand\(", t.when or ""):
        raise Refused(m[0])
    return f"Is(Triggering, [SharesCardType({cards.ref})])"


@more("condition", r"that creature has greater power or toughness than ~")
def greater_either_way(t: Text, m: re.Match[str]) -> str:
    """The same as for evolve. [CR 702.100a]"""
    it = t.thing("that creature")
    each = [f"Compare({s}({it}), Gt, {s}(This))" for s in ("Power", "Toughness")]
    return f"AnyOf({listing(each)})"


@more("condition", rf"there are ({NUM}|[a-z-]+) or more (\w+) counters among (.+)")
def counters_among(t: Text, m: re.Match[str]) -> str:
    n = {"twenty-five": "N(25)"}.get(m[1]) or number(m[1])
    return f'Compare(Counters("{m[2]}", All({listing(t.filters(m[3]))})), Ge, {n})'


@more(
    "condition",
    r"you(?:'ve played a land or cast a spell this turn from anywhere other than your hand| didn't play a card "
    r"from exile this turn)",
)
def played_from_elsewhere(t: Text, m: re.Match[str]) -> str:
    not_ = "didn't" in m[0]
    when = plays_from_elsewhere(t.copy(), re.match(r".*", "exile" if not_ else "hand"))
    return f"Not(Happened(when: {when}))" if not_ else f"Happened(when: {when})"


@more("condition", r"you haven't added mana with this ability this turn")
def added_none(t: Text, m: re.Match[str]) -> str:
    if t.cards.about.count("dd ") > 1:
        raise Refused(m[0])  # It is known of the permanent, not of the ability.
    return "Not(Happened(when: AddsMana(who: You, what: [This])))"


@line_rule(r"Nonartifact creatures get ([+-]\d+)/([+-]\d+) as long as they all share a color\.")
def common_cause(p: Parser, m: re.Match[str]) -> list[str]:
    those = "Type(Creature), Not(Type(Artifact))"
    each = [f"Not(Exists([{those}, Not(Color({c}))]))" for c in COLORS.values()]
    boost = f"Boost(power: N({int(m[1])}), toughness: N({int(m[2])}))"
    return [f"Static(what: [{those}], only_if: AnyOf({listing(each)}), does: [{boost}])"]


# ---- The rest, each for one card or two ----


@more("condition", r"that spell(?:'s mana value is| has mana value) (\d+) or (greater|less)")
def costs_so_much(t: Text, m: re.Match[str]) -> str:
    if not about_spell(t):
        raise Refused(m[0])
    return f"Compare(ManaValue(Triggering), {'Ge' if m[2] == 'greater' else 'Le'}, N({m[1]}))"


@more("condition", r"its mana value is equal to 1 plus (the number of .+)")
def one_more_than(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering" and not about_spell(t):
        raise Refused(m[0])
    u = t.copy()
    return f"Compare(ManaValue(Triggering), Eq, Sum([N(1), {u.value(m[1])}]))"


@more("condition", r"you cast them")
def you_cast_them(t: Text, m: re.Match[str]) -> str:
    return t.condition("you cast it")


@more("condition", r"they were cast using web-slinging")
def slung(t: Text, m: re.Match[str]) -> str:
    return t.condition("its web-slinging cost was paid")


@more("condition", r"you've cast another (white|blue|black|red|green) spell this turn")
def cast_another(t: Text, m: re.Match[str]) -> str:
    """The spell that this was is one of them. [CR 400.7d]"""
    often = f"HowOften(when: Casts(who: You, what: [Color({m[1].title()})]))"
    return f"Compare({often}, Ge, If(WasCast(You), N(2), N(1)))"


@more("condition", r"the chosen player controls (a|no) nontoken permanents? of the chosen color")
def chosen_controls(t: Text, m: re.Match[str]) -> str:
    who = t.the_player("the chosen player") if hasattr(t, "the_player") else 'Linked("player")'
    there = f'Exists([Not(Token), Chosen("{t.chosen("color")}"), ControlledBy({who})])'
    return there if m[1] == "a" else f"Not({there})"


@more("event", r"the chosen player controls no nontoken permanents of the chosen color")
def chosen_controls_none(t: Text, m: re.Match[str]) -> str:
    return f"State({t.condition(m[0])})"


@more(
    "condition",
    r"it's the first instant spell, the first sorcery spell, or the first ([A-Z]\w+) spell other than ~ you've "
    r"cast this turn",
)
def first_of_a_kind(t: Text, m: re.Match[str]) -> str:
    """This one's own spell isn't counted, if that was cast this turn as well."""
    if t.when != "Casts(who: You)":
        raise Refused(m[0])
    kinds = {"Type(Instant)": "N(1)", "Type(Sorcery)": "N(1)"}
    kinds[t.subtype(m[1])] = "If(Is(This, [EnteredNow, WasCast(You)]), N(2), N(1))"
    each = [
        f"AllOf([Is(Triggering, [{k}]), "
        f"Compare(HowOften(when: Casts(who: You, what: [{k}])), Eq, {n})])"
        for k, n in kinds.items()
    ]
    return settled(t, f"AnyOf({listing(each)})")


@rule(
    r"you may have target opponent draw a card\. If you do, copy that spell\. You may choose new targets for "
    r"the copy"
)
def let_draw_and_copy(t: Text, m: re.Match[str]) -> list[str]:
    if not about_spell(t):
        raise Refused(m[0])
    who = t.target("target opponent")
    return [f"May(then: [Draw(who: {who}), Copy(what: Triggering, new_targets: true)])"]


@more("event", r"a creature card is put into an opponent's graveyard from their library")
def creature_milled(t: Text, m: re.Match[str]) -> str:
    t.it, t.moved, t.that_player = "Triggering", True, "Owner(Triggering)"
    return "Moves(what: [Type(Creature), OwnedBy(Opponents)], from: Library, to: Graveyard)"


@more("event", r"one or more opponents each lose exactly 1 life")
def lose_just_one(t: Text, m: re.Match[str]) -> str:
    t.provided.append("Compare(TriggeringAmount, Eq, N(1))")
    t.together = True
    return "LosesLife(who: Opponents)"


#: Nothing is like this: with it, damage to several players is one event for `together`.
NEVER = "Casts(who: You, what: [Spell, Not(Spell)])"


@more(
    "event",
    r"one or more opponents are dealt noncombat damage|(a source you control) deals noncombat damage to one or "
    r"more of your opponents during your turn",
)
def opponents_hit(t: Text, m: re.Match[str]) -> str:
    t.together, t.it = True, None
    if m[1]:
        # What several sources deal at once is once for each of them, unless it is only once a turn.
        if "This ability triggers only once each turn." not in t.cards.about:
            raise Refused(m[0])
        t.provided.append("TurnOf(You)")
    source = "[ControlledBy(You)]" if m[1] else "[]"
    return f"AnyOf([Damage(source: {source}, to: [Opponent], combat: false), {NEVER}])"


@more("event", r"an? (.+?) with one or more counters on it dies")
def with_counters_dies(t: Text, m: re.Match[str]) -> str:
    t.it, t.moved, t.much = "Triggering", True, "AllCounters(Triggering)"
    what = [*t.filters(m[1]), "HasCounter(None)"]
    return f"Moves(what: {listing(what)}, from: Battlefield, to: Graveyard)"


@more("event", r"~ or another creature with the same name deals combat damage to a player")
def namesake_hits(t: Text, m: re.Match[str]) -> str:
    t.it, t.much, t.that_player = "Triggering", "TriggeringAmount", "TriggeringPlayer"
    what = "OneOf([This, AllOf([Type(Creature), NameOf(This)])])"
    return f"Damage(source: [{what}], to: [Player], combat_only: true)"


@more("event", r"an opponent gains control of a permanent from you")
def taken_from_you(t: Text, m: re.Match[str]) -> str:
    """Not one that leaves the battlefield. [CR 603.10d]"""
    t.it = "Triggering"
    t.provided.append("Is(Now(Triggering), [In(Battlefield), ControlledBy(Opponents)])")
    return "LosesControl(who: You, what: [])"


@more(
    "event",
    r"you cast a spell from your graveyard or activate an ability of a card in your graveyard",
)
def uses_graveyard(t: Text, m: re.Match[str]) -> str:
    t.it = None
    return (
        "AnyOf([Casts(who: You, what: [CastFrom(Graveyard)]), "
        "Activates(who: You, what: [In(Graveyard), OwnedBy(You)])])"
    )


@more(
    "event",
    r"an instant or sorcery spell you control that targets only a single creature deals damage to that creature",
)
def hits_its_only_target(t: Text, m: re.Match[str]) -> str:
    t.it, t.much = None, "TriggeringAmount"
    t.provided.append("Is(TriggeringOther, [Among(TargetsOf(Triggering))])")
    source = (
        "OneOf([Type(Instant), Type(Sorcery)]), ControlledBy(You), TargetsOnly([Type(Creature)])"
    )
    return f"Damage(source: [{source}], to: [Type(Creature)])"


@more(
    "event",
    r"an opponent casts a creature spell that doesn't share a color with a creature you control",
)
def shares_no_color(t: Text, m: re.Match[str]) -> str:
    t.it, t.that_player = "Triggering", "TriggeringPlayer"
    mine = "All([Type(Creature), ControlledBy(You)])"
    return f"Casts(who: Opponents, what: [Type(Creature), Not(SharesColor({mine}))])"


@rule(r"counter that spell unless that player pays \{X\}, where X is its mana value")
def costs_double(t: Text, m: re.Match[str]) -> list[str]:
    if not (t.when or "").startswith("Casts("):
        raise Refused(m[0])
    return [
        "MayPay(who: TriggeringPlayer, cost: [Generic(ManaValue(Triggering))], "
        "or_else: [Counter(Triggering)])"
    ]


@rule(r"counter that ability unless its controller pays (\{\d+\})")
def counter_ability(t: Text, m: re.Match[str]) -> list[str]:
    if not (t.when or "").startswith("Triggers("):
        raise Refused(m[0])
    return [
        f'MayPay(who: Controller(Triggering), cost: [Mana("{m[1]}")], or_else: [Counter(Triggering)])'
    ]


@rule(r"copy that ability\. You may choose new targets for the copy")
def copy_activated(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "TriggeringOther" or not (t.when or "").startswith("Activates("):
        raise Refused(m[0])
    return ["Copy(what: TriggeringOther, new_targets: true)"]


@more(
    "event",
    r"you cast an instant or sorcery spell that targets only ~ or activate an ability that targets only ~",
)
def spell_or_ability_at_this(t: Text, m: re.Match[str]) -> str:
    t.provided.append(
        "Is(Each([Those(Triggering, [Spell]), TriggeringOther]), [TargetsOnly([This])])"
    )
    t.it = None
    return "AnyOf([Casts(who: You, what: [OneOf([Type(Instant), Type(Sorcery)])]), Activates(who: You)])"


@rule(r"copy that spell or ability\. You may choose new targets for the copy")
def copy_either(t: Text, m: re.Match[str]) -> list[str]:
    if "Activates(" not in (t.when or "") or not about_spell(t):
        raise Refused(m[0])
    return ["Copy(what: Each([Those(Triggering, [Spell]), TriggeringOther]), new_targets: true)"]


@more("condition", r"it targets one or more other permanents you control")
def targets_others(t: Text, m: re.Match[str]) -> str:
    if not about_spell(t):
        raise Refused(m[0])
    return "Is(Triggering, [Targets([In(Battlefield), ControlledBy(You), Other])])"


@rule(r"create a token that's a copy of one of those permanents")
def copy_of_one_targeted(t: Text, m: re.Match[str]) -> list[str]:
    if (
        not about_spell(t)
        or "it targets one or more other permanents you control" not in t.cards.about
    ):
        raise Refused(m[0])
    slot = t.new_slot()
    those = "Among(TargetsOf(Triggering)), ControlledBy(You), Other"
    return [
        f'Choose(from: [{those}], slot: "{slot}")',
        f'Create(token: CopyOf(of: Slot("{slot}")))',
    ]


@rule(
    r"for each opponent, create a (\d+/\d+ .+? creature token) that's tapped and attacking that player"
)
def one_at_each(t: Text, m: re.Match[str]) -> list[str]:
    made = t.effects(f"create a {m[1]}.")
    if len(made) != 1 or not made[0].startswith("Create(token: "):
        raise Refused(m[0])
    return [made[0].removesuffix(")") + ", tapped: true, combat: AttackingPlayers(Opponents))"]


@rule(
    r"you may search your library for (a creature card) with the same total power and toughness, "
    r"(put it onto the battlefield, then shuffle)"
)
def as_big_altogether(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "Triggering":
        raise Refused(m[0])
    found = listing(t.effects(f"you may search your library for {m[1]}, {m[2]}."))[1:-1]
    if found.count("Type(Creature)") != 1:
        raise Refused(m[0])
    size = "PowerAndToughness(Eq, Sum([Power(Triggering), Toughness(Triggering)]))"
    return [found.replace("Type(Creature)", f"Type(Creature), {size}")]


@rule(
    r"that player may draw an additional card\. If they do, spells they cast this turn cost (\{\d+\}) more to cast"
)
def draws_for_a_price(t: Text, m: re.Match[str]) -> list[str]:
    if t.that_player != "TriggeringPlayer":
        raise Refused(m[0])
    slot, they = t.new_slot(), t.new_slot()
    # In what spells are like, `TriggeringPlayer` is whoever casts them.
    dearer = f'CostChange(of: Spells(cast_by: Slot("{they}")), by: More([Mana("{m[1]}")]))'
    return [
        f'Note(what: TriggeringPlayer, slot: "{they}")',
        f'May(who: TriggeringPlayer, then: [Draw(who: TriggeringPlayer, slot: "{slot}")])',
        f'If(cond: Compare(Count(Slot("{slot}")), Ge, N(1)), then: [Rules(rules: [{dearer}])])',
    ]


@line_rule(
    r"When a player other than ~'s owner controls it, that player sacrifices it\. If the player does, ~ deals "
    r"(\d+) damage to the player\."
)
def bombshell(p: Parser, m: re.Match[str]) -> list[str]:
    """Whoever controls it controls the ability. [CR 113.8]"""
    hit = f"Damage(to: You, amount: N({m[1]}))"
    return [
        "Triggered(when: State(Is(This, [Not(OwnedBy(You))])), body: (effects: "
        f"[MayPay(must: true, cost: [Sacrifice(what: [This])], then: [{hit}])]))"
    ]


@rule(r"~ deals that much damage to that creature's or spell's controller")
def back_to_controller(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "Triggering" or t.much != "TriggeringAmount":
        raise Refused(m[0])
    return ["Damage(to: Controller(Triggering), amount: TriggeringAmount)"]


@more("event", r"an opponent casts a spell with mana value of the chosen quality")
def of_chosen_parity(t: Text, m: re.Match[str]) -> str:
    if "choose odd or even" not in t.cards.about:
        raise Refused(m[0])
    even = "Is(Triggering, [EvenManaValue])"
    t.provided.append(
        f'AnyOf([AllOf([Chose("parity", "even"), {even}]), AllOf([Chose("parity", "odd"), Not({even})])])'
    )
    t.it, t.that_player = "Triggering", "TriggeringPlayer"
    return "Casts(who: Opponents)"


@line_rule(r"Each creature spell you cast costs (\{\d+\}) less to cast if it has mutate\.")
def mutate_costs_less(p: Parser, m: re.Match[str]) -> list[str]:
    those = "Spells(cast_by: You, what: [Type(Creature), Has(Mutate)])"
    return [f'CostChange(of: {those}, by: Less(mana: "{m[1]}"))']


@more("condition", r"the exploited creature had power (\d+) or greater")
def exploited_had(t: Text, m: re.Match[str]) -> str:
    if "act: Exploit" not in (t.when or ""):
        raise Refused(m[0])
    return f"Is(TriggeringOther, [Power(Ge, N({m[1]}))])"


@rule(
    r"copy the spell for each other creature that spell could target\. Each copy targets a different one of "
    r"those creatures"
)
def copy_for_all_others(t: Text, m: re.Match[str]) -> list[str]:
    if not about_spell(t) or "if that spell targets only ~" not in t.cards.about:
        raise Refused(m[0])
    return ["Copy(what: Triggering, each: All([Type(Creature), Other]))"]


@rule(r"transform (up to one other target double-faced artifact you control)")
def transform_other(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Transform({t.target(m[1])})"]
