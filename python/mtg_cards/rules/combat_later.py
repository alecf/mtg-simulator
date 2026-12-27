"""Destruction that something follows from, combat, and life in the words of single cards, with what
the engine can tell of what an instruction has really done."""

from __future__ import annotations

import re

from ..parse import FINISH, Parser, Refused, Text, last_rule, line_rule, listing, more, rule
from .combat import aim
from .combat_singles import only_target

GONE = 'Slot("destroyed")'
THEIRS = f"Controller({GONE})"


# ---- That much ----

SOME = r"you sacrificed one or more [a-z]+ this turn|one or more creatures died this turn"


def kind(t: Text, p: str) -> str:
    """What a card in a library has to be."""
    return listing(t.noun(re.sub(r"^an? | card$", "", p), card=True))


@rule(r"([^\"]*\bthat (?:much|many)\b[^\"]*)")
def as_many_as_removed(t: Text, m: re.Match[str]) -> list[str]:
    """As counters were removed to pay for the ability, or as were counted before. [CR 608.2h]"""
    if t.much is not None:
        raise Refused(m[0])
    if t.removed:
        t.much = "X"
        return t.clause(m[0])
    so = re.search(rf", if ({SOME}), {re.escape(m[0])}", t.cards.about)
    if not so or not t.when.startswith("Step("):
        raise Refused(m[0])
    # "If one or more creatures died this turn, you gain that much life."
    found = t.copy().condition(re.sub(r"\bone or more ([a-z]+)s\b", r"a \1", so[1]))
    if not found.startswith("Happened(when: "):
        raise Refused(m[0])
    t.much = "HowOften" + found.removeprefix("Happened")
    return t.clause(m[0])


# ---- What was destroyed ----


def destroyed(t: Text, text: str) -> list[str]:
    """This instruction, and a slot with what it really destroyed."""
    [does] = t.clause(text)
    if not does.startswith("Destroy("):
        raise Refused(text)
    return [does, 'ThisWay("destroyed")']


@rule(
    r"(destroy target [^.,\"]+)\. If that permanent is destroyed this way, its controller exiles cards from the top of "
    r"their library until they exile (a [^.,\"]+? card), then they may cast that card without paying its mana cost"
)
def another_for_it(t: Text, m: re.Match[str]) -> list[str]:
    first = destroyed(t, m[1])
    only_target(t)
    like = kind(t, m[2])
    until = f'ExileUntil(who: {THEIRS}, until: {like}, slot: "it", all: "all")'
    cast = f'CastFree(who: {THEIRS}, what: Slot("it"))'
    return [*first, f"If(cond: Compare(Count({GONE}), Ge, N(1)), then: [{until}, {cast}])"]


@rule(
    r"(destroy all [^.,\"]+)\. For each land destroyed this way, its controller may search their library for (an? [^.,\"]+? card) "
    r"and put it onto the battlefield( tapped)?\. Then each player who searched their library this way shuffles"
)
def new_land(t: Text, m: re.Match[str]) -> list[str]:
    first = destroyed(t, m[1])
    who = 'Controller(Slot("one"))'
    like = kind(t, m[2])
    find = f'Search(who: {who}, what: {like}, slot: "it")'
    put = f'Move(what: Slot("it"), to: Battlefield, under: Owner{", tapped: true" if m[3] else ""})'
    note = f'Note(what: Each([Slot("searched"), {who}]), slot: "searched")'
    return [
        *first,
        f'ForEach(what: {GONE}, slot: "one", do: [May(who: {who}, then: [{find}, {put}, {note}])])',
        'Shuffle(who: Slot("searched"))',
    ]


@rule(
    r"(destroy X target [^.,\"]+)\. For each permanent destroyed this way, its controller reveals cards from the top of their "
    r"library until (an? [^.,\"]+ card) is revealed and exiles that card\. Those players put the exiled cards onto the "
    r"battlefield, then shuffle"
)
def something_else(t: Text, m: re.Match[str]) -> list[str]:
    first = destroyed(t, m[1])
    who = 'Controller(Slot("one"))'
    like = kind(t, m[2])
    seen = f'Note(what: TopUntil(of: {who}, what: {like}), slot: "seen")'
    take = f'Move(what: Those(Slot("seen"), {like}), to: Exile, slot: "found")'
    all_ = 'Note(what: Each([Slot("exiled"), Slot("found")]), slot: "exiled")'
    those = f'Note(what: Each([Slot("whose"), {who}]), slot: "whose")'
    return [
        *first,
        f'ForEach(what: {GONE}, slot: "one", do: [{seen}, Reveal(what: Slot("seen")), {take}, {all_}, {those}])',
        'Move(what: Slot("exiled"), to: Battlefield, under: Owner)',
        'Shuffle(who: Slot("whose"))',
    ]


