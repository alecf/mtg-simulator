"""Every permanent there is, as the playtester shows it on the battlefield."""

from typing import Any

from every_card import CARDS, parts, playable, session

from mtg_sim import Permanent


def test_every_permanent_can_be_seen_on_the_battlefield() -> None:
    def there(d: Any) -> bool:
        return not {"Instant", "Sorcery"} & set(d["types"]) and "Aura" not in d.get("subtypes", [])

    front = [n for n in playable() if there(CARDS[n])]
    sides = [(n, CARDS[n].get("other") or {}) for n in front]
    backs = [
        n for n, o in sides if there(o.get("Back") or o.get("Modal") or {"types": ["Instant"]})
    ]
    for turned, names in ((False, front), (True, backs)):
        for some in parts(names, 25):
            s = session([Permanent(n, transformed=turned) for n in some])
            for viewer in (0, 1):
                for c in s.view(viewer)["battlefield"]:
                    assert c["name"] not in ("", "Ability") and c["type"], some
