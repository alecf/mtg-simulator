"""Secret votes, what a spell or ability has exiled, and more that only one or two cards say.

Each line is read as a whole, word for word.
"""

import re

from ..parse import Parser, Refused, Text, line_rule, listing, rule

CREATURE = "Type(Creature)"
MINE = "ControlledBy(You)"
YARD = "In(Graveyard), OwnedBy(You)"
ENTERS = "Moves(what: [This], to: Battlefield)"
ANY = "min: N(0), max: N(1000)"


def aim(t: Text, *targets: str) -> None:
    """The targets of what is read as a whole."""
    if t.targets:
        raise Refused("another target")
    t.targets.extend(targets)
    t.players.extend([False] * len(targets))


# ---- Votes ----


@line_rule(r"Whenever ~ enters or attacks, each player secretly votes for a player, then those votes are revealed\. Each player draws a card for each vote they received\. Each player who received no votes may put a permanent card from their hand onto the battlefield\.")  # fmt: skip
def council(p: Parser, m: re.Match[str]) -> list[str]:
    """First they all draw, one after another in turn order, then the others put a card there, by
    the ruling. [CR 701.38]"""
    they = 'Slot("they")'
    card = f"[In(Hand), OwnedBy({they}), Not(OneOf([Type(Instant), Type(Sorcery)]))]"
    does = [
        'Vote(Secret(Each(what: [Player], slot: "votes")))',
        f'ForEach(what: Players, slot: "they", do: [Draw(who: {they}, count: AmountFor("votes", {they}))])',
        'ForEach(what: All([Player, Not(Among(Slot("votes")))]), slot: "they", do: ['
        f'Choose(who: {they}, from: {card}, min: N(0), slot: "card"), '
        f'Move(what: Slot("card"), to: Battlefield, under: Player({they}))])',
    ]
    when = f"AnyOf([{ENTERS}, Attacks(what: [This])])"
    return [f"Triggered(when: {when}, body: (effects: {listing(does)}))"]


@rule(r"each player secretly votes for up to one creature, then those votes are revealed\. If no creature got votes, each player draws a card\. Otherwise, destroy each creature with the most votes or tied for most votes")  # fmt: skip
def dilemma(t: Text, m: re.Match[str]) -> list[str]:
    most = 'Slot("most")'
    return [
        f'Vote(Secret(Objects(what: [{CREATURE}], slot: "most", up_to: true)))',
        f"If(cond: Compare(Count({most}), Eq, N(0)), then: [Draw(who: Players)], or_else: [Destroy({most})])",
    ]


@line_rule(r"When ~ enters, secretly choose an opponent\.")
def a_secret(p: Parser, m: re.Match[str]) -> list[str]:
    """And who has chosen: nobody else can reveal it. [CR 607.2d]"""
    does = 'Choose(from: [Opponent], slot: "foe"), Link("foe"), Note(what: You, slot: "chooser"), Link("chooser")'  # fmt: skip
    return [f"Triggered(when: {ENTERS}, body: (effects: [{does}]))"]


@line_rule(r"Reveal the player you chose: Exile target creature that's attacking you if it's controlled by the chosen player\. Activate only once\.")  # fmt: skip
def the_secret(p: Parser, m: re.Match[str]) -> list[str]:
    """The target is any creature attacking you: whose it is matters as this resolves."""
    target = f"(what: [{CREATURE}, AttackingWhom(You)])"
    does = 'If(cond: Is(Target(0), [ControlledBy(Linked("foe"))]), then: [Move(what: Target(0), to: Exile)])'  # fmt: skip
    can = 'Is(You, [Among(Linked("chooser"))])'
    return [
        f"Activated(cost: [], once: true, only_if: {can}, body: (targets: [{target}], effects: [{does}]))"
    ]


# ---- What exiles ----

