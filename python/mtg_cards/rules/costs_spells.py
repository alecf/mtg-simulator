"""What becomes of a spell that is being cast: "that creature enters with an additional +1/+1
counter on it"."""

import re

from ..parse import Refused, Text, rule


@rule(r"(it|that (?:creature|artifact|permanent|enchantment|planeswalker)) enters with (.+)")
def spell_enters_with(t: Text, m: re.Match[str]) -> list[str]:
    """The permanent that the spell becomes has them as it enters. [CR 400.7a, 614.12]"""
    from .statics_entering import with_counters  # Later, so that its rules keep their place.

    if (
        not t.when.startswith("Casts(")
        or t.targets
        or t.unclear
        or t.it not in (None, "Triggering")
    ):
        raise Refused(m[0])
    does = ", ".join(with_counters(t, m[2]))
    if re.search(r"\bThis\b|\bX\b|\b(?:Slot|Stored|Target)\(", does):
        raise Refused(f"whose: {m[2]!r}")
    if "You" in does and "who: You," not in t.when:
        raise Refused(f"who: {m[2]!r}")
    # The spell has it, and so the permanent does as it enters: "this" is that, then.
    does = does.replace("Triggering", "This")
    return [
        f"Lasting(what: Triggering, does: [Gain([Replace(would: Enter(), does: [{does}])])], "
        "until: Forever)"
    ]
