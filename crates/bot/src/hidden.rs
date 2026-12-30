//! Solves small games in which players don't know everything. The answer there is no single line of play but how often
//! to do what, so that nobody can gain by knowing it.
//!
//! The whole game is written down as a tree first. Then both players play against each other again and again, and shift
//! toward what they regret not having done (CFR+, Tammelin 2014). The proof that the result is right doesn't depend on
//! how it was found: it is what a perfect opponent, who knows the strategy but not the cards, gains against it.

use std::collections::HashMap;

/// What a game comes to next.
pub enum Next<S> {
    /// It is over, and this is what the first player has won. The second one loses as much.
    Over(f64),
    /// Each of these with its probability.
    Chance(Vec<(f64, S)>),
    /// Player 0 or 1 chooses one of so many options.
    Choice {
        who: usize,
        /// Stands for everything that this player has seen and done so far, and for nothing else. If it is the same,
        /// they have to do the same.
        knows: u64,
        options: usize,
    },
}

/// The rules of a game for two players.
pub trait Rules {
    type State;
    fn next(&self, s: &Self::State) -> Result<Next<Self::State>, String>;
    /// What comes of the option with this number.
    fn choose(&self, s: &Self::State, option: usize) -> Self::State;
    /// A situation and its options in words.
    fn say(&self, s: &Self::State) -> (String, Vec<String>);
}

enum Node {
    Over(f64),
    /// The first of them in `Tree::chances`.
    Chance {
        first: usize,
        n: usize,
    },
    /// The first of them in `Tree::kids`.
    Choice {
        set: usize,
        first: usize,
    },
}

/// All situations that a player can't tell apart.
pub struct Set {
    pub who: usize,
    pub name: String,
    pub options: Vec<String>,
    /// The number of its first option among all of them.
    first: usize,
    nodes: Vec<usize>,
}

pub struct Tree {
    nodes: Vec<Node>,
    chances: Vec<(f64, usize)>,
    kids: Vec<usize>,
    pub sets: Vec<Set>,
    /// How many options there are in all sets together.
    options: usize,
}

/// How often each option is taken, in the order of `Tree::sets`.
pub type Strategy = Vec<f64>;

impl Tree {
    /// Writes down the game from its beginning, unless it has more than `limit` nodes.
    pub fn build<R: Rules>(rules: &R, start: R::State, limit: usize) -> Result<Tree, String> {
        let mut t = Tree { nodes: vec![], chances: vec![], kids: vec![], sets: vec![], options: 0 };
        t.grow(rules, start, &mut HashMap::new(), limit)?;
        Ok(t)
    }
    fn grow<R: Rules>(
        &mut self,
        rules: &R,
        s: R::State,
        known: &mut HashMap<(usize, u64), usize>,
        limit: usize,
    ) -> Result<usize, String> {
        let at = self.nodes.len();
        if at >= limit {
            return Err(format!("the game has more than {limit} nodes"));
        }
        // Its place is taken first, because others come before all is known about it.
        self.nodes.push(Node::Over(0.0));
        self.nodes[at] = match rules.next(&s)? {
            Next::Over(value) => Node::Over(value),
            Next::Chance(all) => {
                let n = all.len();
                let grown: Result<Vec<_>, String> = (all.into_iter())
                    .map(|(p, s)| Ok((p, self.grow(rules, s, known, limit)?)))
                    .collect();
                let first = self.chances.len();
                self.chances.extend(grown?);
                Node::Chance { first, n }
            }
            Next::Choice { who, knows, options } => {
                let set = *known.entry((who, knows)).or_insert_with(|| {
                    let (name, words) = rules.say(&s);
                    let first = self.options;
                    self.options += options;
                    self.sets.push(Set { who, name, options: words, first, nodes: vec![] });
                    self.sets.len() - 1
                });
                if self.sets[set].options.len() != options {
                    let name = &self.sets[set].name;
                    return Err(format!(
                        "who can't tell situations apart has other options: {name}"
                    ));
                }
                self.sets[set].nodes.push(at);
                let grown: Result<Vec<_>, String> = (0..options)
                    .map(|i| self.grow(rules, rules.choose(&s, i), known, limit))
                    .collect();
                let first = self.kids.len();
                self.kids.extend(grown?);
                Node::Choice { set, first }
            }
        };
        Ok(at)
    }
    pub fn len(&self) -> usize {
        self.nodes.len()
    }
    pub fn is_empty(&self) -> bool {
        self.nodes.is_empty()
    }

