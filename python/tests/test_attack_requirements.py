"""What a caller is told about requirements that there are only if something else attacks."""

from test_audit_settle import Round

import mtg_sim.types as T


def test_one_creature_brings_the_others_along() -> None:
    """War's Toll: "If a creature an opponent controls attacks, all creatures that opponent
    controls attack if able." [CR 508.1d]"""
    t = Round(["Hill Giant", "Runeclaw Bear"], ["War's Toll"], [])
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(0))
    assert d and isinstance(d.kind, T.DeclareAttackers)
    k = d.kind
    assert k.needed == 0 and k.wants == ()
    assert k.ifs and k.needed_if[0] == 0 and k.needed_if[-1] == 2
    assert all(least == 1 and most is None for _, wants in k.ifs for _, least, most in wants)
    giant, bear = sorted({creature for creature, _ in k.pairs})
    at = T.Player(1)
    assert d.allows(T.Attack({})) and d.allows(T.Attack({giant: at, bear: at}))
    assert not d.allows(T.Attack({giant: at})) and not d.allows(T.Attack({bear: at}))
