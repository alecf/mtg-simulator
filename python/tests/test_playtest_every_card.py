"""Every card there is, as the playtester shows it in a hand, with the words for what it does."""

import json

from every_card import TEXTS, parts, playable, session

from mtg_playtest.session import told_of


def test_every_card_can_be_seen_and_says_what_it_does() -> None:
    # Without the texts there would be nothing to compare with. They are fetched if need be.
    TEXTS.update()
    assert TEXTS.state == "ready", "what the cards say isn't known, and could not be fetched"
    names, untold = playable(), []
    assert len(names) > 20000
    for some in parts(names, 40):
        s = session(hand=some)
        shown = s.view(0)["players"][0]["hand"]
        seen = json.loads(s._game.observe(0))["players"][0]["hand"]
        assert len(shown) == len(some)
        for c, o in zip(shown, seen, strict=True):
            assert c["name"] not in ("", "Ability") and c["type"], c
            # The halves of a split card are cast, and have words, one by one.
            if " // " in c["name"]:
                continue
            assert not c["given"], c
            told = told_of(o, TEXTS)
            untold += [
                f"{c['name']}: {told.say(i)}"
                for i in told.own()
                if told.lines[i] is None and "}: Add {" not in told.say(i)
            ]
    # Only a few with unusual words, or with several sentences in one, don't.
    assert len(untold) < 60, untold
