#!/usr/bin/env python3
"""Compare the card files with current Oracle data from Scryfall.

    cargo run -q -p mtg-cards --example dump | python3 crates/cards/check_oracle.py

Mana cost, colors, types, and power/toughness are compared automatically. Oracle
text is printed for cards that have any, to be compared by eye.
"""

import json
import sys
import time
import urllib.request

ours = json.load(sys.stdin)
theirs = {}
# The combined face of a meld pair is an entry of its own.
melded = [c.get("other", {}).get("Meld", {}).get("into") for c in ours]
wanted = [c["name"] for c in ours + [m for m in melded if m]]
for i in range(0, len(wanted), 75):
    body = {"identifiers": [{"name": n} for n in wanted[i : i + 75]]}
    req = urllib.request.Request(
        "https://api.scryfall.com/cards/collection",
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "Accept": "application/json",
         "User-Agent": "card-fixture-check/1.0"},
    )
    with urllib.request.urlopen(req) as r:
        got = json.load(r)
    for c in got["data"]:
        theirs[c["name"].split(" // ")[0]] = c
    time.sleep(0.2)

# Each face of a card is compared by itself.
faces = []
for c in ours:
    t = theirs.get(c["name"])
    faces.append((c, t["card_faces"][0] if t and "card_faces" in t else t))
    for layout, other in c.get("other", {}).items():
        if layout == "Prototype":
            continue  # Oracle data has it only as text.
        if layout == "Meld":
            if other.get("into"):
                faces.append((other["into"], theirs.get(other["into"]["name"])))
            continue
        faces.append((other, t and t["card_faces"][1]))

bad = 0
for c, t in faces:
    if t is None:
        print(f"NOT FOUND {c['name']}")
        bad += 1
        continue
    words = c.get("supertypes", []) + c["types"]
    line = " ".join(words) + (" — " + " ".join(c["subtypes"]) if c.get("subtypes") else "")
    # Our type order is canonical, not the printed one, so compare as sets.
    same = lambda a, b: set(a.split()) == set(b.split())  # noqa: E731
    pt = lambda v: None if v is None else str(v)  # noqa: E731
    star = lambda v: v and {"*": "0", "1+*": "1", "*+1": "1"}.get(v, v)  # noqa: E731
    if "Spacecraft" in c.get("subtypes", []) and "Creature" not in c["types"]:
        # Only what a static ability gives it on the battlefield (CR 722.2c).
        t = {k: v for k, v in t.items() if k not in ("power", "toughness")}
    checks = {
        "mana cost": (c.get("mana_cost", ""), t.get("mana_cost", "")),
        "types": (line, t["type_line"]) if not same(line, t["type_line"]) else (0, 0),
        # A star counts as 0 where the ability that defines it doesn't apply.
        "power": (pt(c.get("power")), star(t.get("power"))),
        "toughness": (pt(c.get("toughness")), star(t.get("toughness"))),
        "loyalty": (pt(c.get("loyalty")), t.get("loyalty")),
        "defense": (pt(c.get("defense")), t.get("defense")),
        "color indicator": ("".join(sorted(x[0] if x != "Blue" else "U"
                                           for x in c.get("color_indicator", []))),
                            "".join(sorted(t.get("color_indicator", [])))),
    }
    for what, (a, b) in checks.items():
        if a != b:
            print(f"MISMATCH {c['name']}: {what}: ours {a!r}, Oracle {b!r}")
            bad += 1
    lights = t.get("attraction_lights")
    if lights is not None and lights not in c.get("lights", []):
        print(f"MISMATCH {c['name']}: no lights {lights}")
        bad += 1
    if t.get("oracle_text"):
        print(f"{c['name']}: {t['oracle_text']!r}")
print(f"{len(ours)} cards checked, {bad} problems")
sys.exit(bool(bad))
