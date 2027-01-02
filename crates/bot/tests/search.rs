//! Bot 1 and the player inside it.

use mtg_bot::{
    decks::{self, Named},
    play::{Pilot, Terms, play_many},
    scene::{Half, Scene, answers, say},
    scripts::{Script, Style},
    search::{Doubles, Knows, Search, Setup, world},
    twins,
};
use mtg_cards::CardDb;
use mtg_engine::{
    Game,
    decision::{Answer, Choice, Kind},
    names::Reference,
    state::{Config, Step, Zone},
    types::{CardType, PlayerId},
};
use mtg_sim::{
    AgentKind, Matchup, Seat,
    agent::{Agent, Told},
    heuristic::Heuristic,
};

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
    assert!(!s.mixed && !s.late && !s.thrifty && !s.learned && !s.habits);
    let s = setup("mixed,late,thrifty,learned,habits,answers,targets");
    assert!(s.mixed && s.late && s.thrifty && s.learned && s.habits && s.answers && s.targets);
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
    let bots =
        ["1+0", "1+0,thrifty,learned", "1+0,habits"].map(|how| Setup { playouts: 8, ..setup(how) });
    let mut asked = 0;
    watch(3, |g, seat| {
        if !matches!(seat.decision().kind, Kind::Attack(_) | Kind::Block(_)) {
            return;
        }
        asked += 1;
        let other = g.sample(seat.player(), 99);
        for fair in bots {
            let answer = |g| Search::new(fair, 5).decide(&Seat::deciding(g).unwrap());
            assert_eq!(answer(g), answer(&other));
        }
    });
    assert!(asked > 20, "{asked} questions");
}

