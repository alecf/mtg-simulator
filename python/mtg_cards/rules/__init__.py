"""More rules for the parser, a file for each family of wordings, all of them loaded.

A file adds to what `parse.py` knows, and is tried after it, in the order of the names:

    @rule(PATTERN)              a clause: what a spell or ability does
    @line_rule(PATTERN)         a whole line of a card, with its full stop
    @keyword_rule(PATTERN)      a keyword with what follows it
    @more(METHOD, PATTERN)      something that a method of `Text` refuses: "event", "condition", "filters",
                                "target", "thing", "player", "value", "each", "cost"; or `Parser.static`

A pattern has to fit the whole of what it is given. A rule that can't be sure raises `Refused`.
"""

from importlib import import_module
from pkgutil import iter_modules

for _found in sorted(m.name for m in iter_modules(__path__)):
    import_module(f"{__name__}.{_found}")