    fn range(&self, set: usize) -> std::ops::Range<usize> {
        let s = &self.sets[set];
        s.first..s.first + s.options.len()
    }
    /// How often the options of this set are taken.
    pub fn chances<'a>(&self, of: &'a Strategy, set: usize) -> &'a [f64] {
        &of[self.range(set)]
    }

    /// How likely each set is reached if both play like this.
    pub fn reached(&self, of: &Strategy) -> Vec<f64> {
        let mut out = vec![0.0; self.sets.len()];
        let mut todo = vec![(0, 1.0)];
        while let Some((at, p)) = todo.pop() {
            match self.nodes[at] {
                Node::Over(_) => {}
                Node::Chance { first, n } => {
                    todo.extend(self.chances[first..first + n].iter().map(|(c, k)| (*k, p * c)));
                }
                Node::Choice { set, first } => {
                    out[set] += p;
                    let each = self.range(set).enumerate();
                    todo.extend(each.map(|(i, o)| (self.kids[first + i], p * of[o])));
                }
            }
        }
        out
    }

    /// What the first player wins on average if both play like this.
    pub fn value(&self, of: &Strategy) -> f64 {
        self.value_at(0, of)
    }
    fn value_at(&self, at: usize, of: &Strategy) -> f64 {
        match self.nodes[at] {
            Node::Over(v) => v,
            Node::Chance { first, n } => {
                self.chances[first..first + n].iter().map(|(p, k)| p * self.value_at(*k, of)).sum()
            }
            Node::Choice { set, first } => {
                let each = self.range(set).enumerate().filter(|(_, o)| of[*o] > 0.0);
                each.map(|(i, o)| of[o] * self.value_at(self.kids[first + i], of)).sum()
            }
        }
    }

    /// What the first player wins on average if this player does as well as possible against the strategy of the
    /// other one, without seeing hidden cards.
    pub fn best_against(&self, of: &Strategy, who: usize) -> f64 {
        let mut b = Best {
            tree: self,
            of,
            who,
            reach: vec![0.0; self.nodes.len()],
            values: vec![None; self.nodes.len()],
            chosen: vec![None; self.sets.len()],
        };
        b.spread(0, 1.0);
        let sign = if who == 0 { 1.0 } else { -1.0 };
        sign * b.value(0)
    }
}

/// Finds the best answer to a strategy.
struct Best<'a> {
    tree: &'a Tree,
    of: &'a Strategy,
    who: usize,
    /// How likely each node is, as far as it is up to chance and the other player.
    reach: Vec<f64>,
    /// The value of each node for `who`, once it is known.
    values: Vec<Option<f64>>,
    /// What `who` does in each set.
    chosen: Vec<Option<usize>>,
}

impl Best<'_> {
    fn spread(&mut self, at: usize, p: f64) {
        self.reach[at] = p;
        let t = self.tree;
        match t.nodes[at] {
            Node::Over(_) => {}
            Node::Chance { first, n } => {
                t.chances[first..first + n].iter().for_each(|(c, k)| self.spread(*k, p * c));
            }
            Node::Choice { set, first } => {
                for (i, o) in t.range(set).enumerate() {
                    let c = if t.sets[set].who == self.who { 1.0 } else { self.of[o] };
                    self.spread(t.kids[first + i], p * c);
                }
            }
        }
    }
    fn value(&mut self, at: usize) -> f64 {
        if let Some(v) = self.values[at] {
            return v;
        }
        let t = self.tree;
        let v = match t.nodes[at] {
            Node::Over(v) => v * if self.who == 0 { 1.0 } else { -1.0 },
            Node::Chance { first, n } => {
                t.chances[first..first + n].iter().map(|(p, k)| p * self.value(*k)).sum()
            }
            Node::Choice { set, first } if t.sets[set].who == self.who => {
                let i = self.choose(set);
                self.value(t.kids[first + i])
            }
            Node::Choice { set, first } => {
                let each = t.range(set).enumerate();
                each.map(|(i, o)| self.of[o] * self.value(t.kids[first + i])).sum()
            }
        };
        self.values[at] = Some(v);
        v
    }
    /// The option that is best on average over all situations that this could be. It asks only for the values of
    /// what comes later, since players don't forget what they have seen and done.
    fn choose(&mut self, set: usize) -> usize {
        if let Some(i) = self.chosen[set] {
            return i;
        }
        let t = self.tree;
        let worth = |b: &mut Self, i: usize| -> f64 {
            let nodes = t.sets[set].nodes.iter();
            nodes
                .map(|n| match t.nodes[*n] {
                    Node::Choice { first, .. } => b.reach[*n] * b.value(t.kids[first + i]),
                    _ => unreachable!("only choices are in sets"),
                })
                .sum()
        };
        let all: Vec<f64> = (0..t.sets[set].options.len()).map(|i| worth(self, i)).collect();
        let i = (0..all.len()).max_by(|a, b| all[*a].total_cmp(&all[*b])).expect("an option");
        self.chosen[set] = Some(i);
        i
    }
}