EXILED = (
    "AnyOf([Moves(what: [OwnedBy(You)], from: Hand, to: Exile), "
    "Moves(what: [], from: Battlefield, to: Exile, by: You)])"
)


@line_rule(r"Whenever one or more cards are put into exile from your hand or a spell or ability you control exiles one or more permanents from the battlefield, (.+)")  # fmt: skip
def exiles(p: Parser, m: re.Match[str]) -> list[str]:
    """Once for all that go at the same time."""
    t = Text(p)
    does = m[1]
    if does == "put that many +1/+1 counters on ~.":
        body = '(effects: [PutCounters(kind: "+1/+1", count: Count(Triggering), on: This)])'
    elif re.search(r"\b(?:it|them|that|those)\b", does):
        raise Refused(m[0])
    else:
        body = t.body(does)
    return [f"Triggered(when: {EXILED}, together: true, body: {body})"]


@line_rule(r"The first card you foretell each turn costs \{0\} to foretell\.")
def first_foretold(p: Parser, m: re.Match[str]) -> list[str]:
    """Foretelling costs {2}, and nothing makes it cost more. [CR 702.143a]"""
    none = "Compare(HowOften(when: Does(act: Foretell, who: You)), Eq, N(0))"
    return [
        f'CostChange(of: Special(of: Foretell, by: You), by: Less(mana: "{{2}}"), only_if: {none})'
    ]


@rule(r"exile target nonland permanent\. You may cast that card for as long as it remains exiled, and you may spend colorless mana as though it were mana of any color to cast that spell")  # fmt: skip
def appropriated(t: Text, m: re.Match[str]) -> list[str]:
    """If it has become a land card, it can't be cast. [CR 609.4b]"""
    aim(t, "(what: [Not(Type(Land))])")
    card = 'Those(Slot("it"), [Not(Type(Land))])'
    return [
        'Move(what: Target(0), to: Exile, slot: "it")',
        f"Rules(rules: [MayPlay(what: {card}, colorless_as_any: true)], until: Forever)",
    ]


# ---- During the next combat phase ----


@rule(r"target ([^.,]+) attacks during its controller's next combat phase if able")
def next_combat(t: Text, m: re.Match[str]) -> list[str]:
    aim(t, f"(what: {listing(t.filters(m[1]))})")
    return [
        "Rules(rules: [Must(what: Attack(what: [Among(Target(0))]))], "
        "until: DuringNextCombat(Controller(Target(0))))"
    ]


@rule(r"You control target opponent during their next combat phase\. If this spell's additional cost was paid, you control that player during their next turn instead")  # fmt: skip
def bent(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 724.1, 724.2]"""
    aim(t, "(what: [Opponent])")
    paid = t.condition("this spell's additional cost was paid")
    combat = "Rules(rules: [ControlPlayers(who: Target(0))], until: DuringNextCombat(Target(0)))"
    return [f"If(cond: {paid}, then: [ControlNextTurn(who: Target(0))], or_else: [{combat}])"]


# ---- Graveyards and libraries ----


@line_rule(r"You may play lands and cast spells from among cards in your graveyard you've surveilled this turn\. If you cast a spell this way, you pay life equal to its mana value rather than paying its mana cost\.")  # fmt: skip
def surveilled(p: Parser, m: re.Match[str]) -> list[str]:
    """Those that surveilling has put there. [CR 701.25a]"""
    those = "Happened(when: Does(act: Surveil, who: You))"
    return [
        f"MayPlayFrom(from: Graveyard, what: [{those}], paying: [Life(ManaValue(This))])",
    ]


@line_rule(r"When a player doesn't pay ~'s cumulative upkeep, that player exiles all cards from their library\.")  # fmt: skip
def unpaid(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.24a]"""
    cards = "All([In(Library), OwnedBy(TriggeringPlayer)])"
    when = "Does(act: MissUpkeep, what: [This])"
    return [f"Triggered(when: {when}, body: (effects: [Move(what: {cards}, to: Exile)]))"]


