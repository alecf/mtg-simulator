use Step::*;
use mtg_cards::scenario::*;

// [CR 104.1, 104.2a, 104.3b, 119.6, 704.5a, 704.3]
#[test]
fn zero_life_loses() {
    let mut s = Scenario::new().battlefield(A, "Hill Giant").life(B, 3).start(A, BeginCombat);
    s.attack(&["Hill Giant"]).block(&[]).pass().pass();
    assert_eq!(s.life(B), 0);
    assert_eq!(s.result(), Some(&GameResult::Win(A)));
    assert_eq!(s.game.player(B).lost, Some(LossReason::Life));
    assert_eq!(s.game.turn().step, CombatDamage, "at once, not at the end of the step");
    assert!(s.game.submit(Answer::Choose(0)).is_err(), "nothing happens after the end");
}

// [CR 104.3b, 704.5a]
#[test]
fn negative_life_loses() {
    let mut s = Scenario::new().battlefield(A, "Hill Giant").life(B, 2).start(A, BeginCombat);
    s.attack(&["Hill Giant"]).block(&[]).pass().pass();
    assert_eq!((s.life(B), s.result()), (-1, Some(&GameResult::Win(A))));
}

// One life left is enough.
// [CR 104.3b, 704.5a]
#[test]
fn one_life_does_not_lose() {
    let mut s = Scenario::new().battlefield(A, "Hill Giant").life(B, 4).start(A, BeginCombat);
    s.attack(&["Hill Giant"]).to(EndCombat);
    assert_eq!((s.life(B), s.result()), (1, None));
}

// Drawing the last card is fine; the next draw is not.
// [CR 104.3c, 121.4, 704.5b]
#[test]
fn drawing_from_an_empty_library_loses() {
    let mut s = Scenario::new().library(A, "Forest").library(B, "9 Forest").start(A, Upkeep);
    s.to(Draw);
    assert!(s.names(A, Zone::Library).is_empty());
    s.to_turn(B, Upkeep);
    s.to_turn(A, Upkeep);
    s.pass().pass();
    assert_eq!(s.result(), Some(&GameResult::Win(B)));
    assert_eq!(s.game.player(A).lost, Some(LossReason::EmptyLibrary));
    assert_eq!(s.game.turn().step, Draw);
}

// Decks smaller than the opening hand: both players try to draw too many, and
// lose together the first time anyone would get priority.
// [CR 104.3c, 104.4a, 704.3, 104.1]
#[test]
fn losing_together_is_a_draw() {
    let mut s = Scenario::new().library(A, "6 Forest").library(B, "6 Forest").new_game();
    assert_eq!((s.names(A, Zone::Hand).len(), s.names(B, Zone::Hand).len()), (6, 6));
    s.yes_no(A, Reason::Mulligan, false);
    assert_eq!(s.result(), None);
    s.yes_no(B, Reason::Mulligan, false);
    assert_eq!(s.result(), Some(&GameResult::Draw));
}

// Conceding works at any time, also on the opponent's decision and in the middle
// of casting a spell.
// [CR 104.3a, 405.6g, 101.1, 104.2a]
#[test]
fn conceding() {
    let mut s = Scenario::new().hand(A, "Memnite").start(A, PrecombatMain);
    let mut other = s.clone();
    s.game.concede(B);
    assert_eq!(s.result(), Some(&GameResult::Win(A)));
    assert_eq!(s.game.player(B).lost, Some(LossReason::Conceded));
    s.game.concede(A);
    assert_eq!(s.result(), Some(&GameResult::Win(A)), "it is already over");

    other.begin_cast(A, "Memnite");
    other.game.concede(A);
    assert_eq!(other.result(), Some(&GameResult::Win(B)));
}

/// Not a rule: the simulation's own limit must not look like a draw.
#[test]
fn decision_limit_aborts() {
    let mut s = Scenario::with(|c| c.decision_limit = 10)
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .start(A, Upkeep);
    let mut answered = 0;
    while s.result().is_none() {
        s.pass_or_decline();
        answered += 1;
    }
    assert_eq!(answered, 10);
    assert!(matches!(s.result(), Some(GameResult::Aborted(_))));
}

/// Choices with a single legal answer can be made automatically, and are logged.
#[test]
fn forced_choices_can_be_automatic() {
    let decisions = |auto| {
        let mut s = Scenario::with(|c| c.auto_forced = auto)
            .battlefield(A, "Forest")
            .library(A, "9 Forest")
            .start(A, Upkeep);
        // Only A, who has an untapped land, ever has a real choice.
        let mut asked = 0;
        while s.game.turn().number == 5 {
            asked += 1;
            s.pass_or_decline();
        }
        let auto = |e: &&LogEntry| matches!(e, LogEntry::Decision { auto: true, .. });
        let all = |e: &&LogEntry| matches!(e, LogEntry::Decision { .. });
        let log = s.game.log();
        (asked, log.iter().filter(auto).count(), log.iter().filter(all).count())
    };
    let (asked, auto, all) = decisions(false);
    assert_eq!((auto, asked), (0, all));
    let (asked_less, auto, all_again) = decisions(true);
    assert!(asked_less < asked && auto > 0);
    // Exactly the same choices are made either way, up to B's first real one.
    assert!(all_again >= all);
}

/// Two Oblivion Rings, the second of which has exiled the first, and a third in
/// hand. `more` is on Bob's side.
fn rings(more: &str) -> Play {
    let mut s = Scenario::with(|c| c.auto_forced = true)
        .hand(A, "3 Oblivion Ring")
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .battlefield(A, "9 Plains")
        .battlefield(B, more)
        .start(A, PrecombatMain);
    for _ in 0..2 {
        s.cast(A, "Oblivion Ring");
        while !s.game.stack().is_empty() {
            s.resolve();
            if s.decision().reason == Reason::Targets {
                let last = s.candidates().pop().unwrap();
                s.target(&[&last]);
            }
        }
    }
    s
}

// Each ring exiles another, which brings back the one that will exile it. Nobody
// has any other choice, so the game is a draw. [CR 104.4b, 733.4, 733.5]
#[test]
fn a_loop_of_mandatory_actions_is_a_draw() {
    let mut s = rings("");
    assert_eq!(s.names(A, Zone::Exile), ["Oblivion Ring"]);
    s.cast(A, "Oblivion Ring");
    assert_eq!(s.result(), Some(&GameResult::Draw));
    assert!(s.game.players().iter().all(|p| p.lost.is_none()));
}

// With something else to exile, Alice has a choice each time, so it isn't a draw
// even if she always goes on. [CR 104.4b, 733.4]
#[test]
fn a_loop_with_a_choice_goes_on() {
    let mut s = rings("Hill Giant");
    s.cast(A, "Oblivion Ring");
    for _ in 0..500 {
        while s.decision().reason != Reason::Targets {
            s.pass();
        }
        s.target(&["Oblivion Ring"]);
    }
    assert_eq!(s.result(), None);
}

// Being able to do something doesn't end the loop, only doing it. [CR 104.4b]
#[test]
fn a_loop_goes_on_if_everyone_passes() {
    let mut s = rings("Forest; Forest");
    s.cast(A, "Oblivion Ring");
    let mut passes = 0;
    while s.result().is_none() {
        s.pass();
        passes += 1;
    }
    assert_eq!(s.result(), Some(&GameResult::Draw));
    assert!(passes < 200, "{passes}");
}
