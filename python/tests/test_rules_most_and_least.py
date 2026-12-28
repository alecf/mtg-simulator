"""What has the greatest or the least of something, from the texts.

What is expected here was written from the text and the rules, not from the definitions.
"""

from test_library import Table
from test_rules_faces_and_melding import add, card, refused


def add_sizes() -> None:
    add(card("Small Bear", "", power="1", toughness="1"))
    add(card("Great Bear", "", power="5", toughness="5"))


def test_only_the_least_is_destroyed() -> None:
    add_sizes()
    add(
        card(
            "Weak Doom",
            "Destroy the creature with the least power. It can't be regenerated. If two or more "
            "creatures are tied for least power, you choose one of them.",
            "Sorcery",
        )
    )
    t = Table(["Great Bear", "Runeclaw Bear"], hand=["Weak Doom"], theirs=["Small Bear"])
    t.cast("Weak Doom")
    assert t.names("battlefield", 1) == []
    assert sorted(t.names()) == ["Great Bear", "Runeclaw Bear"]


def test_what_is_a_target_has_to_be_the_greatest() -> None:
    add_sizes()
    add(
        card(
            "Topple Bear",
            "Exile target creature with the greatest power among creatures on the battlefield.",
            "Sorcery",
        )
    )
    t = Table(["Small Bear"], hand=["Topple Bear"], theirs=["Great Bear", "Runeclaw Bear"])
    t.cast("Topple Bear")
    assert t.names("exile", 1) == ["Great Bear"]
    assert t.names() == ["Small Bear"]


def test_nothing_happens_if_something_is_less() -> None:
    add_sizes()
    add(
        card(
            "Banquet",
            "Destroy target creature if it has the least power or is tied for least power among "
            "creatures on the battlefield.",
            "Sorcery",
        )
    )
    for target, there in (
        ("Small Bear", ["Great Bear"]),
        ("Great Bear", ["Great Bear", "Small Bear"]),
    ):
        t = Table([], hand=["Banquet"], theirs=["Small Bear", "Great Bear"])
        t.cast("Banquet", target)
        assert sorted(t.names("battlefield", 1)) == there


def test_whose_is_compared_has_to_be_clear() -> None:
    for text in (
        "Destroy target creature an opponent controls with the greatest power.",
        "Destroy the creature with the least power. If two or more creatures are tied for greatest "
        "power, you choose one of them.",
    ):
        assert refused(card("Unclear Doom", text, "Sorcery"))
