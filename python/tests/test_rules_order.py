"""The order in which the parser's rules are loaded is the one that is written down."""

import ast
from pathlib import Path

from mtg_cards import rules

HERE = Path(rules.__file__).parent


def test_every_file_is_in_the_list_once() -> None:
    assert sorted(rules.ORDER) == sorted(f.stem for f in HERE.glob("*.py") if f.stem != "__init__")


def imported(name: str) -> set[str]:
    """The files of rules that this one needs as it is loaded, and not only within a function."""
    found: set[str] = set()
    for n in ast.parse((HERE / f"{name}.py").read_text()).body:
        if isinstance(n, ast.Import):
            found |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            base = {0: n.module or "", 1: f"mtg_cards.rules.{n.module or ''}"}.get(n.level, "")
            found |= {base, *(f"{base.rstrip('.')}.{a.name}" for a in n.names)}
    return {f.split(".")[2] for f in found if f.startswith("mtg_cards.rules.")} & set(rules.ORDER)


def test_no_import_loads_a_file_earlier() -> None:
    at = {name: i for i, name in enumerate(rules.ORDER)}
    early = {(name, x) for name in rules.ORDER for x in imported(name) if at[x] > at[name]}
    assert early == set(), "a file has to come after those that it imports"
