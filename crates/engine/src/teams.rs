//! Teams: who is on whose side, and what that changes. CR 102.3, 102.4, 804, 808, 809, 811.

use crate::{
    card::{Ability, Activated, Modify},
    game::Deck,
    state::*,
    types::{Entity, ObjId, PlayerId},
};
use std::{
    collections::BTreeMap,
    sync::{Arc, LazyLock},
};

/// For each team, the seats of its players that have nobody of the same team to their right. A team
/// that sits together has one. Seat 0 is to the left of the last one.
fn right_ends(teams: &[u8]) -> BTreeMap<u8, Vec<usize>> {
    let mut out: BTreeMap<u8, Vec<usize>> = BTreeMap::new();
    for (i, team) in teams.iter().enumerate() {
        let ends = out.entry(*team).or_default();
        if teams[(i + teams.len() - 1) % teams.len()] != *team {
            ends.push(i);
        }
    }
    out
}

/// How far a range has to reach from a seat for this many of `those` to be in it.
fn reaching(seat: usize, those: &[usize], many: usize, seats: usize) -> u8 {
    let mut far: Vec<_> =
        those.iter().map(|s| seat.abs_diff(*s)).map(|d| d.min(seats - d)).collect();
    far.sort();
    far[many - 1] as u8
}

/// How the usual variants with teams are played.
impl Config {
    /// Each team sits together, in the order of the seats. Any number of opponents can
    /// be attacked, creatures aren't deployed, and nothing limits the range of influence.
    /// [CR 808.1, 808.2, 808.3, 808.3a, 808.3b]
    pub fn team_vs_team(sizes: &[usize]) -> Config {
        let teams = sizes.iter().enumerate().flat_map(|(t, n)| vec![t as u8; *n]).collect();
        Config { teams, ..Config::default() }
    }
    /// Teams with an emperor in the middle, who can deploy creatures. The ranges of influence reach
    /// just far enough for a general to have one general of another team in it, and for an
    /// emperor to have two. [CR 809.1, 809.2, 809.3, 809.3a, 809.3b, 809.3c, 809.6, 809.6a]
    pub fn emperor(teams: usize, size: usize) -> Config {
        let team = Config::team_vs_team(&vec![size; teams]);
        let seats = teams * size;
        let is_emperor = |s: &usize| s % size == size / 2;
        let range = |s: usize| {
            let against = |o: &usize| o / size != s / size && !is_emperor(o);
            let generals: Vec<_> = (0..seats).filter(against).collect();
            reaching(s, &generals, if is_emperor(&s) { 2 } else { 1 }, seats)
        };
        Config {
            emperors: true,
            deploy_creatures: true,
            attacks: Attacks::Neighbors,
            ranges: (0..seats).map(range).collect(),
            ..team
        }
    }
    /// Nobody sits next to a teammate, and one can only attack those one sits next to.
    /// [CR 811.1, 811.2, 811.2a, 811.2b, 811.2c, 811.3, 811.4]
    pub fn alternating_teams(teams: usize, size: usize) -> Config {
        Config {
            teams: (0..teams * size).map(|s| (s % teams) as u8).collect(),
            attacks: Attacks::Neighbors,
            ranges: vec![2],
            ..Config::default()
        }
    }