@line_rule(r"Whenever ~ or another creature you control dies, if it was enchanted or equipped, return any number of Aura cards that were attached to it from your graveyard to the battlefield attached to target creature, then attach any number of Equipment that were attached to it to that creature\.")  # fmt: skip
def vengeance(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 603.10a, 608.2h, 303.4j]"""
    was = "AttachedTo(Triggering)"
    dies = f"Moves(what: [{CREATURE}, OneOf([This, {MINE}])], from: Battlefield, to: Graveyard)"
    some = f'Compare(Count(Those({was}, [OneOf([Subtype("Aura"), Subtype("Equipment")])])), Ge, N(1))'  # fmt: skip
    auras = f'[{YARD}, Subtype("Aura"), Among(Now({was})), Where(Is(Target(0), [HostFor(Slot("candidate"))]))]'
    gear = f'[Subtype("Equipment"), Among({was})]'
    does = [
        f'Choose(from: {auras}, {ANY}, slot: "auras")',
        'Move(what: Slot("auras"), to: Battlefield, attached: Some(Target(0)))',
        f'Choose(from: {gear}, {ANY}, slot: "gear")',
        'Attach(what: Slot("gear"), to: Target(0))',
    ]
    return [
        f"Triggered(when: {dies}, only_if: {some}, body: (targets: [(what: [{CREATURE}])], effects: {listing(does)}))"
    ]


# ---- Cast or played from elsewhere ----

PERMANENT = "Not(OneOf([Type(Instant), Type(Sorcery)]))"


@line_rule(r"When ~ enters, target opponent mills three cards\. Exile up to one noncreature, nonland card from that player's graveyard\. For as long as you control ~, you may cast the exiled card during your turn by waterbending \{X\} rather than paying its mana cost, where X is its mana value\.")  # fmt: skip
def bloodbender(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.9, 701.67a]"""
    card = f"[In(Graveyard), OwnedBy(Target(0)), Not({CREATURE}), Not(Type(Land))]"
    may = 'MayPlay(what: Those(Slot("it"), [Not(Type(Land))]), only_if: TurnOf(You), paying: [WaterbendX(ManaValue(This))])'
    does = [
        "Mill(who: Target(0), count: N(3))",
        f'Choose(from: {card}, min: N(0), slot: "one")',
        'Move(what: Slot("one"), to: Exile, slot: "it")',
        f"Rules(rules: [{may}], until: While(Exists([This, {MINE}])))",
    ]
    return [
        f"Triggered(when: {ENTERS}, body: (targets: [(what: [Opponent])], effects: {listing(does)}))"
    ]


@line_rule(r"Once during each of your turns, you may play a permanent card you own from outside the game or from your graveyard\.")  # fmt: skip
def holodeck(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 400.11, 601.3]"""
    there = "OneOf([In(Outside), In(Graveyard)])"
    return [
        f"MayPlayFrom(from: Outside, or_from: Graveyard, what: [{there}, {PERMANENT}], once: true)"
    ]


@rule(r"You may play a card you own from outside the game this turn")
def wished(t: Text, m: re.Match[str]) -> list[str]:
    """Which one is chosen as it is played. [CR 400.11]"""
    cards = "All([In(Outside), OwnedBy(You)])"
    return [f"Rules(rules: [MayPlay(what: {cards}, from: Outside, once: true)])"]


@line_rule(r"During your main phase, each card in your graveyard has beam me up\. The beam me up cost is equal to that spell's mana cost\. ~ can't be beamed up to cast a spell this way\.")  # fmt: skip
def miracle_worker(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.196a]"""
    main = "AllOf([TurnOf(You), AnyOf([During(PrecombatMain), During(PostcombatMain)])])"
    word = "Named(word: BeamMeUp, what: [Not(Among(Giver))], cost: [ManaCostOf(of: This)])"
    return [f"Static(what: [{YARD}], only_if: {main}, does: [Gain([{word}])])"]


