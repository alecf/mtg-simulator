//! Bot 1 and the player inside it.

use mtg_bot::{
    decks::{self, Named},
    play::{Pilot, Terms, play_many},
    scene::{Half, Scene, answers, say},
    search::{Doubles, Knows, Search, Setup},
};
use mtg_cards::CardDb;
use mtg_engine::{
    Game,
    decision::{Answer, Kind},
    names::Reference,
    state::{Config, Step},
    types::PlayerId,
};
use mtg_sim::{AgentKind, Matchup, Seat, agent::Agent, heuristic::Heuristic};

const GREEN: &str =
    "17 Forest\n6 Giant Growth\n6 Runeclaw Bear\n6 Centaur Courser\n5 Rumbling Baloth";
const WHITE: &str = "17 Plains\n9 Savannah Lions\n9 Glory Seeker\n5 Assault Griffin";

fn trick_decks() -> Vec<Named> {
    [GREEN, WHITE].map(|x| decks::read(CardDb::fixtures(), "a test", x).unwrap()).into()
}

fn setup(text: &str) -> Setup {
    Setup::read(text).unwrap()
}

#[test]
fn setups_are_read() {
    let s = setup("40,hand,attacks,1+2");
    assert_eq!((s.playouts, s.knows, s.turns), (40, Knows::Hand, [1, 2]));
    assert!(s.attacks && !s.blocks && !s.casts);
    let s = setup("");
    assert!(s.attacks && s.blocks && s.casts);
    assert!(!s.mixed && !s.late && !s.thrifty);
    let s = setup("mixed,late,thrifty");
    assert!(s.mixed && s.late && s.thrifty);
    assert!(Setup::read("hnad").is_err());
}

/// The same seed, the same games; and all answers are legal, or `play_many` fails.
#[test]
fn searching_games_can_be_repeated() {
    let decks = trick_decks();
    let how = |knows| Pilot::Search(Setup { playouts: 8, knows, ..setup("1+1") });
    let play = |pilots| {
        let pairings = [(0, 1)];
        let reference = Reference::default();
        let terms = Terms { turns: 12, ..Terms::default() };
        let played = play_many(&decks, &pairings, pilots, &reference, terms, 7, false).unwrap();
        assert!(played.iter().all(|p| !p.1.broken));
        played.iter().map(|p| (p.1.result, p.1.turns)).collect::<Vec<_>>()
    };
    for knows in [Knows::List, Knows::Hand, Knows::All] {
        let once = play([how(knows), Pilot::Doubles]);
        assert_eq!(once, play([how(knows), Pilot::Doubles]));
    }
}

/// Plays games between two `Heuristic`s, and shows each decision to `see`.
fn watch(games: u64, mut see: impl FnMut(&Game, &Seat)) {
    let decks = trick_decks();
    for index in 0..games {
        let both = decks.iter().map(|d| d.deck.clone()).collect();
        let m = Matchup::new(both, vec![AgentKind::Heuristic; 2], Reference::default());
        let (mut g, _) = m.game(3, index).unwrap();
        let mut players = [0, 1].map(Heuristic::new);
        while g.run().is_some() && g.turn().number < 14 {
            let seat = Seat::deciding(&g).unwrap();
            see(&g, &seat);
            let a = players[seat.player().index()].decide(&seat);
            g.submit(a).unwrap();
        }
    }
}

#[test]
fn a_fair_search_does_not_see_hidden_cards() {
    let fair = Setup { playouts: 8, ..setup("1+0") };
    let mut asked = 0;
    watch(3, |g, seat| {
        if !matches!(seat.decision().kind, Kind::Attack(_) | Kind::Block(_)) {
            return;
        }
        asked += 1;
        let other = g.sample(seat.player(), 99);
        let answer = |g| Search::new(fair, 5).decide(&Seat::deciding(g).unwrap());
        assert_eq!(answer(g), answer(&other));
    });
    assert!(asked > 20, "{asked} questions");
}

/// Where the player inside blocks an attacker with two creatures, they are enough to kill it, and one of them survives.
#[test]
fn double_blocks_kill() {
    let mut double = 0;
    watch(40, |g, seat| {
        if !matches!(seat.decision().kind, Kind::Block(_)) {
            return;
        }
        let Answer::Block(v) = Doubles::new(5).decide(seat) else { panic!("it is a block") };
        let size = |o| (g.chars(o).power.unwrap(), g.chars(o).toughness.unwrap());
        for (_, a) in &v {
            let by: Vec<_> = v.iter().filter(|p| p.1 == *a).map(|p| size(p.0)).collect();
            if by.len() > 1 {
                double += 1;
                assert!(by.iter().map(|b| b.0).sum::<i32>() >= size(*a).1);
                assert!(by.iter().map(|b| b.1).sum::<i32>() > size(*a).0);
            }
        }
    });
    assert!(double > 0);
}

/// In answer to Rebuke, `Heuristic` makes a tapped creature bigger that doesn't even fight, because it is still big at the end
/// of combat. The thrifty player keeps the card.
#[test]
fn no_trick_is_wasted_on_a_bystander() {
    let side = |life, battlefield: &str, hand: &str, library: &str| Half {
        life,
        battlefield: battlefield.into(),
        hand: hand.into(),
        library: library.into(),
    };
    let scene = Scene {
        turn: 11,
        active: 0,
        step: Step::BeginCombat,
        sides: [
            side(
                8,
                "Forest, Vastwood Gorger, Vastwood Gorger (tapped)",
                "Giant Growth",
                "2 Forest",
            ),
            side(2, "3 Forest, Plains, Vastwood Gorger", "Rebuke", "2 Forest"),
        ],
    };
    let mut g = scene.start(Config::default()).unwrap();
    let lines = ["attack: Vastwood Gorger", "block: Vastwood Gorger blocks Vastwood Gorger"];
    let (mut rebuked, mut wasted) = (false, false);
    while g.turn().number == 11 && !wasted {
        let d = g.decision().expect("nobody has won").clone();
        let step = g.turn().step;
        let all = answers(&g).expect("few answers");
        let find = |what: &str| all.iter().find(|a| say(&g, a).starts_with(what)).cloned();
        if rebuked && d.decider == PlayerId(0) && find("cast Giant Growth").is_some() {
            let seat = Seat::deciding(&g).unwrap();
            wasted = say(&g, &Doubles::new(1).decide(&seat)) == "cast Giant Growth";
            assert_eq!(say(&g, &Doubles::new(1).thrifty().decide(&seat)), "pass");
        }
        let line = lines.iter().find_map(|l| find(l));
        let rebuke = || find("cast Rebuke").filter(|_| step == Step::DeclareBlockers);
        let rebuke = rebuke();
        rebuked |= rebuke.is_some();
        let next = line.or(rebuke).or_else(|| find("pass")).unwrap_or_else(|| all[0].clone());
        g.submit(next).unwrap();
        g.run();
    }
    assert!(wasted);
}