/// How a game is played best, as far as it has been worked out.
pub struct Solved {
    pub strategy: Strategy,
    /// What the first player wins on average if both play like this.
    pub value: f64,
    /// What the first player is sure of with their strategy, whatever the other one does, and what they can't get
    /// more than against that of the second player. The value of the game is certainly between these two.
    pub sure: (f64, f64),
    pub rounds: usize,
}

impl Solved {
    /// What a perfect opponent gains against the two strategies, added up. 0 is best.
    pub fn exploitability(&self) -> f64 {
        self.sure.1 - self.sure.0
    }
}

/// How often the proof is looked at.
const EVERY: usize = 50;

impl Tree {
    /// Plays until a perfect opponent gains less than `enough`, or for so many rounds.
    pub fn solve(&self, enough: f64, rounds: usize) -> Solved {
        let mut c = Regrets {
            tree: self,
            regrets: vec![0.0; self.options],
            sums: vec![0.0; self.options],
            now: vec![0.0; self.options],
        };
        (0..self.sets.len()).for_each(|s| c.settle(s));
        let mut round = 0;
        loop {
            for _ in 0..EVERY {
                round += 1;
                for who in 0..2 {
                    c.learn(0, who, 1.0, 1.0, round as f64);
                    for s in (0..self.sets.len()).filter(|s| self.sets[*s].who == who) {
                        c.settle(s);
                    }
                }
            }
            let strategy = c.average();
            let sure = (self.best_against(&strategy, 1), self.best_against(&strategy, 0));
            if sure.1 - sure.0 < enough || round >= rounds {
                let value = self.value(&strategy);
                return Solved { strategy, value, sure, rounds: round };
            }
        }
    }
}

struct Regrets<'a> {
    tree: &'a Tree,
    /// How much more each option would have brought until now, but never less than nothing.
    regrets: Vec<f64>,
    /// How often each option was taken. Later rounds count more.
    sums: Vec<f64>,
    now: Strategy,
}

impl Regrets<'_> {
    /// What `who` wins from here on. `mine` and `theirs` say how likely this is, as far as it is up to them, and as
    /// far as it is up to the others and chance.
    fn learn(&mut self, at: usize, who: usize, mine: f64, theirs: f64, weight: f64) -> f64 {
        if mine == 0.0 && theirs == 0.0 {
            return 0.0;
        }
        let t = self.tree;
        match t.nodes[at] {
            Node::Over(v) => v * if who == 0 { 1.0 } else { -1.0 },
            Node::Chance { first, n } => {
                let all = &t.chances[first..first + n];
                all.iter().map(|(p, k)| p * self.learn(*k, who, mine, theirs * p, weight)).sum()
            }
            Node::Choice { set, first } if t.sets[set].who != who => {
                let each = t.range(set).enumerate();
                each.map(|(i, o)| {
                    let p = self.now[o];
                    p * self.learn(t.kids[first + i], who, mine, theirs * p, weight)
                })
                .sum()
            }
            Node::Choice { set, first } => {
                let range = t.range(set);
                let one = |(i, o): (usize, usize)| {
                    self.learn(t.kids[first + i], who, mine * self.now[o], theirs, weight)
                };
                let values: Vec<f64> = range.clone().enumerate().map(one).collect();
                let v: f64 = range.clone().zip(&values).map(|(o, v)| self.now[o] * v).sum();
                for (o, x) in range.zip(&values) {
                    self.regrets[o] += theirs * (x - v);
                    self.sums[o] += weight * mine * self.now[o];
                }
                v
            }
        }
    }
    /// From now on, each option is taken as often as it is regretted.
    fn settle(&mut self, set: usize) {
        let range = self.tree.range(set);
        self.regrets[range.clone()].iter_mut().for_each(|r| *r = r.max(0.0));
        share(&self.regrets[range.clone()], &mut self.now[range]);
    }
    fn average(&self) -> Strategy {
        let mut out = vec![0.0; self.sums.len()];
        for s in 0..self.tree.sets.len() {
            let range = self.tree.range(s);
            share(&self.sums[range.clone()], &mut out[range]);
        }
        out
    }
}