@line_rule(r"Craft with two that share a card type \{6\}")
def crafted_with_alike(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.167a]"""
    return ['Named(word: Craft, what: [], together: [ShareCardType], n: N(2), cost: [Mana("{6}")])']


@line_rule(r"~ enters tapped\. As it enters, choose a card type shared among two exiled cards used to craft it\.")  # fmt: skip
def shared_type(p: Parser, m: re.Match[str]) -> list[str]:
    choose = 'ChooseWord(from: SharedCardTypes(CraftedWith), slot: "type"), Link("type")'
    return [f"Replace(would: Enter(what: [This]), does: [Tapped, First([{choose}])])"]


@rule(r"The next spell you cast this turn of the chosen type can be cast without paying its mana cost")  # fmt: skip
def next_is_free(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 118.9, 611.2f]"""
    what = '[Chosen("type")]'
    return [f"NextSpell(what: {what}, rules: [MayPayFor(who: You, what: {what}, cost: [])])"]


# ---- Untapping, blocking, and the end of combat ----


@rule(r"During your next untap step, as you untap your permanents, return ~ to its owner's hand")
def back_as_untaps(t: Text, m: re.Match[str]) -> list[str]:
    """Also if something prevents it from untapping, by the ruling. [CR 502.3]"""
    return ["Rules(rules: [ReturnsAsUntaps([This])], until: AfterUntap(You))"]


@rule(r"For each creature attacking you or a planeswalker you control, create a token that's a copy of that creature and that's blocking that creature\. Exile those tokens at end of combat")  # fmt: skip
def mirrored(t: Text, m: re.Match[str]) -> list[str]:
    """All of them at once. [CR 509.4, 707.2]"""
    those = f"All([{CREATURE}, OneOf([AttackingWhom(You), AttackingWhom(All([Type(Planeswalker), {MINE}]))])])"
    gone = 'Move(what: Slot("made"), to: Exile)'
    return [
        f'Create(token: CopyOf(of: {those}), combat: BlockingCopied, slot: "made")',
        f"Delayed(ability: (when: Step(step: EndCombat, whose: Players), body: (effects: [{gone}])))",
    ]


# ---- Costs, Auras, and piles ----


@line_rule(r"Disguise \{(\d+)\}((?:\{[WUBRG]\})+)\. This cost is reduced by \{1\} for each instant and sorcery card in your graveyard\.")  # fmt: skip
def cheaper_disguise(p: Parser, m: re.Match[str]) -> list[str]:
    """Only its generic mana. [CR 118.7c, 702.168d]"""
    cards = f"Count(All([{YARD}, OneOf([Type(Instant), Type(Sorcery)])]))"
    generic = f"Max([N(0), Sum([N({m[1]}), Times(-1, {cards})])])"
    return [f'Morph(cost: [Generic({generic}), Mana("{m[2]}")], disguise: true)']


