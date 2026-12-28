"""How the playtester words abilities and options: as cards say it, never in the engine's terms."""

import json
import random
import re
from collections import Counter

import pytest

from mtg_playtest.decks import Imported, read
from mtg_playtest.oracle import Texts
from mtg_playtest.session import Asked, Session, label
from mtg_playtest.wording import Told, modes
from mtg_sim import _native

CARDS = {c["name"]: c for c in json.loads(_native.definitions())}
BOLT = "Rift Bolt deals 3 damage to any target.\nSuspend 1—{R} (Rather than cast this card…)"


def told(name: str, text: str) -> list[str]:
    t = Told(CARDS[name]["abilities"], text)
    return [t.say(i) for i in range(len(t.abilities))]


def playing(deck: str, texts: dict[str, str], seed: int = 1) -> Session:
    known = Texts.__new__(Texts)
    known._texts, known.cards, known.state = texts, {}, "ready"
    s = Session(read(deck), seed=seed, texts=known)
    s.pick(0, [o["text"] for o in s.view(0)["question"]["options"]].index("No"))
    return s


def options(s: Session) -> list[str]:
    return [o["text"] for o in s.view(0)["question"]["options"]]


@pytest.mark.parametrize("texts", [{"Rift Bolt": BOLT}, {}])
def test_suspend_is_called_that_with_and_without_the_text(texts: dict[str, str]) -> None:
    s = playing("30 Mountain\n30 Rift Bolt", texts)
    s.pick(0, options(s).index("Play Mountain"))
    assert "Rift Bolt — Suspend 1—{R}" in options(s)


def test_what_a_keyword_means_is_called_by_the_keyword() -> None:
    s = playing("60 Rift Bolt", {})
    bolt = json.loads(s._game.observe(0))["players"][0]["hand"][0]
    abilities = bolt["chars"]["abilities"]
    t = Told(abilities)
    assert len(t.own()) == 2 and len(abilities) > 2
    assert {t.say(i) for i in range(1, len(abilities))} == {"Suspend 1—{R}"}


def test_lines_are_those_of_the_ability() -> None:
    assert told("Basking Rootwalla", "{1}{G}: It gets +2/+2.\nMadness {0} (If you…)") == [
        "{1}{G}: It gets +2/+2.",
        "Madness {0}",
    ]
    # "Equipped creature" doesn't begin with "equip".
    mace = "Equipped creature gets +2/+2.\nEquip {3} ({3}: Attach…)"
    assert told("+2 Mace", mace) == ["Equipped creature gets +2/+2.", "Equip {3}"]


def test_abilities_that_share_a_sentence() -> None:
    shard = "{3}, {T} or {R}, {T}: This artifact deals 1 damage to any target."
    assert told("Granite Shard", shard) == [shard]
    ranger = (
        "(Gain the next level as a sorcery to add its ability.)\nWhen this Class enters, create a 2/2 "
        "green Wolf creature token.\n{1}{G}: Level 2\nWhenever you attack, put a +1/+1 counter on "
        "target attacking creature.\n{3}{G}: Level 3\nYou may look at the top card of your library "
        "any time.\nYou may cast creature spells from the top of your library."
    )
    assert told("Ranger Class", ranger) == ranger.split("\n")[1:6]
    solved = (
        "Solved — You may look at the top card of your library any time, and you may play lands."
    )
    hothouse = (
        "You may play an additional land on each of your turns.\nTo solve — You control seven or "
        f"more lands. (If unsolved, solve at the beginning of your end step.)\n{solved}"
    )
    assert told("Case of the Locked Hothouse", hothouse)[-2:] == [solved, solved]


def test_a_gained_ability_never_gets_a_printed_line() -> None:
    printed = CARDS["Basking Rootwalla"]["abilities"]
    text = "{1}{G}: It gets +2/+2.\nMadness {0}"
    gained = CARDS["Prodigal Sorcerer"]["abilities"][0]
    assert Told([gained], text, printed).say(0) == "{T}: Damage"
    both = Told([*printed, gained], text, printed)
    assert [both.say(i) for i in range(3)] == [
        "{1}{G}: It gets +2/+2.",
        "Madness {0}",
        "{T}: Damage",
    ]


def test_modes() -> None:
    text = "Choose one —\n• Give it first strike.\n• Gain 2 life.\n• Destroy target Aura."
    found = modes(CARDS["Hope Charm"]["abilities"], text)
    assert found == ["Give it first strike.", "Gain 2 life.", "Destroy target Aura."]