    /// Whether these teams can play like this.
    pub(crate) fn check_teams(&self, players: usize) -> Result<(), String> {
        if self.teams.is_empty() {
            return match (self.emperors, self.deploy_creatures) {
                (true, _) => Err("only teams have emperors".into()),
                // [CR 804.1, 806.2c, 807.2c]
                (_, true) => Err("creatures can only be deployed to teammates".into()),
                _ => Ok(()),
            };
        }
        if self.teams.len() != players {
            return Err(format!("teams for {} players, not {players}", self.teams.len()));
        }
        let ends = right_ends(&self.teams);
        if ends.len() < 2 {
            return Err("a game needs at least two teams".into());
        }
        if self.emperors {
            let size = |t: &u8| self.teams.iter().filter(|x| *x == t).count();
            let first = size(&self.teams[0]);
            // [CR 809.2, 809.6]
            if ends.keys().any(|t| size(t) != first) || first < 3 {
                return Err("teams with emperors have the same size, at least three".into());
            }
            if ends.values().any(|e| e.len() != 1) {
                return Err("teams with emperors sit together".into());
            }
        }
        Ok(())
    }
    pub(crate) fn team_of(&self, p: PlayerId) -> Option<u8> {
        self.teams.get(p.index()).copied()
    }
    /// The teams that sit together, each with the player in its middle, or to the left of that if
    /// it has an even number of players. [CR 808.4, 809.2]
    pub(crate) fn middles(&self) -> Vec<PlayerId> {
        let n = self.teams.len();
        let middle = |(t, ends): (&u8, &Vec<usize>)| {
            let [first] = ends[..] else { return None };
            let size = self.teams.iter().filter(|x| *x == t).count();
            Some(PlayerId(((first + size / 2) % n) as u8))
        };
        right_ends(&self.teams).iter().filter_map(middle).collect()
    }
}

impl Game {
    /// [CR 102.2, 102.3]
    pub(crate) fn are_opponents(&self, a: PlayerId, b: PlayerId) -> bool {
        a != b && (self.config.teams.is_empty() || self.config.team_of(a) != self.config.team_of(b))
    }
    /// [CR 102.3]
    pub(crate) fn are_teammates(&self, a: PlayerId, b: PlayerId) -> bool {
        a != b && !self.are_opponents(a, b)
    }
    /// In turn order. [CR 101.4]
    pub(crate) fn opponents_of(&self, p: PlayerId) -> impl Iterator<Item = PlayerId> + use<'_> {
        self.apnap().filter(move |q| self.are_opponents(p, *q))
    }
    /// "Your team": a player and their teammates. [CR 102.4]
    pub(crate) fn team(&self, p: PlayerId) -> impl Iterator<Item = PlayerId> + use<'_> {
        self.apnap().filter(move |q| !self.are_opponents(p, *q))
    }
    /// [CR 809.2]
    pub(crate) fn is_emperor(&self, p: PlayerId) -> bool {
        self.config.emperors && self.config.middles().contains(&p)
    }

    /// The game is won by this player, and by everybody on their team, even those who had lost
    /// it. [CR 104.2a, 104.2c, 104.2d, 809.5a]
    pub(crate) fn won_by(&self, p: PlayerId) -> GameResult {
        match self.config.team_of(p) {
            None => GameResult::Win(p),
            Some(_) => {
                let all = (0..self.players.len()).map(|i| PlayerId(i as u8));
                GameResult::TeamWin(all.filter(|q| !self.are_opponents(p, *q)).collect())
            }
        }
    }
    /// An emperor's team loses with them, or it is a draw for all of them.
    /// [CR 104.3i, 104.4h, 809.5, 809.5b, 809.5c]
    pub(crate) fn falls_with(
        &self,
        p: PlayerId,
        reason: LossReason,
    ) -> Vec<(PlayerId, LossReason)> {
        if !self.is_emperor(p) {
            return vec![];
        }
        let reason = match reason {
            LossReason::Drawn => reason,
            _ => LossReason::Emperor,
        };
        self.team(p).filter(|q| *q != p).map(|q| (q, reason)).collect()
    }

    /// Who may look at a player's hand at any time: themselves and their teammates, but not those
    /// who sit apart from them. [CR 808.5, 809.7, 811.5]
    pub(crate) fn hand_seen_by(&self, owner: PlayerId) -> PlayerSet {
        let own = PlayerSet::one(owner);
        if self.config.teams.is_empty() {
            return own;
        }
        let apart = self.config.middles().is_empty();
        let near = |q: &PlayerId| self.are_neighbors(owner, *q);
        let team = self.team(owner).filter(|q| *q != owner && (!apart || near(q)));
        team.fold(own, PlayerSet::and)
    }
    /// Of the players still in the game. [CR 809.3c, 811.4]
    pub(crate) fn are_neighbors(&self, a: PlayerId, b: PlayerId) -> bool {
        self.next_player(a) == b || self.next_player(b) == a
    }
    /// Those who may look at each other's hands do. [CR 811.5]
    pub(crate) fn share_hands(&mut self) {
        if self.config.teams.is_empty() {
            return;
        }
        for p in self.apnap().collect::<Vec<_>>() {
            let (hand, to) = (self.player(p).hand.clone(), self.hand_seen_by(p));
            self.show(&hand, to);
        }
    }

    /// The creatures with an ability because of the deploy creatures option. [CR 804.2]
    pub(crate) fn deployable(&self) -> Vec<ObjId> {
        if !self.config.deploy_creatures {
            return vec![];
        }
        let there = self.battlefield.iter().copied();
        there.filter(|o| self.chars(*o).is(crate::types::CardType::Creature)).collect()
    }
    /// "{T}: Target teammate gains control of this creature. Activate only as a sorcery."
    /// [CR 804.2]
    pub(crate) fn deploying() -> Arc<Vec<Modify>> {
        static ABILITY: LazyLock<Arc<Vec<Modify>>> = LazyLock::new(|| {
            let read = ron::from_str::<Activated>(
                "(cost: [Tap], sorcery_speed: true, body: (
                    targets: [(what: [Teammate])],
                    effects: [Lasting(what: This, does: [Control(Target(0))], until: Forever)],
                ))",
            );
            let ability = Ability::Activated(Arc::new(read.expect("valid")));
            Arc::new(vec![Modify::Gain(vec![ability])])
        });
        ABILITY.clone()
    }

    /// Who might answer for a player who has left: any other player, but another opponent for an
    /// opponent if there is one. [CR 800.4g]
    pub(crate) fn stand_ins(&self, you: PlayerId, of: PlayerId) -> Vec<PlayerId> {
        let others: Vec<_> = self.players_from(you).filter(|q| *q != you).collect();
        let against = |q: &PlayerId| self.are_opponents(you, *q);
        if self.are_opponents(you, of) && others.iter().any(against) {
            return others.into_iter().filter(against).collect();
        }
        if others.is_empty() { vec![you] } else { others }
    }
    /// Whether it is controlled by, owned by, or is an opponent of this player, wherever it is.
    /// [CR 700.13]
    pub(crate) fn is_against(&self, p: PlayerId, e: &Entity) -> bool {
        match e {
            Entity::Player(q) => self.are_opponents(p, *q),
            Entity::Object(o) => {
                let o = self.obj(*o);
                match o.zone {
                    Zone::Battlefield | Zone::Stack => {
                        o.controller.is_some_and(|q| self.are_opponents(p, q))
                    }
                    Zone::Graveyard => self.are_opponents(p, o.owner),
                    _ => false,
                }
            }
        }
    }
}