@rule(r"return any number of Aura cards from your graveyard to the battlefield attached to creatures you control\. Exile those Auras at the beginning of your next end step\. If those Auras would leave the battlefield, exile them instead of putting them anywhere else")  # fmt: skip
def heralded(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 303.4f, 603.7a, 614.1a]"""
    here = '[Among(Slot("auras"))]'
    gone = 'Move(what: Slot("auras"), to: Exile)'
    return [
        f'Choose(from: [{YARD}, Subtype("Aura")], {ANY}, slot: "chosen")',
        f'Move(what: Slot("chosen"), to: Battlefield, onto: Some([{CREATURE}, {MINE}]), slot: "auras")',
        f"Rules(rules: [Replace(would: Move(what: {here}, from: Battlefield), does: [To(zone: Exile)])], until: Forever)",
        f"Delayed(ability: (when: Step(step: End, whose: You), body: (effects: [{gone}])))",
    ]


@rule(r"If your library has ten or more cards in it, target opponent looks at the top ten cards of your library and separates them into two face-down piles\. Exile one of those piles\. Search the other pile for a card, put it into your hand, then shuffle the rest of that pile into your library")  # fmt: skip
def portal(t: Text, m: re.Match[str]) -> list[str]:
    """You choose a pile without having seen either. [CR 700.3]"""
    aim(t, "(what: [Opponent])")
    does = [
        'Note(what: Top(count: N(10)), slot: "ten")',
        'Reveal(what: Slot("ten"), to: Target(0))',
        'Piles(what: Slot("ten"), by: Target(0), slot: "one", other: "other")',
        'Move(what: Slot("one"), to: Exile)',
        'Reveal(what: Slot("other"), to: You)',
        'Choose(from: [In(Library), Among(Slot("other"))], slot: "card")',
        'Move(what: Slot("card"), to: Hand)',
        "Shuffle()",
    ]
    some = "Compare(Count(All([In(Library), OwnedBy(You)])), Ge, N(10))"
    return [f"If(cond: {some}, then: {listing(does)})"]


# ---- For the rest of the turn, or of the game ----


@rule(r"Target creature can't be regenerated this turn\. Damage that would be dealt to that creature this turn can't be prevented or dealt instead to another permanent or player\. When the creature dies this turn, exile the creature")  # fmt: skip
def surely_dead(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 614.9, 615.12, 701.19c]"""
    aim(t, f"(what: [{CREATURE}])")
    it = "[Among(Target(0))]"
    cants = f"BeRegenerated({it})", f"PreventDamage(to: {it})", f"RedirectDamage({it})"
    dies = 'Moves(what: [Among(Slot("it"))], from: Battlefield, to: Graveyard)'
    return [
        'Note(what: Target(0), slot: "it")',
        f"Rules(rules: {listing([f'Cant(what: {c})' for c in cants])})",
        f"Delayed(this_turn: true, next: true, ability: (when: {dies}, body: (effects: [Move(what: Now(Triggering), to: Exile)])))",
    ]


@rule(r"Target attacking creature gets \+2/\+0 until end of turn\. When that creature leaves the battlefield this turn, sacrifice ~\. If the creature deals damage to a creature this turn, the creature dealt damage can't be regenerated this turn\. If a creature dealt damage by the targeted creature would die this turn, exile that creature instead")  # fmt: skip
def runes(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.7, 614.1a, 701.19c]"""
    aim(t, f"(what: [{CREATURE}, Attacking])")
    hurt = f"[{CREATURE}, Happened(when: Damage(source: [Among(Target(0))]), to: Other)]"
    leaves = 'Moves(what: [Among(Slot("it"))], from: Battlefield)'
    return [
        'Note(what: Target(0), slot: "it")',
        "Lasting(what: Target(0), does: [Boost(power: N(2))])",
        f"Delayed(this_turn: true, next: true, ability: (when: {leaves}, body: (effects: [Sacrifice(who: You, what: [This])])))",
        f"Rules(rules: [Cant(what: BeRegenerated({hurt})), "
        f"Replace(would: Move(what: {hurt}, from: Battlefield, to: Graveyard), does: [To(zone: Exile)])])",
    ]


@rule(r"Counter target spell\. That spell's controller reveals their hand, then discards each card with the same name as a card spliced onto that spell")  # fmt: skip
def unspliced(t: Text, m: re.Match[str]) -> list[str]:
    """Whether or not it is countered. [CR 608.2h, 702.47c]"""
    aim(t, "(what: [In(Stack), Spell])")
    hand = 'In(Hand), OwnedBy(Slot("whose"))'
    return [
        'Note(what: Controller(Target(0)), slot: "whose")',
        # As it is known now: once it is countered, it isn't a target any more.
        f'Note(what: All([{hand}, NamedAsSplicedOnto(Target(0))]), slot: "same")',
        "Counter(Target(0))",
        f"Reveal(what: All([{hand}]))",
        'Discard(who: Slot("whose"), these: Slot("same"))',
    ]


@rule(r"Exile target creature and all Auras attached to it\. Note the number and kind of counters that were on that creature\. When ~ leaves the battlefield or becomes untapped, return that exiled card to the battlefield under its owner's control tapped with the noted number and kind of counters on it\. If you do, return the other exiled cards to the battlefield under their owner's control attached to that permanent")  # fmt: skip
def coffin(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 122.6, 303.4i, 603.7]"""
    aim(t, f"(what: [{CREATURE}])")
    back = [
        'Move(what: Slot("card"), to: Battlefield, under: Owner, tapped: true, counters_of: Slot("was"), slot: "back")',
        'If(cond: Compare(Count(Slot("back")), Ge, N(1)), then: [Move(what: Slot("others"), to: Battlefield, '
        'under: Owner, attached: Some(Slot("back")))])',
    ]
    when = "AnyOf([Moves(what: [This], from: Battlefield), Untapped(what: [This])])"
    return [
        'Note(what: Target(0), slot: "was")',
        'Note(what: All([Subtype("Aura"), AttachedTo([Among(Target(0))])]), slot: "auras")',
        'Move(what: Each([Slot("was"), Slot("auras")]), to: Exile)',
        'Note(what: All([In(Exile), Among(Now(Slot("was")))]), slot: "card")',
        'Note(what: All([In(Exile), Among(Now(Slot("auras")))]), slot: "others")',
        f"Delayed(ability: (when: {when}, body: (effects: {listing(back)})))",
    ]