#: Data of the engine, or its names for things, in what a player reads.
JARGON = re.compile(r'[{,] ?"|\bnull\b|[a-z][A-Z][a-z]+\b|^(?:Special|Trigger|Because|Activate): ')


def test_no_option_shows_data_of_the_engine() -> None:
    """Random games with cards of all kinds, without texts, where everything is from data."""
    rng = random.Random(7)
    names = [n for n in _native.card_names() if n in CARDS and "Named" in json.dumps(CARDS[n])]
    every = set(_native.card_names())
    checked = 0
    for seed in range(25):
        deck = Counter(dict.fromkeys(rng.sample(names, 36), 1))
        deck.update(dict.fromkeys(("Plains", "Island", "Swamp", "Mountain", "Forest"), 5))
        s = Session(Imported(main=deck), seed=seed)
        s.configure(random_triggers=False)
        for _ in range(150):
            q = s.view(0)["question"]
            if q is None:
                break
            for o in q["options"]:
                # Names of cards can have capitals within a word, or quotes. Any card can be named.
                text = "" if o["text"] in every else o["text"]
                for n in deck:
                    text = text.replace(n, "")
                assert not JARGON.search(text), (o["text"], q["text"])
                checked += 1
            s.pick(0, rng.randrange(len(q["options"])))
    assert checked > 5000


def test_options_can_be_worded_without_a_question() -> None:
    assert label({"Choose": {"Mode": 1}}, {}, 0)["text"] == "Mode 2"
    assert label({"Choose": {"PayWith": 0}}, {}, 0)["text"] == "Pay with 1"


def test_triggers_waiting_for_the_stack_are_told_apart() -> None:
    """Evoked, Shriekmaw has two at once, and their order matters."""
    s = playing("40 Swamp\n20 Shriekmaw", {}, seed=3)
    s.configure(random_triggers=False)
    rng = random.Random(1)
    for _ in range(600):
        q = s.view(0)["question"]
        assert q is not None
        if q["text"].startswith("Which ability"):
            break
        texts = options(s)
        wish = next(
            (i for i, t in enumerate(texts) if t.startswith(("Play", "Cast", "Evoke"))), None
        )
        s.pick(0, rng.randrange(len(texts)) if wish is None else wish)
    assert sorted(options(s)) == [
        "Shriekmaw — Evoke {1}{B}",
        "Shriekmaw — Triggered ability: destroy",
    ]


def test_sentences_that_no_ability_fits_exactly_are_found_by_their_words() -> None:
    texts = {
        "Steel of the Godhead": "Enchant creature\n"
        "As long as enchanted creature is white, it gets +1/+1 and has lifelink.\n"
        "As long as enchanted creature is blue, it gets +1/+1 and can't be blocked.",
        "Arcane Adaptation": "As this enchantment enters, choose a creature type.\n"
        "Creatures you control are the chosen type in addition to their other types. The same is "
        "true for creature spells you control and creature cards you own that aren't on the "
        "battlefield.",
        "Aeon Chronicler": "Aeon Chronicler's power and toughness are each equal to the number of "
        "cards in your hand.\nSuspend X—{X}{3}{U}. X can't be 0.\n"
        "Whenever a time counter is removed from this card while it's exiled, draw a card.",
        "Iridescent Angel": "Flying\nProtection from each color",
    }
    told = {}
    for n, text in texts.items():
        t = Told(CARDS[n]["abilities"], text)
        told[n] = [t.lines[i] for i in t.own()]
    _, white, blue = texts["Steel of the Godhead"].split("\n")
    steel = told["Steel of the Godhead"]
    assert white in steel and steel[-1] == blue and None not in steel
    chosen = texts["Arcane Adaptation"].split("\n")
    assert set(told["Arcane Adaptation"][1:]) == {chosen[1]}
    assert texts["Aeon Chronicler"].split("\n")[0] in told["Aeon Chronicler"]
    assert told["Iridescent Angel"] == ["Flying", *["Protection from each color"] * 5]


def test_one_of_several_opening_hands() -> None:
    cards = {i: {"face": None, "chars": {"name": n}} for i, n in enumerate(("Shock", "Opt", "Island"))}
    ask = Asked({}, hand=[0, 1, 2])
    pick = {"Choose": {"Hand": {"from": 1, "to": 3}}}
    assert label(pick, cards, 0, ask)["text"] == "Keep Opt, Island"
