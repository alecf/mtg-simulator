"""What a look at all rules together brought up: general rules that dropped a part of a sentence, or
took it for something else, while a rule for one card hid that."""

import pytest
from test_audit_read11 import game
from test_rules_choices import meaning, refused

SORIN = "Sorin the Mirthless"


@pytest.mark.parametrize(("answer", "life", "hand"), [("yes", 14, ["Craw Wurm"]), ("no", 20, [])])
def test_life_only_for_a_card_that_was_taken(answer: str, life: int, hand: list[str]) -> None:
    """ "You may reveal that card and put it into your hand. If you do, ...": it was looked at in either
    case. Craw Wurm's mana value is 6. [CR 608.2c]"""
    t = game(SORIN, l0="Craw Wurm")
    t.activate(SORIN, f"0:{answer}")
    assert (t.life()[0], t.names("hand")) == (life, hand)


def test_asked_when_it_is_done() -> None:
    """Whether it attacked is known only as the turn ends, whichever comes first in the sentence."""
    first = "At the beginning of the next end step, destroy it if it didn't attack this turn."
    last = "Destroy it at the beginning of the next end step if it didn't attack this turn."
    for text in (first, last):
        ron = meaning(f"Untap target creature. {text}", "Sorcery")
        assert ron.index("Delayed(") < ron.index("Attacked")
    refused(
        "Untap target creature. Sacrifice it at the beginning of the next end step if it's red."
    )


def test_them_are_both() -> None:
    ron = meaning(
        "{T}: Tap ~ and all Goblins you control. An opponent gains control of them.",
        "Creature — Goblin",
    )
    assert 'Lasting(what: Each([This, All([Subtype("Goblin")' in ron


# ---- What general rules say better than the rule of one card did ----


def test_nothing_to_exile_is_nothing_that_was_cast() -> None:
    """Chandra, Torch of Defiance: "If you don't" holds as well if the library is empty. [CR 608.2c]"""
    exiles = "Exile the top card of your library. You may cast that card."
    ron = meaning(f"{exiles} If you don't, ~ deals 2 damage to each opponent.", "Sorcery")
    assert "Not(Is(" in ron and "Exists(" in ron


def test_a_face_down_card_has_no_warp() -> None:
    ron = meaning(
        "Put target exiled card with warp on the bottom of its owner's library.", "Sorcery"
    )
    assert "Not(FaceDown)" in ron


def test_only_a_card_that_is_still_there_comes_back() -> None:
    """Watcher for Tomorrow, Exclusion Ritual: a card that has left exile is another object. [CR 400.7]"""
    for text in (
        "When ~ enters, exile target creature.\nWhen ~ leaves the battlefield, put the exiled card into its "
        "owner's hand.",
        "When ~ enters, exile target nonland permanent.\nPlayers can't cast spells with the same name as the "
        "exiled card.",
    ):
        assert 'All([In(Exile), Among(Linked("exiled"))])' in meaning(text, "Enchantment")


def test_every_word_about_when_it_can_be_activated() -> None:
    """Moxite Refinery: what isn't understood there was left out without a word."""
    modes = "\n• Draw a card.\n• You gain 2 life."
    ron = meaning(f"{{T}}: Choose one. Activate only as a sorcery.{modes}", "Artifact")
    assert "sorcery_speed: true" in ron
    refused(f"{{T}}: Choose one. Activate only as a wizard.{modes}", "Artifact")