@line_rule(r"\{2\}, \{T\}: Put a mire counter on target non-Swamp land\. That land is a Swamp for as long as it has a mire counter on it\. Activate only during your upkeep\.")  # fmt: skip
def mired(p: Parser, m: re.Match[str]) -> list[str]:
    """Which lands is known to what it does later. [CR 305.7, 607.2]"""
    does = [
        'PutCounters(kind: "mire", on: Target(0), slot: "n")',
        'Lasting(what: Target(0), does: [Subtypes(types: ["Swamp"])], until: While(Is(Slot("#those"), [HasCounter("mire")])))',
        'If(cond: Compare(Stored("n"), Ge, N(1)), then: [Note(what: Target(0), slot: "mired"), Link("mired")])',
    ]
    return [
        'Activated(cost: [Mana("{2}"), Tap], only_if: AllOf([TurnOf(You), During(Upkeep)]), body: '
        f'(targets: [(what: [Type(Land), Not(Subtype("Swamp"))])], effects: {listing(does)}))'
    ]


@line_rule(r"When ~ is put into a graveyard from the battlefield, at the beginning of each of your upkeeps for the rest of the game, remove all mire counters from a land that a mire counter was put onto with ~ but that a mire counter has not been removed from with ~\.")  # fmt: skip
def drained(p: Parser, m: re.Match[str]) -> list[str]:
    """Wherever the counters are from, by the ruling. [CR 603.7a, 607.2]"""
    those = '[In(Battlefield), Type(Land), Among(Linked("mired")), Not(Among(Linked("drained")))]'
    does = [
        f'Choose(from: {those}, slot: "land")',
        'If(cond: Is(Slot("land"), [HasCounter("mire")]), then: ['
        'RemoveCounters(kind: "mire", from: Slot("land")), '
        'Note(what: Slot("land"), slot: "drained"), Link("drained")])',
    ]
    upkeep = "Step(step: Upkeep, whose: You)"
    later = f"Delayed(always: true, ability: (when: {upkeep}, body: (effects: {listing(does)})))"
    dies = "Moves(what: [This], from: Battlefield, to: Graveyard)"
    return [f"Triggered(when: {dies}, body: (effects: [{later}]))"]