@rule(
    r"(destroy any number of target [^.,\"]+)\. Choose a planeswalker you control\. Put (one|two|three) loyalty counters on it "
    r"for each planeswalker destroyed this way"
)
def feeds_on_them(t: Text, m: re.Match[str]) -> list[str]:
    n = {"one": 1, "two": 2, "three": 3}[m[2]]
    return [
        *destroyed(t, m[1]),
        'Choose(from: [Type(Planeswalker), ControlledBy(You)], slot: "one")',
        f'PutCounters(kind: "loyalty", count: Times({n}, Count({GONE})), on: Slot("one"))',
    ]


@rule(r"(destroy all lands or all creatures)\. Creatures destroyed this way can't be regenerated")
def either_kind(t: Text, m: re.Match[str]) -> list[str]:
    [does] = t.clause(m[1])
    if does.count("Destroy(All([Type(Creature)]))") != 1:
        raise Refused(m[0])
    return [does.replace("Destroy(All([Type(Creature)", "DestroyForGood(All([Type(Creature)")]


# ---- Damage ----


@more("event", r"([^,\"]+ is dealt) excess (non)?combat damage")
def too_much(t: Text, m: re.Match[str]) -> str:
    """[CR 120.10]"""
    found = t.event(f"{m[1]} excess damage")
    if not re.fullmatch(r"Excess\(what: \[.+\]\)", found):
        raise Refused(m[0])
    return f"{found[:-1]}, combat: Some({'false' if m[2] else 'true'}))"