/// Shares that add up to 1, or equal ones if there is nothing to go by.
fn share(of: &[f64], out: &mut [f64]) {
    let sum: f64 = of.iter().sum();
    let even = 1.0 / of.len() as f64;
    out.iter_mut().zip(of).for_each(|(o, x)| *o = if sum > 0.0 { x / sum } else { even });
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Three cards, one for each player. Bet or pass, and then call or fold.
    struct Kuhn;
    #[derive(Clone)]
    struct Hand {
        cards: Option<[usize; 2]>,
        /// Whether each of them bet or called, in turn.
        bets: Vec<bool>,
    }
    impl Rules for Kuhn {
        type State = Hand;
        fn next(&self, s: &Hand) -> Result<Next<Hand>, String> {
            let Some(cards) = s.cards else {
                let deals = [[0, 1], [0, 2], [1, 0], [1, 2], [2, 0], [2, 1]];
                let one = |c| (1.0 / 6.0, Hand { cards: Some(c), bets: vec![] });
                return Ok(Next::Chance(deals.map(one).into()));
            };
            let showdown = |n: f64| if cards[0] > cards[1] { n } else { -n };
            Ok(match s.bets[..] {
                [false, false] => Next::Over(showdown(1.0)),
                [true, true] | [false, true, true] => Next::Over(showdown(2.0)),
                [true, false] => Next::Over(1.0),
                [false, true, false] => Next::Over(-1.0),
                _ => {
                    let who = s.bets.len() % 2;
                    let line = s.bets.iter().fold(1, |n, b| 2 * n + u64::from(*b));
                    Next::Choice { who, knows: 100 * line + cards[who] as u64, options: 2 }
                }
            })
        }
        fn choose(&self, s: &Hand, option: usize) -> Hand {
            let mut s = s.clone();
            s.bets.push(option == 1);
            s
        }
        fn say(&self, s: &Hand) -> (String, Vec<String>) {
            let who = s.bets.len() % 2;
            let card = ["jack", "queen", "king"][s.cards.unwrap()[who]];
            (format!("{card} after {:?}", s.bets), vec!["pass".into(), "bet".into()])
        }
    }

    /// Its value has been known since 1950, and so has how to play it: the first player bets with a jack a third as
    /// often as with a king, and the second one bluffs with a third of the jacks and calls with a third of the queens.
    #[test]
    fn kuhn_poker_has_the_known_value() {
        let start = Hand { cards: None, bets: vec![] };
        let t = Tree::build(&Kuhn, start, 1000).unwrap();
        assert_eq!((t.len(), t.sets.len()), (55, 12));
        let s = t.solve(1e-4, 100_000);
        assert!(s.exploitability() < 1e-4, "{}", s.exploitability());
        assert!((s.value + 1.0 / 18.0).abs() < 1e-4, "{}", s.value);
        assert!(s.sure.0 <= -1.0 / 18.0 && s.sure.1 >= -1.0 / 18.0);
        let bets = |name: &str| {
            let i = t.sets.iter().position(|x| x.name == name).unwrap();
            t.chances(&s.strategy, i)[1]
        };
        let near = |a: f64, b: f64| assert!((a - b).abs() < 0.02, "{a} instead of {b}");
        near(bets("jack after []"), bets("king after []") / 3.0);
        near(bets("queen after []"), 0.0);
        near(bets("jack after [false]"), 1.0 / 3.0);
        near(bets("queen after [true]"), 1.0 / 3.0);
        near(bets("king after [true]"), 1.0);
    }

    /// A strategy that can be exploited is told so: whoever always bets loses to one who calls with the better cards.
    #[test]
    fn a_bad_strategy_has_a_price() {
        let start = Hand { cards: None, bets: vec![] };
        let t = Tree::build(&Kuhn, start, 1000).unwrap();
        let always: Strategy = (0..24).map(|i| f64::from(i % 2 == 1)).collect();
        // The second player folds the jack, and is even with the queen: (1 + 0 - 2) / 3.
        assert!((t.best_against(&always, 1) + 1.0 / 3.0).abs() < 1e-9);
        assert!((t.value(&always)).abs() < 1e-9);
    }
}