/// What a cheating bot is told is true, card by card and in the right order, and what it isn't told is dealt again.
#[test]
fn cheats_are_told_the_truth() {
    let names = |g: &Game, zone, p| {
        let all = g.zone(zone, PlayerId(p));
        all.iter().map(|o| g.chars(*o).name.to_string()).collect::<Vec<_>>()
    };
    let (mut same_libraries, mut asked) = (0, 0);
    watch(3, |g, seat| {
        let [all, hands] = [Told::All, Told::Hands].map(|told| seat.cheat(5, told));
        for p in 0..2 {
            assert_eq!(names(&all, Zone::Library, p), names(g, Zone::Library, p));
            for w in [&all, &hands] {
                assert_eq!(names(w, Zone::Hand, p), names(g, Zone::Hand, p));
            }
            // The next card is the last one of the list.
            let next = world(seat, Knows::Next(2), 5);
            assert_eq!(names(&next, Zone::Hand, p), names(g, Zone::Hand, p));
            let (told, true_ones) = (names(&next, Zone::Library, p), names(g, Zone::Library, p));
            assert!(told.iter().rev().take(2).eq(true_ones.iter().rev().take(2)));
            assert_ne!(told, true_ones);
            asked += 1;
            same_libraries +=
                u32::from(names(&hands, Zone::Library, p) == names(g, Zone::Library, p));
        }
    });
    assert!(asked > 100 && same_libraries == 0, "{same_libraries} of {asked}");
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

/// Each style does what its name says, in games against `Heuristic`.
#[test]
fn styles_are_kept() {
    let decks = trick_decks();
    let mut attacks = [0, 0];
    for (n, style) in [Style::Always, Style::Never, Style::Holds].into_iter().enumerate() {
        for index in 0..20 {
            let m = Matchup {
                config: Config { record_public: true, ..Config::default() },
                ..Matchup::new(
                    decks.iter().map(|d| d.deck.clone()).collect(),
                    vec![AgentKind::Random; 2],
                    Reference::default(),
                )
            };
            let (mut g, _) = m.game(5, index).unwrap();
            let me = PlayerId((index % 2) as u8);
            let mut script = Script::new(style, index);
            let mut other = Heuristic::new(index);
            let mut attacked = false;
            while g.run().is_some() {
                let seat = Seat::deciding(&g).unwrap();
                let mine = seat.player() == me;
                let answer = if mine { script.decide(&seat) } else { other.decide(&seat) };
                match (&answer, style) {
                    (Answer::Attack(v), _) if !mine => attacked |= !v.is_empty(),
                    _ if !mine => {}
                    (Answer::Attack(v), Style::Never) => assert!(attacked || v.is_empty()),
                    (Answer::Attack(v), _) if n < 2 => attacks[0] += v.len(),
                    (Answer::Choose(i), Style::Holds) => {
                        let Kind::Choose { options, .. } = &g.decision().unwrap().kind else {
                            unreachable!("it chooses")
                        };
                        if let Choice::Cast(o) = options[*i]
                            && g.chars(o).is(CardType::Instant)
                        {
                            assert!(!g.is_active(me) || !g.stack().is_empty());
                            attacks[1] += 1;
                        }
                    }
                    _ => {}
                }
                g.submit(answer).unwrap();
            }
        }
    }
    assert!(attacks[0] > 100, "it attacks: {attacks:?}");
    assert!(attacks[1] > 5, "it casts tricks all the same: {attacks:?}");
}

/// Never attacks while the opponent has an untapped land, and otherwise always.
struct Shy;
impl Agent for Shy {
    fn decide(&mut self, seat: &Seat) -> Answer {
        let g = seat.sample(1);
        let ready = |o| g.chars(o).is(CardType::Land) && g.object(o).is_some_and(|o| !o.tapped);
        let open = g.controlled_by(PlayerId(1 - seat.player().0)).any(ready);
        let style = if open { Style::Never } else { Style::Always };
        Script::new(style, 1).decide(seat)
    }
}

#[test]
fn twins_and_controls_tell_caution_from_understanding() {
    let all = twins::twins();
    let controls = all.iter().filter(|t| t.is_control()).count();
    let pairs = all.len() - controls;
    assert!(pairs >= 8 && controls >= 5);
    for t in &all {
        assert!(t.is_control() != (twins::Twin::apart(&t.values) > 0.0));
    }
    // Who always attacks solves only the controls, and who is afraid of every untapped land only the pairs.
    let solved = twins::report(&|_, _| Box::new(Script::new(Style::Always, 1)), 1);
    assert_eq!(solved, [0, controls]);
    assert_eq!(twins::report(&|_, _| Box::new(Shy), 1), [pairs, 0]);
}

#[test]
fn what_the_twins_are_worth_was_computed() {
    // The other ones take longer, and are solved in the same way.
    let t = &twins::twins()[1];
    let again = t.solve(24, 2).unwrap();
    for (kept, now) in t.values.iter().zip(&again) {
        assert!(kept.keys().eq(now.keys()));
        assert!(kept.values().zip(now.values()).all(|(a, b)| (a - b).abs() < 1e-9));
    }
}

/// From a game against a person (30 December 2026). The bot has Prey Upon, and the Husk grows whenever its controller
/// sacrifices a creature. `search:80` let its Kird Ape fight the Husk, lost it, and killed nothing.
fn husk() -> Scene {
    let bot = Half {
        life: 14,
        battlefield:
            "3 Forest, Mountain (tapped), Flinthoof Boar, Centaur Courser, Kird Ape (sick)".into(),
        hand: "Prey Upon".into(),
        library: "10 Forest, 10 Centaur Courser".into(),
    };
    let person = Half {
        life: 17,
        battlefield: "4 Swamp, Nantuko Husk, Vampire Interloper".into(),
        hand: "2 Swamp".into(),
        library: "20 Swamp".into(),
    };
    Scene { turn: 8, active: 0, step: Step::PrecombatMain, sides: [bot, person] }
}

/// What an agent does until its spell is on the stack and the other player is asked, in words.
fn casts(agent: &mut dyn Agent, g: &mut Game) -> Vec<String> {
    let mut said = vec![];
    while g.stack().is_empty() || g.decision().unwrap().decider == PlayerId(0) {
        let seat = Seat::deciding(g).unwrap();
        if seat.player() != PlayerId(0) || g.turn().step != Step::PrecombatMain {
            break;
        }
        let a = agent.decide(&seat);
        said.push(say(g, &a));
        g.submit(a).unwrap();
        g.run();
    }
    said
}

/// It takes both: the players inside have to save the Husk, and the search has to compare targets.
#[test]
fn it_fights_no_creature_that_can_grow_in_response() {
    for seed in 0..3 {
        let mut g = husk().start(Config::default()).unwrap();
        let said = casts(&mut Search::new(setup("80,answers,targets"), seed), &mut g);
        assert!(said.contains(&"cast Prey Upon".into()), "{said:?}");
        assert!(!said.contains(&"choose their Nantuko Husk".into()), "{said:?}");
    }
}

/// After Prey Upon has been cast on this creature, whether the other player answers with the Husk.
fn is_saved(target: &str, mut agent: Doubles) -> bool {
    let mut g = husk().start(Config::default()).unwrap();
    let wanted = ["cast Prey Upon", "choose Kird Ape", target];
    while g.decision().unwrap().decider == PlayerId(0) {
        let all = answers(&g).unwrap();
        let next = all.iter().find(|a| wanted.contains(&&*say(&g, a))).or(all.first());
        g.submit(next.unwrap().clone()).unwrap();
        g.run();
    }
    let answer = agent.decide(&Seat::deciding(&g).unwrap());
    say(&g, &answer).starts_with("Activate")
}

#[test]
fn a_creature_is_saved_from_a_fight_only_if_that_helps() {
    let new = || Doubles::new(1);
    assert!(is_saved("choose their Nantuko Husk", new().answers()));
    assert!(!is_saved("choose their Nantuko Husk", new()));
    // Growing the Husk doesn't help another creature.
    assert!(!is_saved("choose their Vampire Interloper", new().answers()));
}