@rule(r"~ deals damage equal to the excess to any target other than that permanent")
def spills_over(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Excess(") or t.targets:
        raise Refused(m[0])
    ref = aim(t, "any target")
    t.targets[-1] = "(what: [AnyTarget, Not(Among(Triggering))])"
    return [f"Damage(to: {ref}, amount: TriggeringAmount)"]


@more(
    "value", r"(\d+) plus the number of instant and sorcery spells cast before that spell this turn"
)
def before_that(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts("):
        raise Refused(m[0])
    kinds = "[OneOf([Type(Instant), Type(Sorcery)])]"
    return f"Sum([N({m[1]}), EarlierCasts(of: Triggering, who: Players, what: {kinds})])"


@rule(
    r"it deals (\d+) damage to each of up to one target creature, up to one target player, and/or up to one target planeswalker"
)
def one_of_each(t: Text, m: re.Match[str]) -> list[str]:
    refs = [aim(t, f"up to one target {w}") for w in ("creature", "player", "planeswalker")]
    return [f"Damage(to: Each([{', '.join(refs)}]), amount: N({m[1]}))"]


@rule(
    r"it deals that much damage to target planeswalker that player controls or battle that player protects"
)
def theirs_as_well(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Damage\(source: \[This\], to: \[(?:Player|Opponent)\]", t.when) or t.targets:
        raise Refused(m[0])
    who = "TriggeringPlayer"
    t.targets.append(
        f"(what: [OneOf([AllOf([Type(Planeswalker), ControlledBy({who})]), AllOf([Type(Battle), ProtectedBy({who})])])])"
    )
    t.players.append(False)
    return ["Damage(to: Target(0), amount: TriggeringAmount)"]


@rule(
    r"it deals (\d+) damage to another target battle or opponent and (\d+) damage to up to one target creature"
)
def at_two_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    t.targets += ["(what: [OneOf([AllOf([Type(Battle), Other]), Opponent])])"]
    t.players += [False]
    ref = aim(t, "up to one target creature")
    return [f"Damage(to: Target(0), amount: N({m[1]}))", f"Damage(to: {ref}, amount: N({m[2]}))"]


@more(
    "event",
    r"(an? [^,\"]*spell) you control deals damage",
)
def by_a_spell(t: Text, m: re.Match[str]) -> str:
    """Once, whatever it deals damage to at the same time. [CR 603.2c]"""
    like = listing(["Spell", *t.spell_cast(m[1]), "ControlledBy(You)"])
    t.together = True
    never = "Casts(who: You, what: [Spell, Not(Spell)])"
    return f"AnyOf([Damage(source: {like}), {never}])"


@more(
    "event",
    r"an opponent is dealt damage by a (red) instant or sorcery spell you control or by a \1 planeswalker you control",
)
def by_red_ones(t: Text, m: re.Match[str]) -> str:
    kinds = "OneOf([AllOf([Spell, OneOf([Type(Instant), Type(Sorcery)])]), AllOf([In(Battlefield), Type(Planeswalker)])])"
    return f"Damage(source: [Color({m[1].title()}), ControlledBy(You), {kinds}], to: [Opponent])"


# ---- Life ----


@rule(r"sacrifice a permanent for each 1 life you lost")
def pays_in_kind(t: Text, m: re.Match[str]) -> list[str]:
    if t.when != "LosesLife(who: You)":
        raise Refused(m[0])
    return ["Sacrifice(who: You, what: [], count: TriggeringAmount)"]


@rule(
    r"for each 1 life you lost, exile a permanent you control or a card from your hand or graveyard"
)
def pays_with_anything(t: Text, m: re.Match[str]) -> list[str]:
    if t.when != "LosesLife(who: You)":
        raise Refused(m[0])
    there = [
        "AllOf([In(Battlefield), ControlledBy(You)])",
        "AllOf([In(Hand), OwnedBy(You)])",
        "AllOf([In(Graveyard), OwnedBy(You)])",
    ]
    n = "TriggeringAmount"
    return [
        f'Choose(from: [OneOf({listing(there)})], min: {n}, max: {n}, slot: "gone")',
        'Move(what: Slot("gone"), to: Exile)',
    ]


@rule(
    r"that player mills a card for each 1 damage dealt to them\. If the player mills ([^,\"]+) this way, you ([^.\"]+)"
)
def by_the_wound(t: Text, m: re.Match[str]) -> list[str]:
    one = re.fullmatch(r"at least one ([a-z]+ card)", m[1])
    if not one or not t.when.startswith("Damage(") or "to: [Player]" not in t.when:
        raise Refused(m[0])
    return t.effects(
        f"That player mills that many cards. If at least one {one[1]} was milled this way, {m[2]}."
    )


@last_rule(
    r"(target opponent loses life equal to [^.\"]+)\. If no life is lost this way, ([^.\"]+)"
)
def if_none_is_lost(t: Text, m: re.Match[str]) -> list[str]:
    [lose] = t.clause(m[1])
    if not lose.startswith("LoseLife(") or "slot: " in lose:
        raise Refused(m[0])
    then = t.clause(m[2])
    return [
        f'{lose[:-1]}, slot: "lost")',
        f'If(cond: Compare(Stored("lost"), Eq, N(0)), then: {listing(then)})',
    ]


# ---- Spells and fights ----


@rule(
    r"if you attacked this turn, (when you next cast an? [^.,\"]+ this turn, copy that spell) an additional time"
    r"(\. You may choose new targets for the copy)"
)
def once_more(t: Text, m: re.Match[str]) -> list[str]:
    """The same as the ability before it, once again."""
    cond = t.condition("you attacked this turn")
    then = t.effects(f"{m[1][:1].upper()}{m[1][1:]}{m[2]}.")
    return [f"If(cond: {cond}, then: {listing(then)})"]


@rule(
    r"put a \+1/\+1 counter on (target creature you control) if its power is (\d+) or greater\. Then that creature gets "
    r"\+(\d)/\+(\d) until end of turn and fights (target creature you don't control)"
)
def roused(t: Text, m: re.Match[str]) -> list[str]:
    mine, theirs = aim(t, m[1]), aim(t, m[5])
    put = f'PutCounters(kind: "+1/+1", on: {mine})'
    grows = f"Boost(power: N({m[3]}), toughness: N({m[4]}))"
    return [
        f"If(cond: Is({mine}, [Power(Ge, N({m[2]}))]), then: [{put}])",
        f"Lasting(what: {mine}, does: [{grows}])",
        f"Fight({mine}, {theirs})",
    ]


# ---- Combat ----


@rule(
    r"each creature you control attacking a player gets \+1/\+0 until end of turn for each creature that player controls"
)
def by_their_numbers(t: Text, m: re.Match[str]) -> list[str]:
    who = 'Slot("who")'
    those = f"All([Type(Creature), ControlledBy(You), AttackingWhom({who})])"
    n = f"Count(All([Type(Creature), ControlledBy({who})]))"
    return [
        f'ForEach(what: Players, slot: "who", do: [Lasting(what: {those}, does: [Boost(power: {n})])])'
    ]


@rule(r"destroy (target [^.,\"]+?) of that player's choice that one of your opponents controls")
def they_pick(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Damage\(source: \[This\], to: \[Player\]", t.when) or t.targets:
        raise Refused(m[0])
    ref = aim(t, f"{m[1]} an opponent controls")
    t.targets[0] = t.targets[0][:-1] + ", by: TriggeringPlayer)"
    return [f"Destroy({ref})"]


@more("condition", r"a ([A-Z]\w+) and a ([A-Z]\w+) attacked this combat")
def both_attacked(t: Text, m: re.Match[str]) -> str:
    each = [
        f"Happened(when: Attacks(what: {listing(t.filters(k))}), during: Combat)"
        for k in (m[1], m[2])
    ]
    return f"AllOf([{', '.join(each)}])"


@more("condition", r"you or a player you're attacking has the initiative")
def any_of_us(t: Text, m: re.Match[str]) -> str:
    return "Exists([Player, OneOf([Among(You), AttackedBy(You)]), Holds(Initiative)])"


@rule(r"they can't attack you or planeswalkers you control this turn")
def kept_away(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(who: Opponents"):
        raise Refused(m[0])
    whom = "Each([You, All([Type(Planeswalker), ControlledBy(You)])])"
    what = "[Type(Creature), ControlledBy(TriggeringPlayer)]"
    return [f"Rules(rules: [Cant(what: Attack(what: {what}, whom: Some({whom})))])"]


#: Stands before what is done before the fight, until all of the text is read.
BEFORE = "BeforeItFights"


@rule(
    r"the creature you control gets \+(\d)/\+(\d) until end of turn before it fights if ([^.\"]+)"
)
def stronger_first(t: Text, m: re.Match[str]) -> list[str]:
    """Said after the fight, but done before."""
    if t.players != [False, False] or "ControlledBy(You)" not in t.targets[0] or t.when:
        raise Refused(m[0])
    grows = f"Lasting(what: Target(0), does: [Boost(power: N({m[1]}), toughness: N({m[2]}))])"
    return [BEFORE, f"If(cond: {t.condition(m[3])}, then: [{grows}])"]


def before_it_fights(t: Text, found: list[str]) -> list[str]:
    if BEFORE not in found:
        return found
    if len(found) != 3 or found[0] != "Fight(Target(0), Target(1))":
        raise Refused("what comes before the fight")
    return [found[2], found[0]]


FINISH.append(before_it_fights)


@rule(
    r"~ deals X damage to target creature, where X is (\d+) plus the number of cards in your graveyard that are instant "
    r"cards, sorcery cards, and/or have an Adventure"
)
def by_the_spells_spent(t: Text, m: re.Match[str]) -> list[str]:
    ref = aim(t, "target creature")
    kinds = "OneOf([Type(Instant), Type(Sorcery), HasAdventure])"
    n = f"Count(All([In(Graveyard), OwnedBy(You), {kinds}]))"
    return [f"Damage(to: {ref}, amount: Sum([N({m[1]}), {n}]))"]


# ---- More of the kind ----


@more("player", r"each opponent who lost (\d+) or more life this turn")
def who_lost_much(t: Text, m: re.Match[str]) -> str:
    return f"All([Opponent, LostLife(Ge, N({m[1]}))])"


@more("each", r"card they own in exile with an? ([a-z]+) counter on it")
def marked_and_gone(t: Text, m: re.Match[str]) -> str:
    who = t.player("they")
    return f'Count(All([In(Exile), OwnedBy({who}), HasCounter(Some("{m[1]}"))]))'


@more("each", r"card type among those cards")
def kinds_among_them(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Moves(") or not t.together:
        raise Refused(m[0])
    return "TypesAmong(Triggering)"


@rule(r"that player discards cards equal to the damage")
def as_many_as_the_damage(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Damage(") or t.together:
        raise Refused(m[0])
    return t.clause("that player discards that many cards")


@last_rule(r"at end of combat, destroy it and all creatures it blocked this turn")
def takes_them_along(t: Text, m: re.Match[str]) -> list[str]:
    if t.when != "Blocks(what: [This])":
        raise Refused(m[0])
    met = "Happened(when: BecomesBlocked(what: [], by: [This]))"
    those = f"Destroy(Each([This, All([Type(Creature), {met}])]))"
    end = "Step(step: EndCombat, whose: Players)"
    return [f"Delayed(ability: (when: {end}, body: (effects: [{those}])))"]


@last_rule(r"at the beginning of the next combat this turn, ([^\"]+)")
def in_the_next_combat(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.7]"""
    if len(t.targets) != 1 or "target" in m[1]:
        raise Refused(m[0])
    does = t.effects(f"{m[1][:1].upper()}{m[1][1:].rstrip('.')}.")
    if len(t.targets) != 1 or "Trigger" in str(does) or "Remember(" in str(does):
        raise Refused(m[0])
    begins = "Step(step: BeginCombat, whose: Players)"
    return [
        f"Delayed(this_turn: true, next: true, ability: (when: {begins}, body: (effects: {listing(does)})))"
    ]


@rule(
    r"choose another attacking creature with lesser power\. That creature gains ([a-z ]+) until end of turn"
)
def the_lesser(t: Text, m: re.Match[str]) -> list[str]:
    ref = only_target(t, "Attacking")
    [gains] = t.clause(f"~ gains {m[1]} until end of turn")
    if not gains.startswith("Lasting(what: This, "):
        raise Refused(m[0])
    those = f"[Type(Creature), Attacking, Not(Among({ref})), Power(Lt, Power({ref}))]"
    return [
        f'Choose(from: {those}, slot: "lesser")',
        gains.replace("what: This", 'what: Slot("lesser")', 1),
    ]


@last_rule(
    r"(~ deals \d+ damage to you unless you [^.\"]+)\. If (?:~|it) deals damage to you this way, tap (?:~|it)"
)
def tapped_if_unpaid(t: Text, m: re.Match[str]) -> list[str]:
    does = t.clause(m[1])
    hit = re.findall(r"Damage\(to: You, amount: N\(\d+\)\)", str(does))
    if len(does) != 1 or len(hit) != 1:
        raise Refused(m[0])
    then = 'If(cond: Compare(Count(Slot("hurt")), Ge, N(1)), then: [Tap(This)])'
    return [does[0].replace(hit[0], f'{hit[0][:-1]}, dealt: Some("hurt")), {then}')]


@last_rule(
    r"(~ deals (\d+) damage divided as you choose among [^.\"]+)\. If at least seven (red) mana was spent to cast this spell, "
    r"instead ~ deals \2 damage to each of those permanents and/or players"
)
def all_of_it_to_each(t: Text, m: re.Match[str]) -> list[str]:
    [hit] = t.clause(m[1])
    if t.when or len(t.targets) != 1:
        raise Refused(m[0])
    cond = f"Compare(ManaSpent({m[3].title()}), Ge, N(7))"
    return [f"If(cond: {cond}, then: [Damage(to: Target(0), amount: N({m[2]}))], or_else: [{hit}])"]


@last_rule(
    r"(those creatures gain first strike until end of turn, then draw a card)\. Whenever either of those creatures deals "
    r"combat damage to a player this combat, put a \+1/\+1 counter on it"
)
def the_two_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("AttacksWith(who: You") or t.targets:
        raise Refused(m[0])
    does = t.effects(f"{m[1][:1].upper()}{m[1][1:]}.")
    hit = 'Damage(source: [Among(Slot("two"))], to: [Player], combat_only: true)'
    grows = 'PutCounters(kind: "+1/+1", on: Triggering)'
    return [
        'Note(what: Triggering, slot: "two")',
        *does,
        f"Delayed(until: Some(EndOfCombat), ability: (when: {hit}, body: (effects: [{grows}])))",
    ]


@last_rule(
    r"(look at the top [^\"]+ onto the battlefield tapped and attacking\. Put the rest [^.\"]+)\. "
    r"Return that creature to its owner's hand at end of combat"
)
def back_to_hand(t: Text, m: re.Match[str]) -> list[str]:
    does = t.effects(f"{m[1][:1].upper()}{m[1][1:]}.")
    end = "combat: Some(Attacking()))"
    there = [i for i, d in enumerate(does) if d.startswith("Move(") and d.endswith(end)]
    if len(there) != 1:
        raise Refused(m[0])
    [i] = there
    does[i] = f'{does[i][:-1]}, slot: "joined")'
    ends = "when: Step(step: EndCombat, whose: Players)"
    gone = 'Move(what: Slot("joined"), to: Hand)'
    return [*does, f"Delayed(ability: ({ends}, body: (effects: [{gone}])))"]


@line_rule(
    r"([^\":]+): Put this card from your hand onto the battlefield( tapped and attacking)?\."
)
def from_the_hand(p: Parser, m: re.Match[str]) -> list[str]:
    [does] = p.activated(f"{m[1]}: Draw a card.")
    if "zone: " in does or "This" in does or does.count("Draw(who: You)") != 1:
        raise Refused(m[0])
    how = ", tapped: true, combat: Some(Attacking())" if m[2] else ""
    return [
        does.replace("Draw(who: You)", f"Move(what: This, to: Battlefield{how})").replace(
            "body: ", "zone: Hand, body: ", 1
        )
    ]


@line_rule(r"([^\":]+: [^\"]+)\. You can't activate this ability during combat\.")
def but_in_combat(p: Parser, m: re.Match[str]) -> list[str]:
    [does] = p.activated(f"{m[1]}.")
    if "only_if: " in does:
        raise Refused(m[0])
    return [does.replace("body: ", "only_if: Not(Combat(during: true)), body: ", 1)]


@last_rule(
    r"(~ deals \d+ damage to target creature, planeswalker, or battle)\. (Look at the top) X (cards of your library), where X is "
    r"the excess damage dealt this way\. You may exile one of those cards\. (Put the rest on the bottom of your library in a "
    r"random order)\. You may play the exiled card this turn"
)
def finds_in_the_rubble(t: Text, m: re.Match[str]) -> list[str]:
    [hit] = t.clause(m[1])
    if "excess: " in hit or t.when:
        raise Refused(m[0])
    some = 'Slot("top")'
    return [
        f'{hit[:-1]}, excess: Some("excess"))',
        'Note(what: Top(count: Stored("excess")), slot: "top")',
        f"Reveal(what: {some}, to: You)",
        f'Choose(from: [In(Library), Among({some})], min: N(0), slot: "one")',
        'Move(what: Slot("one"), to: Exile, slot: "exiled")',
        f'Move(what: Those({some}, [Not(Among(Slot("one")))]), to: Library, bottom: true, random: true)',
        'Rules(rules: [MayPlay(what: Slot("exiled"))])',
    ]


@rule(r"it deals (\d+) damage to each player who doesn't have max speed")
def the_slow_ones(t: Text, m: re.Match[str]) -> list[str]:
    who = 'Slot("who")'
    hit = f"Damage(to: {who}, amount: N({m[1]}))"
    return [
        f'ForEach(what: Players, slot: "who", do: [If(cond: Compare(Speed({who}), Lt, N(4)), then: [{hit}])])'
    ]


@rule(
    r"for each player, choose a creature with power (\d+) or less that player controls\. Then destroy all creatures except "
    r"creatures chosen this way"
)
def one_small_one_each(t: Text, m: re.Match[str]) -> list[str]:
    those = f'[Type(Creature), Power(Le, N({m[1]})), ControlledBy(Slot("who"))]'
    one = f'Choose(from: {those}, slot: "one")'
    keep = 'Note(what: Each([Slot("spared"), Slot("one")]), slot: "spared")'
    return [
        f'ForEach(what: Players, slot: "who", do: [{one}, {keep}])',
        'Destroy(All([Type(Creature), Not(Among(Slot("spared")))]))',
    ]


@rule(r"choose ([a-z]+) or ([a-z]+) at random\. ~ gains that ability until end of turn")
def by_chance(t: Text, m: re.Match[str]) -> list[str]:
    either = [t.clause(f"~ gains {m[i]} until end of turn") for i in (1, 2)]
    first, second = (listing(e) for e in either)
    return [
        'ChooseNumber(min: 1, max: N(2), random: true, slot: "which")',
        f'If(cond: Compare(Stored("which"), Eq, N(1)), then: {first}, or_else: {second})',
    ]