/// All cards of these decks as one, for a team that shares its card pool.
pub(crate) fn together(decks: &[Deck]) -> Deck {
    let mut all = Deck::default();
    for d in decks {
        all.main.extend(d.main.iter().cloned());
        all.sideboard.extend(d.sideboard.iter().cloned());
        all.attractions.extend(d.attractions.iter().cloned());
    }
    all
}

#[cfg(test)]
mod tests {
    use super::*;

    // [CR 809.3a, 809.6a]
    #[test]
    fn ranges_of_emperors_and_generals() {
        assert_eq!(Config::emperor(2, 3).ranges, [1, 2, 1, 1, 2, 1]);
        assert_eq!(Config::emperor(2, 5).ranges, [1, 2, 3, 2, 1, 1, 2, 3, 2, 1]);
        assert_eq!(Config::emperor(3, 3).ranges, [1, 2, 1, 1, 2, 1, 1, 2, 1]);
    }

    // [CR 808.4, 809.4]
    #[test]
    fn the_middle_of_a_team() {
        let middles = |sizes: &[usize]| {
            let all = Config::team_vs_team(sizes).middles();
            all.into_iter().map(|p| p.0).collect::<Vec<_>>()
        };
        assert_eq!(middles(&[3, 3]), [1, 4]);
        assert_eq!(middles(&[2, 4]), [1, 4]);
        let around = Config { teams: vec![0, 1, 1, 0, 0], ..Config::default() };
        assert_eq!(around.middles(), [PlayerId(4), PlayerId(2)]);
        assert!(Config::alternating_teams(2, 2).middles().is_empty());
    }
}
