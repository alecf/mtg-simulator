//! Events: the only way the game state changes. See docs/ARCHITECTURE.md §4.

use crate::combat::With;
use crate::{
    actions::Act,
    bounds::add_capped,
    card::{Ability, Cant, Chosen, Condition, Filter, Keyword, Modify, Phase, Ref, Slot},
    decision::{Choice, Kind, Reason},
    dungeons::Marker,
    eval::Scope,
    frame::Frame,
    kinds::Has,
    layers::{Lasting, Lasts},
    replace::{Aftermath, Applied, Asked, Item, PLACED_AT_BOTTOM, PLACED_ON_TOP, Settled, skip},
    state::*,
    types::{
        CardType, ColorSet, CounterKind, Counters, DEFENSE, Designation, Designations, Entity,
        LORE, LOYALTY, ManaType, ObjId, POISON, PlayerId, Sector, Subtype, TimeOfDay, Title,
    },
    view::{AbilityId, Chars, Layout},
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum MoveCause {
    Draw,
    Cast,
    PlayLand,
    Resolve,
    /// [CR 704.5f]
    ZeroToughness,
    Destroy,
    Discard,
    /// [CR 701.17]
    Mill,
    /// [CR 701.21]
    Sacrifice,
    /// [CR 701.6]
    Countered,
    /// A state-based action, such as the "legend rule". [CR 704.5i, 704.5j, 205.4d]
    StateBased,
    /// An instant or sorcery is done. [CR 608.2n, 304.2, 307.2]
    Done,
    /// It had no legal targets, so it didn't resolve. [CR 608.2b]
    NoTargets,
    Effect,
    /// What refers to it goes on finding it. [CR 400.7k]
    Followed,
    Mulligan,
    /// Who controlled it left the game. [CR 800.4a]
    Left,
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Event {
    TurnBegins {
        player: PlayerId,
        /// Steps of it to be skipped.
        skips: Vec<Step>,
        /// It is an extra turn. [CR 500.7]
        #[serde(default)]
        extra: bool,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        with: Vec<Delayed>,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        rules: Vec<Lasting>,
    },
    /// The phases of a turn are numbered.
    PhaseBegins {
        phase: u32,
        kind: Phase,
    },
    StepBegins {
        step: Step,
        /// Counts the phases of the turn.
        phase: u32,
    },
    /// Add phases to this turn, each with these steps, or steps to the current phase.
    /// They come directly after the current phase or step. [CR 500.8, 500.9, 500.10]
    AddPhases {
        phases: Vec<Vec<Step>>,
        /// Triggers of each of them.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        with: Vec<Delayed>,
        /// Directly before the phase that begins with the next one of these instead.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        before: Option<Step>,
    },
    AddSteps {
        steps: Vec<Step>,
        /// Directly before the next one of these instead.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        before: Option<Step>,
    },
    /// An extra turn, directly after this one. [CR 500.7]
    ExtraTurn {
        player: PlayerId,
        skips: Vec<Step>,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        with: Vec<Delayed>,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        rules: Vec<Lasting>,
    },
    /// An object changes zones and becomes a new one.
    /// [CR 400.7, 400.8, 400.10, 403.4, 406.1, 406.2, 406.7, 701.13a]
    Move(Move),
    /// Randomize a library, except these cards, which end up on top of it.
    /// [CR 701.24a, 701.24b]
    Shuffle {
        player: PlayerId,
        except: Vec<ObjId>,
        /// These stay at the bottom. [CR 701.24g]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        under: Vec<ObjId>,
        /// Who controls the spell or ability that has them do it.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<PlayerId>,
    },
    /// Randomize a supplementary deck. [CR 103.3a, 718.2]
    ShuffleDeck {
        player: PlayerId,
        zone: Zone,
    },
    /// These players see these cards. [CR 701.20a, 701.20e]
    Reveal {
        cards: Vec<ObjId>,
        to: PlayerSet,
    },
    /// Something face down on the battlefield is turned face up. [CR 708.8]
    TurnFaceUp {
        obj: ObjId,
        /// The value of X in the cost paid for that. [CR 702.37f, 702.168e]
        x: Option<i32>,
        /// Who did it.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<PlayerId>,
    },
    /// A spell merges with a permanent, over or under it. [CR 702.140c, 702.140d, 731.2]
    Merge {
        spell: ObjId,
        onto: ObjId,
        over: bool,
    },
    /// Turn it so that its other face is up. [CR 701.27a, 701.28a]
    Transform {
        obj: ObjId,
    },
    /// It becomes a 2/2 creature with no other characteristics, or is what the effect lists.
    /// [CR 708.2, 708.2a]
    TurnFaceDown {
        obj: ObjId,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        being: Option<Arc<Chars>>,
    },
    /// The continuous effect that began at this time ends. [CR 116.2c]
    EndEffect {
        at: u64,
    },
    /// Somebody else controls it now: what other events have led to. [CR 603.10d]
    ControlChanged {
        obj: ObjId,
        from: PlayerId,
    },
    /// Ignore the effect of a static ability this turn. [CR 116.2d]
    Ignore {
        player: PlayerId,
        obj: ObjId,
        ability: AbilityId,
    },
    /// Look through zones of `whose`. [CR 701.23a]
    Search {
        player: PlayerId,
        whose: PlayerId,
        zones: Vec<Zone>,
        /// Only so many cards from the top of the library. [CR 701.23f]
        top: Option<u32>,
    },
    /// Contains the moves of the cards. [CR 701.17a]
    Mill {
        player: PlayerId,
        count: u32,
    },
    /// So many coins are about to be flipped, and all but one ignored. [CR 705.1]
    FlipCoin {
        player: PlayerId,
        coins: u32,
        /// They come up heads whatever happens. [CR 705.3]
        heads: bool,
    },
    /// A coin was flipped. It has been called, and won or lost, or else it came up heads or tails.
    /// [CR 705.2]
    Coin {
        player: PlayerId,
        won: bool,
        called: bool,
    },
    /// So many dice are about to be rolled, and so many of the lowest rolls ignored.
    /// [CR 706.1, 706.6]
    RollDice {
        player: PlayerId,
        sides: u32,
        count: u32,
        ignored: u32,
        /// Each of them chooses one more roll to be ignored.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        ignored_by: Vec<PlayerId>,
    },
    /// A die was rolled: the natural result, and the result. [CR 706.2]
    Die {
        player: PlayerId,
        sides: u32,
        natural: u32,
        result: i32,
    },
    /// The planar die was rolled, perhaps as a special action. [CR 901.9]
    PlanarDie {
        player: PlayerId,
        face: crate::planes::PlanarFace,
        special: bool,
    },
    /// Its owner puts one of their stickers on it, for a name sticker after so many words.
    /// [CR 123.3]
    PutSticker {
        obj: ObjId,
        sticker: usize,
        after: usize,
        by: PlayerId,
    },
    /// These are now the stored results of an object. [CR 706.8a]
    StoreDice {
        obj: ObjId,
        given: u64,
        dice: Vec<(u32, i32)>,
    },
    /// Contains the move of a card, or the failure to. [CR 121.1]
    Draw {
        player: PlayerId,
    },
    /// Several cards, or one, as one instruction. [CR 121.2a]
    DrawCards {
        player: PlayerId,
        count: u32,
    },
    /// Cards drawn while something was being cast are seen now. [CR 121.8]
    SeeDrawn {
        cards: Vec<ObjId>,
    },
    DrawFromEmpty {
        player: PlayerId,
    },
    Tap {
        obj: ObjId,
        /// Who does it, if anybody.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<PlayerId>,
    },
    Untap {
        obj: ObjId,
    },
    AddMana {
        player: PlayerId,
        mana: Vec<Mana>,
        /// The permanent that is being tapped for mana. [CR 106.12b]
        tapped: Option<ObjId>,
        /// Who controls the spell or ability that adds it.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<PlayerId>,
    },
    /// The cumulative upkeep of this has been paid, with this mana, or not. [CR 702.24a]
    UpkeepPaid {
        obj: ObjId,
        player: PlayerId,
        spent: Option<Vec<ManaType>>,
    },
    /// A mana ability with {T} in its cost has resolved and made this. [CR 106.12a]
    TappedForMana {
        player: PlayerId,
        obj: ObjId,
        kinds: Vec<ManaType>,
        /// Not that: another spell or ability has. [CR 605.1b]
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        otherwise: bool,
        /// Whether a mana ability did it. [CR 605.3b]
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        ability: bool,
    },
    SpendMana {
        player: PlayerId,
        mana: Vec<Mana>,
    },
    EmptyMana {
        player: PlayerId,
        /// Only what is lost as this step ends.
        after: Option<Step>,
    },
    /// [CR 702.179a, 702.179c]
    Speed {
        player: PlayerId,
        to: u32,
    },
    /// Their emblem gains its next ability. [CR 701.54c]
    Tempted {
        player: PlayerId,
    },
    /// Someone becomes the monarch or takes the initiative. [CR 726.3, 727.3]
    Take {
        player: PlayerId,
        title: Title,
    },
    /// This player owns this from now on. [CR 407.3]
    Own {
        player: PlayerId,
        obj: ObjId,
    },
    /// `by` will control this player during their next turn. [CR 724.1]
    ControlNextTurn {
        player: PlayerId,
        by: PlayerId,
        /// They take an extra turn after that one. [CR 500.7]
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        extra: bool,
    },
    /// This dungeon card is brought into the game. [CR 309.2a]
    EnterDungeon {
        player: PlayerId,
        card: Arc<Chars>,
        became: Option<ObjId>,
    },
    /// The venture marker moves on. [CR 309.5a]
    EnterRoom {
        player: PlayerId,
        dungeon: ObjId,
        room: usize,
    },
    /// [CR 309.7]
    CompleteDungeon {
        player: PlayerId,
        dungeon: ObjId,
    },
    /// [CR 732.1]
    TimeOfDay {
        to: TimeOfDay,
        was: Option<TimeOfDay>,
    },
    /// [CR 710.4]
    Flip {
        obj: ObjId,
    },
    /// Half of a Room, 0 for the left one, is unlocked or locked. [CR 709.5c]
    Door {
        obj: ObjId,
        half: u8,
        by: PlayerId,
        unlock: bool,
    },
    /// [CR 717.2a]
    Level {
        obj: ObjId,
        to: u32,
    },
    /// [CR 702.131c, 702.195b]
    Get {
        player: PlayerId,
        what: Designation,
    },
    /// Contains its results. By an object, in combat or as an effect.
    /// [CR 120.1, 120.2a, 120.2b, 120.3]
    Damage {
        source: ObjId,
        target: Entity,
        amount: u32,
        combat: bool,
    },
    LoseLife {
        player: PlayerId,
        amount: u32,
        /// It is a result of damage. [CR 120.3a]
        damage: bool,
        /// It is a payment. [CR 119.4]
        paid: bool,
        /// [CR 729.1a]
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        radiation: bool,
    },
    GainLife {
        player: PlayerId,
        amount: u32,
        /// The source with lifelink whose damage this is a result of. All that it deals at the
        /// same time is one event. [CR 120.3f, 702.15e]
        lifelink: Option<ObjId>,
    },
    /// [CR 122.1]
    PutCounters {
        on: Entity,
        kind: CounterKind,
        count: u32,
        by: PlayerId,
        /// Not as part of a cost. [CR 614.16]
        effect: bool,
        /// How many there were. Filled in when the event is committed.
        had: u32,
    },
    /// No more than there are.
    RemoveCounters {
        from: Entity,
        kind: CounterKind,
        count: u32,
        /// Who removes them, if it is a player.
        by: Option<PlayerId>,
    },
    /// So many alike. Contains their creation one by one. [CR 616.1g]
    CreateTokens {
        token: Arc<Chars>,
        count: u32,
        by: PlayerId,
        tapped: bool,
        attached: Option<Entity>,
        joins: Option<Joins>,
        /// They enter with these. [CR 122.6]
        #[serde(default, skip_serializing_if = "Counters::is_empty")]
        counters: Counters,
        /// And so many of these others, because of a replacement effect. [CR 701.7b]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        more: Vec<(Arc<Chars>, u32)>,
    },
    /// [CR 111.1]
    CreateToken {
        token: Arc<Chars>,
        by: PlayerId,
        tapped: bool,
        /// Of an Aura, something it can't enchant means that it isn't created.
        attached: Option<Entity>,
        joins: Option<Joins>,
        #[serde(default, skip_serializing_if = "Counters::is_empty")]
        counters: Counters,
        became: Option<ObjId>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        entry: Option<Box<Entry>>,
    },
    /// This becomes prepared, or unprepared. [CR 723.3a, 723.3b]
    Prepare {
        obj: ObjId,
        on: bool,
    },
    /// A copy of a card, where the card is. [CR 707.12]
    CopyCard {
        card: ObjId,
        by: PlayerId,
        to: Option<Zone>,
        became: Option<ObjId>,
    },
    /// A copy of a card that isn't in the game, outside it. [CR 707.13]
    CopyNamedCard {
        card: Arc<Chars>,
        by: PlayerId,
        became: Option<ObjId>,
    },
    /// A player finds this card as they search their library. Only if an effect could do
    /// something about it. [CR 701.23]
    Find {
        player: PlayerId,
        card: ObjId,
    },
    /// A player plays a card because this ability says that they may. Only if it matters: once each
    /// turn, or because something happens when they do.
    UsePermission {
        player: PlayerId,
        source: ObjId,
        this: AbilityId,
    },
    /// It is assigned to a sector, or there are none any more. [CR 702.158b]
    Sector {
        obj: ObjId,
        sector: Option<Sector>,
    },
    /// [CR 114.1]
    CreateEmblem {
        emblem: Arc<Chars>,
        player: PlayerId,
        /// What its abilities know from the start. [CR 607.2]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        knows: Option<Box<Links>>,
        /// It is gone after this turn.
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        this_turn: bool,
    },
    /// This player, or one of their permanents, is about to do a keyword action. What it means
    /// comes after this, if nothing replaces it.
    Do {
        act: Act,
        player: PlayerId,
        what: Vec<Entity>,
        amount: u32,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        kind: Option<Subtype>,
    },
    /// All damage marked on it is removed. [CR 701.69a]
    Heal {
        obj: ObjId,
    },
    /// What made it so doesn't any more. [CR 701.60a]
    NoLonger {
        obj: ObjId,
        is: Designation,
    },
    /// Nobody goads it any more. [CR 701.15a]
    NoLongerGoaded {
        obj: ObjId,
    },
    /// Players have finished voting: who voted for what, as positions on the ballot. [CR 701.38]
    Voted {
        votes: Vec<(PlayerId, u32)>,
    },
    /// A keyword action has been done, whatever came of it. [CR 701.22d, 701.44b]
    Did {
        act: Act,
        player: PlayerId,
        /// What did it, or what it was done to.
        what: Vec<ObjId>,
        amount: u32,
        /// What it was done to, if `what` did it.
        to: Option<ObjId>,
    },
    /// Contains what happens to the spell or ability. [CR 701.6a]
    Counter {
        obj: ObjId,
        /// Where a spell goes, if the same effect says so. [CR 614.15]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        instead: Option<Box<Move>>,
        /// Who controls the spell or ability that counters it.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<PlayerId>,
    },
    /// Put an ability or a copy on the stack. [CR 602.2a, 603.3, 707.10]
    PutOnStack {
        kind: ObjKind,
        controller: PlayerId,
        announced: Arc<Announced>,
        /// Which half a copy of a Room is. [CR 709.5b]
        #[serde(default, skip_serializing_if = "is_ordinary")]
        side: u8,
        /// The new object. Filled in when the event is committed, unless it is
        /// known already.
        became: Option<ObjId>,
    },
    /// A creature is about to assign combat damage. Only proposed if something is waiting for it.
    /// [CR 510.1]
    Assigns {
        obj: ObjId,
    },
    /// Record what was announced for a spell or ability. [CR 601.2b, 601.2c]
    Announce {
        obj: ObjId,
        announced: Arc<Announced>,
        /// What becomes a target of it by this. [CR 601.2c, 115.7]
        targets: Vec<Entity>,
        /// It had been on the stack with other targets.
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        changed: bool,
    },
    /// Put things aside for the linked abilities of an object, those that the same effect
    /// gave it. [CR 607.1, 607.5]
    Link {
        obj: ObjId,
        given: u64,
        slot: Slot,
        what: Vec<Entity>,
        number: Option<i32>,
        word: Option<Chosen>,
        /// Instead of what was there.
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        anew: bool,
        /// With the words that were there.
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        also: bool,
    },
    /// [CR 104.2b]
    WinGame {
        player: PlayerId,
    },
    /// Cards of a library are put back on top of it, the first one on top. [CR 401.4]
    Arrange {
        player: PlayerId,
        by: PlayerId,
        cards: Vec<ObjId>,
    },
    /// [CR 104.4b]
    DrawGame,
    ReverseTurnOrder,
    /// Somebody is the defending player in this combat. [CR 507.1]
    Defending {
        player: PlayerId,
    },
    /// An ability, or a copy outside the stack, ceases to exist. [CR 608.2n, 704.5e]
    Cease {
        obj: ObjId,
        /// Its instructions have been followed.
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        resolved: bool,
    },
    /// Not proposed unless it is possible. [CR 701.3a]
    Attach {
        obj: ObjId,
        to: Entity,
        /// What it was attached to before. Filled in when the event is committed.
        from: Option<Entity>,
    },
    /// Counts a use towards "only once each turn". [CR 602.5b, 603.2h]
    Used {
        obj: ObjId,
        ability: AbilityId,
        /// It can't be activated again at all. [CR 702.177a]
        #[serde(default)]
        once: bool,
        /// This player has done what it says to do only once each turn. [CR 603.2h]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        done: Option<PlayerId>,
    },
    /// A player begins to activate a keyword ability. [CR 702.177b]
    Activating {
        player: PlayerId,
        word: Keyword,
    },
    /// An activated ability has been activated, which can be a keyword ability. [CR 602.2b]
    Activated {
        player: PlayerId,
        source: ObjId,
        word: Option<Keyword>,
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        loyalty: bool,
        /// {T} is in its activation cost.
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        tap: bool,
        /// The ability as it is on the stack.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        on_stack: Option<ObjId>,
    },
    CreateDelayed(Box<Delayed>),
    /// [CR 610.3]
    CreateReturn(Return),
    MarkDamage {
        obj: ObjId,
        source: ObjId,
        amount: u32,
        /// Its source has deathtouch. [CR 702.2b]
        deathtouch: bool,
    },
    /// Contains the move to the graveyard. [CR 701.8]
    Destroy {
        obj: ObjId,
        by: DestroyedBy,
    },
    /// It phases out, because it is attached to `with` or by itself. [CR 702.26b]
    PhaseOut {
        obj: ObjId,
        with: Option<ObjId>,
        /// Until something happens. [CR 610.4]
        held: bool,
    },
    /// [CR 702.26c]
    PhaseIn {
        obj: ObjId,
        tapped: bool,
    },
    /// Something was regenerated instead of destroyed. The rest are other events.
    /// [CR 701.19a]
    Regenerated {
        obj: ObjId,
    },
    /// Remove all damage marked on it.
    HealDamage {
        obj: ObjId,
    },
    /// This much damage wasn't dealt. [CR 615.13]
    Prevented {
        source: ObjId,
        target: Entity,
        amount: u32,
        /// The effect that prevented it.
        by: Applied,
    },
    /// A rule of a lasting effect has been used, for this much damage if it is a shield for
    /// some amount. [CR 615.7, 615.8]
    UseShield {
        at: u64,
        rule: usize,
        amount: u32,
    },
    /// The cleanup step's simultaneous actions. [CR 514.2]
    CleanupEffects,
    /// These players, who have lost, leave the game with all they own. [CR 800.4a]
    Leave {
        players: Vec<PlayerId>,
        /// The permanents that leave with them.
        gone: Vec<ObjId>,
    },
    LoseGame {
        player: PlayerId,
        reason: LossReason,
    },
    Attack {
        attackers: Vec<(ObjId, Entity)>,
        with: With,
    },
    /// Pairs of blocker and attacker; settles which attackers are blocked.
    Block {
        /// The player who blocks, for what attacks them.
        by: PlayerId,
        /// No other player does so after this. [CR 802.4]
        last: bool,
        blocks: Vec<(ObjId, ObjId)>,
    },
    CombatEnds,
    /// A bestowed Aura is what the card says again. [CR 702.103e]
    EndBestowed {
        obj: ObjId,
    },
    /// It isn't attached to anything any more. [CR 701.3d]
    Unattach {
        obj: ObjId,
        /// What it was attached to. Filled in when the event is committed.
        from: Option<Entity>,
    },
    /// [CR 702.95b]
    Pair {
        a: ObjId,
        b: ObjId,
    },
    /// A continuous effect begins. [CR 611.2]
    Lasting(Box<Lasting>),
    /// A battle has another protector. [CR 310.9f]
    Protect {
        battle: ObjId,
        by: PlayerId,
    },
    /// Damage beyond what is lethal, or all of a planeswalker's loyalty or a battle's
    /// defense. This only says that it was dealt. [CR 120.10]
    Excess {
        obj: ObjId,
        amount: u32,
        combat: bool,
    },
    /// An effect says that a permanent is attacking or blocking. [CR 508.4, 509.1g]
    Join {
        obj: ObjId,
        joins: Option<Joins>,
    },
    /// An effect says that an attacking creature becomes blocked. [CR 509.1h]
    BecomeBlocked {
        obj: ObjId,
    },
    RemoveFromCombat {
        obj: ObjId,
        /// What only it has blocked becomes unblocked.
        #[serde(default)]
        unblocks: bool,
    },
    /// It blocks that one no longer, but it is still a blocking creature, and that one stays
    /// blocked.
    StopsBlocking {
        blocker: ObjId,
        attacker: ObjId,
    },
    /// Another choice of what a creature is attacking. [CR 508.7]
    Reselect {
        obj: ObjId,
        target: Entity,
    },
    /// This is their companion, which everybody sees. [CR 103.2b]
    Companion {
        player: PlayerId,
        card: ObjId,
    },
    SpellCast {
        spell: ObjId,
    },
    /// They spent mana to cast a spell: how much this turn before that, and with it. [CR 700.14]
    Expend {
        player: PlayerId,
        before: u32,
        now: u32,
    },
}

/// What would destroy a permanent.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum DestroyedBy {
    /// Too much damage, or some from a source with deathtouch. [CR 704.5g, 704.5h, 302.4b]
    Damage,
    Effect,
    /// The effect says that it can't be regenerated.
    ForGood,
}

/// Simultaneous events on their way to being committed.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct EventsFrame {
    /// Those that replacement effects may still change, in order.
    pub(crate) items: Vec<Item>,
    /// What a player is being asked about them.
    pub(crate) asked: Option<Asked>,
    /// What happens directly after them. [CR 615.5]
    pub(crate) after: Vec<Aftermath>,
    /// What has to be done first, and the item that this is about. [CR 614.12a]
    pub(crate) first: Vec<Aftermath>,
    pub(crate) during: Option<usize>,
    /// The events once nothing changes them any more.
    events: Vec<Event>,
    /// Owners whose graveyard order is still to be settled. [CR 404.3]
    order: Option<Vec<PlayerId>>,
    /// Players who still order what enters under their control. [CR 613.7m]
    entering: Option<Vec<PlayerId>>,
    /// Permanents whose cards are still to be put in an order, with who does that.
    /// [CR 713.8a, 713.8b]
    apart: Option<Vec<(PlayerId, Vec<ObjId>)>>,
    /// Graveyard orders that include the cards of such permanents.
    arranged: Vec<Vec<ObjId>>,
    /// What could have gone to two zones at once, once that is settled. [CR 400.6]
    crossed: Vec<ObjId>,
}

impl EventsFrame {
    /// Whether this is one of those that something may still change.
    pub(crate) fn has(&self, e: &Event) -> bool {
        self.items.iter().any(|i| i.event == *e) || self.events.contains(e)
    }
    /// Events to which these replacement effects have already been applied.
    pub fn new(events: Vec<Event>, applied: &[Applied]) -> Self {
        let item = |event| Item::new(event, applied.to_vec());
        EventsFrame {
            items: events.into_iter().map(item).collect(),
            asked: None,
            after: vec![],
            first: vec![],
            during: None,
            events: vec![],
            order: None,
            entering: None,
            apart: None,
            arranged: vec![],
            crossed: vec![],
        }
    }
}

/// Where this event moves the object, if it does.
fn goes_to(e: &Event, obj: ObjId) -> Option<Zone> {
    match e {
        Event::Move(m) if m.obj == obj => Some(m.to),
        Event::Destroy { obj: o, .. } if *o == obj => Some(Zone::Graveyard),
        _ => None,
    }
}

impl Game {
    /// Queue simultaneous events. They have happened when the caller's frame is
    /// next stepped, and `self.committed` then holds what actually occurred.
    pub(crate) fn propose(&mut self, events: Vec<Event>) {
        // What a replacement effect does instead counts as the event it has changed.
        // [CR 614.5]
        let mut applied: Vec<Applied> = vec![];
        for f in &self.frames {
            if let Frame::Instead(by) = f {
                applied.extend(by.iter().cloned());
            }
        }
        self.frames.push(Frame::Events(EventsFrame::new(events, &applied)));
    }

    /// Something that goes to one zone, and to another by what happens instead of something else
    /// at the same time: its controller chooses which. Also both zones.
    /// [CR 400.6]
    fn crossing(&self, f: &EventsFrame) -> Option<(PlayerId, ObjId, [Zone; 2])> {
        f.after.iter().find_map(|a| {
            let (obj, to) = (a.scope.source, a.moves_source()?);
            let other = f.items.iter().find_map(|i| goes_to(&i.event, obj))?;
            let o = self.obj(obj);
            (other != to && !f.crossed.contains(&obj))
                .then(|| (o.controller.unwrap_or(o.owner), obj, [other, to]))
        })
    }

    /// Whether several different objects with continuous effects enter or become attached under
    /// this player's control at the same time, so that their order can matter. [CR 613.7m]
    fn order_matters(&self, events: &[Event], p: PlayerId) -> bool {
        if events.len() < 2 {
            return false;
        }
        let all = arriving_with_effects(self, events, p);
        all.iter().any(|(_, c)| c.abilities != all[0].1.abilities)
    }

    pub(crate) fn step_events(&mut self, mut f: EventsFrame) {
        if self.has_no_room(f.items.len()) {
            return;
        }
        if f.order.is_none() {
            if !self.settle_items(&mut f) {
                let first = std::mem::take(&mut f.first);
                self.frames.push(Frame::Events(f));
                if !first.is_empty() {
                    self.frames.push(Frame::Aftermath(first));
                }
                return;
            }
            while let Some((player, obj, zones)) = self.crossing(&f) {
                let Some(i) = self.take_choice() else {
                    self.frames.push(Frame::Events(f));
                    let options = zones.map(Choice::ToZone).to_vec();
                    let kind = Kind::Choose { options, reverses: None };
                    return self.ask_about(player, Reason::WhereTo, kind, Some(obj));
                };
                if i == 1 {
                    f.items.retain(|i| goes_to(&i.event, obj).is_none());
                }
                f.crossed.push(obj);
            }
            f.events = std::mem::take(&mut f.items).into_iter().map(|i| i.event).collect();
            let shared = |p: &PlayerId| to_graveyard(self, &f.events, *p).len() > 1;
            f.order = Some(if self.config.ask_graveyard_order {
                let mut v: Vec<_> = self.apnap().filter(shared).collect();
                v.reverse();
                v
            } else {
                vec![]
            });
        }
        if f.entering.is_none() {
            let mut v: Vec<_> = self
                .apnap()
                .filter(|p| self.config.ask_timestamp_order && self.order_matters(&f.events, *p))
                .collect();
            v.reverse();
            f.entering = Some(v);
        }
        if let Some(&p) = f.entering.as_ref().unwrap().last() {
            let all = arriving_with_effects(self, &f.events, p).into_iter();
            let together: Vec<_> = all.map(|(o, _)| o).collect();
            let Some(chosen) = self.take_objects() else {
                self.frames.push(Frame::Events(f));
                self.ask_order(p, Reason::TimestampOrder, &together);
                return;
            };
            f.entering.as_mut().unwrap().pop();
            sort_moves(&mut f.events, &chosen);
            self.frames.push(Frame::Events(f));
            return;
        }
        let order = f.order.as_mut().unwrap();
        if let Some(&owner) = order.last() {
            let together = to_graveyard(self, &f.events, owner);
            let Some(chosen) = self.take_objects() else {
                self.frames.push(Frame::Events(f));
                self.ask_order(owner, Reason::GraveyardOrder, &together);
                return;
            };
            order.pop();
            sort_moves(&mut f.events, &chosen);
            self.arrange_parts(&mut f.events, &chosen);
            if f.events.iter().any(|e| matches!(e, Event::Move(m) if !m.order.is_empty())) {
                f.arranged.push(chosen);
            }
            self.frames.push(Frame::Events(f));
            return;
        }
        if let Some((owner, obj, parts)) = self.who_keeps_stickers(&f.events) {
            let Some(chosen) = self.take_objects() else {
                self.frames.push(Frame::Events(f));
                let from = parts.into_iter().map(Entity::Object).collect();
                let kind = Kind::Select { from, min: 1, max: 1, ordered: false };
                return self.ask(owner, Reason::KeepStickers, kind);
            };
            for e in &mut f.events {
                if let Event::Move(m) = e
                    && m.obj == obj
                {
                    m.stickers_to = Some(chosen[0]);
                }
            }
            self.frames.push(Frame::Events(f));
            return;
        }
        let apart = f.apart.get_or_insert_with(|| self.to_arrange(&f.events));
        if let Some((by, parts)) = apart.last().cloned() {
            let Some(chosen) = self.take_objects() else {
                self.frames.push(Frame::Events(f));
                self.ask_order(by, Reason::PartsOrder, &parts);
                return;
            };
            apart.pop();
            self.arrange_parts(&mut f.events, &chosen);
            self.frames.push(Frame::Events(f));
            return;
        }
        // What enters has to be there to have counters.
        let count = |e: &Event| matches!(e, Event::PutCounters { .. });
        // None at all, if they were replaced. [CR 614.6]
        f.events.retain(|e| !matches!(e, Event::PutCounters { count: 0, .. }));
        f.events.sort_by_key(count);
        self.commit(f.events);
        for chosen in &f.arranged {
            self.interleave(chosen);
        }
        // What is put into a library by its position stays there if the library is shuffled
        // because of something else that moves at the same time. [CR 701.24g]
        if f.after.iter().any(Aftermath::shuffles) {
            let placed = |bottom| -> Vec<Entity> {
                let moves = self.committed.iter().filter_map(|e| match e {
                    Event::Move(m) => Some(m),
                    _ => None,
                });
                moves
                    .filter(|m| {
                        m.to == Zone::Library && m.bottom == bottom && (bottom || !m.random)
                    })
                    .flat_map(|m| m.all_new().map(Entity::Object))
                    .collect()
            };
            let (top, bottom) = (placed(false), placed(true));
            for a in &mut f.after {
                a.scope.slots.insert(PLACED_ON_TOP.into(), top.clone());
                a.scope.slots.insert(PLACED_AT_BOTTOM.into(), bottom.clone());
            }
        }
        self.begin_aftermath(f.after);
        let mut back = self.take_returning();
        back.extend(self.turning_specially());
        if !back.is_empty() {
            // Whoever proposed these events still has to see them.
            self.frames.push(Frame::Committed(self.committed.clone()));
            self.propose(back);
        }
    }

    /// Moves back of what was exiled until something left that has now left. They are
    /// simultaneous and happen at once. [CR 610.3, 610.3c, 610.3d]
    pub(crate) fn take_returning(&mut self) -> Vec<Event> {
        // Phasing out isn't leaving. [CR 702.26d]
        let there = |g: &Game, o| g.is_permanent(o);
        let all = std::mem::take(&mut self.returns);
        let crowned = |r: &Return| {
            let is = |e: &Event| {
                matches!(e, Event::Take { player, title: Title::Monarch }
                    if r.crowned.contains(player))
            };
            self.committed.iter().any(is)
        };
        let (stay, done): (Vec<_>, _) = all
            .into_iter()
            .partition(|r| if r.crowned.is_empty() { there(self, r.host) } else { !crowned(r) });
        self.returns = stay;
        let mut out = vec![];
        // Not one that has phased in since, even if it is phased out again. [CR 610.4a, 610.4d]
        for r in &done {
            let waits = |(o, since): &&(ObjId, u64)| {
                let o = self.object(*o).filter(|o| o.departed.is_none());
                o.and_then(|o| o.phased.as_ref()).is_some_and(|p| p.timestamp == *since)
            };
            let all: Vec<_> = r.phased.iter().filter(waits).map(|(o, _)| *o).collect();
            out.extend(self.phasing_in(&all, r.tapped));
        }
        for r in done {
            let back = r.objects.iter().filter_map(|(o, to)| Some((self.present(*o)?, *to)));
            for (o, to) in back {
                let m = Move::new(o.id, to, MoveCause::Effect);
                out.push(Event::Move(if to == Zone::Battlefield {
                    m.controlled(o.owner)
                } else {
                    m
                }));
            }
        }
        out
    }

    /// Find out what an Aura entering the battlefield enchants, and who protects a battle.
    /// [CR 303.4f, 303.4g, 303.4h, 303.4i]
    pub(crate) fn settle_host(&mut self, e: &mut Event) -> Settled {
        if !self.settle_join(e) {
            return Settled::Asked;
        }
        if let Event::CreateToken { token, by, attached, entry, .. } = e {
            let by = entry.as_ref().and_then(|x| x.under).unwrap_or(*by);
            let token = entry.as_ref().map_or_else(|| token.clone(), |x| self.chars_arc(x.id));
            let as_new = entry.as_ref().map(|x| x.id);
            let host = *attached;
            if host.is_some_and(|h| self.could_attach(&token, as_new, h, by)) {
                return Settled::Yes;
            } else if !token.is_aura() {
                *attached = None; // [CR 301.5e, 303.4h]
                return Settled::Yes;
            }
            let from = if host.is_some() { vec![] } else { self.hosts_of(&token, as_new, by) };
            if from.is_empty() {
                return Settled::Impossible;
            } else if let Some(v) = self.take_entities() {
                *attached = Some(v[0]);
                return Settled::Yes;
            }
            let kind = Kind::Select { from, min: 1, max: 1, ordered: false };
            self.ask_about(by, Reason::Enchant, kind, None);
            return Settled::Asked;
        }
        let Event::Move(m) = e else { return Settled::Yes };
        if m.to != Zone::Battlefield || self.present(m.obj).is_none() {
            return Settled::Yes;
        }
        let (obj, controller) = (m.obj, m.controller.expect("it will have one"));
        let new = m.entry.as_ref().map_or(obj, |x| x.id);
        let is = self.chars_arc(new);
        // Its controller chooses its protector. [CR 310.9a, 310.12a]
        if m.protector.is_none() && is.is(CardType::Battle) {
            let from = self.protectors(&is, controller);
            if let [one] = from[..] {
                m.protector = Some(one);
            } else if let Some(v) = self.take_entities() {
                m.protector = v[0].player();
            } else if !from.is_empty() {
                let from = from.into_iter().map(Entity::Player).collect();
                let kind = Kind::Select { from, min: 1, max: 1, ordered: false };
                self.ask_about(controller, Reason::Protector, kind, Some(obj));
                return Settled::Asked;
            }
        }
        // Others enter unattached if they can't be attached to it. [CR 301.5b, 301.5e]
        let can = |host| self.could_attach(&is, Some(new), host, controller);
        if !is.is_aura() {
            m.attached = m.attached.filter(|host| can(*host));
            return Settled::Yes;
        }
        if m.attached.is_some_and(can) {
            return Settled::Yes;
        }
        let from = match m.attached {
            Some(_) => vec![],
            None => {
                let mut all = self.hosts_of(&is, Some(new), controller);
                let s = Scope::new(new, controller);
                let onto = m.onto.as_deref();
                all.retain(|e| onto.is_none_or(|what| self.has_qualities(*e, what, &s)));
                all
            }
        };
        if from.is_empty() {
            // It stays where it is, except on the stack. [CR 303.4g, 303.4i]
            if self.obj(obj).zone != Zone::Stack {
                return Settled::Impossible;
            }
            *e = simple_move(obj, Zone::Graveyard, MoveCause::Done);
            Settled::Changed
        } else if let Some(v) = self.take_entities() {
            m.attached = Some(v[0]);
            Settled::Yes
        } else {
            let kind = Kind::Select { from, min: 1, max: 1, ordered: false };
            self.ask_about(controller, Reason::Enchant, kind, Some(obj));
            Settled::Asked
        }
    }
    /// What an Aura that `you` control could enchant. [CR 303.4d, 303.4f]
    fn hosts_of(&self, c: &Chars, aura: Option<ObjId>, you: PlayerId) -> Vec<Entity> {
        let all = self.find(&c.enchants(), &Scope::new(aura.unwrap_or(ObjId(0)), you));
        all.into_iter().filter(|e| self.could_attach(c, aura, *e, you)).collect()
    }
    /// Whether an object of `you` can be attached to this: an Aura to what it can enchant,
    /// an Equipment to a creature, a Fortification to a land, and nothing else to anything.
    // An Equipment that is a creature can't, unless it has reconfigure.
    // [CR 303.4c, 303.4d, 702.5a, 702.5d, 301.5, 301.5c, 301.6, 704.5p]
    pub(crate) fn can_attach(&self, obj: ObjId, host: Entity, you: PlayerId) -> bool {
        self.could_attach(self.chars(obj), Some(obj), host, you)
    }
    /// Whether this Aura could enchant that, as it is or as it last was. [CR 303.4, 608.2h]
    pub(crate) fn could_enchant(&self, aura: ObjId, host: Entity, you: PlayerId) -> bool {
        let gone = host.object().is_some_and(|o| self.present(o).is_none());
        self.can_attach(aura, host, you)
            || gone
                && self.has_qualities(host, &self.chars(aura).enchants(), &Scope::new(aura, you))
                && !self.shakes_off(host, aura)
    }
    fn is_no_creature(&self, obj: ObjId) -> Vec<Event> {
        let does = Modify::LoseCardTypes(vec![CardType::Creature]);
        let attached = Condition::Is(Ref::This, vec![Filter::AttachedTo(vec![])]);
        self.lasting_while(obj, does, attached, self.own_scope(obj))
    }
    /// The same if it has entered the battlefield attached to a creature. [CR 702.151b]
    fn no_creature_while_attached(&self, obj: ObjId) -> Vec<Event> {
        let host = self.present(obj).and_then(|o| o.attached?.object());
        let creature = host.is_some_and(|o| self.chars(o).is(CardType::Creature));
        if creature && self.chars(obj).with(Keyword::Reconfigure) {
            self.is_no_creature(obj)
        } else {
            vec![]
        }
    }
    /// The same for something with these characteristics, such as a token to be created.
    fn could_attach(&self, c: &Chars, obj: Option<ObjId>, host: Entity, you: PlayerId) -> bool {
        if c.is(CardType::Creature) && !c.with(Keyword::Reconfigure)
            || c.is(CardType::Battle) // [CR 310.10]
            || host.object() == obj && obj.is_some()
        {
            return false;
        }
        let scope = Scope::new(obj.unwrap_or(ObjId(0)), you);
        let on = |t| self.matches(host, &[Filter::Type(t)], &scope);
        if obj.is_some_and(|o| self.shakes_off(host, o)) {
            false
        } else if c.is_aura() {
            self.matches(host, &c.enchants(), &scope)
        } else {
            let is = |name| c.is_a(name);
            is("Equipment") && on(CardType::Creature) || is("Fortification") && on(CardType::Land)
        }
    }

    /// Whether protection or the like keeps this from being attached to `host`.
    /// [CR 702.16c, 702.16d, 702.16n]
    fn shakes_off(&self, host: Entity, obj: ObjId) -> bool {
        let there = self.obj(obj).attached == Some(host);
        self.cants().any(|(s, c)| {
            matches!(c, Cant::BeAttached { what, to, spares }
                if self.has_qualities(host, to, &s)
                    && self.has_qualities(obj.into(), what, &s)
                    && !(there && self.has_qualities(obj.into(), spares, &s)))
        })
    }
    /// The sum of the numbers of its toxic abilities. [CR 702.164b]
    pub(crate) fn total_toxic(&self, id: ObjId) -> u32 {
        let c = self.chars(id);
        let each = c.abilities.iter().enumerate().filter_map(|(i, a)| match a {
            Ability::Named(a) if a.word == Keyword::Toxic => {
                let scope = self.own_scope(id).given(c.ability_id(i));
                a.n.as_ref().map(|n| self.count(n, &scope) as u32)
            }
            _ => None,
        });
        each.sum()
    }

    /// The events that an event contains, and whether it is still one itself.
    pub(crate) fn lower(&self, e: &Event) -> (bool, Vec<Event>) {
        match e {
            // Other moves from a library to a hand aren't draws. [CR 121.5]
            Event::Draw { player } => match self.next_draw(*player) {
                Some(obj) => (true, vec![simple_move(obj, Zone::Hand, MoveCause::Draw)]),
                None => (false, vec![Event::DrawFromEmpty { player: *player }]),
            },
            Event::Mill { player, count } => (true, self.mill(*player, *count as usize)),
            // It stops being a creature, even if it loses reconfigure after that. [CR 702.151b]
            Event::Attach { obj, to, .. }
                if self.chars(*obj).with(Keyword::Reconfigure)
                    && to.object().is_some_and(|o| self.chars(o).is(CardType::Creature)) =>
            {
                (true, self.is_no_creature(*obj))
            }
            // [CR 701.8a, 701.8b, 701.8c]
            Event::Destroy { obj, by } => {
                // What destroys it is resolving, unless it is a state-based action.
                let by = self.resolving.filter(|_| *by != DestroyedBy::Damage);
                let caused_by = by.and_then(|o| self.present(o)?.controller);
                let m = Move::new(*obj, Zone::Graveyard, MoveCause::Destroy);
                (true, vec![Event::Move(Move { caused_by, ..m })])
            }
            // [CR 701.7a]
            Event::CreateTokens { token, count, by, tapped, attached, joins, counters, more } => {
                let one = |token: &Arc<Chars>| Event::CreateToken {
                    token: token.clone(),
                    by: *by,
                    tapped: *tapped,
                    attached: *attached,
                    joins: *joins,
                    counters: counters.clone(),
                    became: None,
                    entry: None,
                };
                let mut all = vec![one(token); *count as usize];
                all.extend(more.iter().flat_map(|(t, n)| vec![one(t); *n as usize]));
                (false, all)
            }
            // Destroying is left to state-based actions. [CR 120.5]
            // [CR 119.2, 120.3a, 120.3e, 120.8]
            Event::Damage { amount: 0, .. } => (false, vec![]),
            // [CR 120.3f, 120.3g]
            // With last-known information about the source, wherever it is.
            // [CR 702.2d, 702.2e, 702.15c, 702.15d]
            // [CR 702.80b, 702.80c, 702.90d, 702.90e]
            Event::Damage { source, target, amount, combat, .. } => {
                let (source, amount, combat) = (*source, *amount, *combat);
                let by = self.chars(source);
                let you = self.obj(source).controller.unwrap_or(self.obj(source).owner);
                let counters = |on, kind, count| Event::PutCounters {
                    on,
                    kind,
                    count,
                    by: you,
                    effect: !combat,
                    had: 0,
                };
                let mut results = vec![];
                // [CR 120.3f, 702.15b, 702.15f]
                let has = |k| by.has(k) || self.damages_as_though(source, *target, k);
                if has(Keyword::Lifelink) {
                    let lifelink = Some(source);
                    results.push(Event::GainLife { player: you, amount, lifelink });
                }
                let obj = match *target {
                    Entity::Object(obj) => obj,
                    Entity::Player(player) => {
                        // [CR 120.3b, 702.90b, 702.90f]
                        results.push(if has(Keyword::Infect) {
                            counters(*target, POISON.clone(), amount)
                        } else {
                            Event::LoseLife {
                                player,
                                amount,
                                damage: true,
                                paid: false,
                                radiation: false,
                            }
                        });
                        // [CR 120.3g, 702.164b, 702.164c]
                        let toxic = self.total_toxic(source);
                        if combat && toxic > 0 && by.is(CardType::Creature) {
                            results.push(counters(*target, POISON.clone(), toxic));
                        }
                        return (true, results);
                    }
                };
                // [CR 120.1a, 120.3c, 306.8]
                let is = |t| self.present(obj).is_some() && self.chars(obj).is(t);
                if is(CardType::Creature) {
                    let deathtouch = has(Keyword::Deathtouch);
                    // [CR 120.3d, 120.3e, 702.80a, 702.80d, 702.90c]
                    let withers = has(Keyword::Wither) || has(Keyword::Infect);
                    if withers {
                        results.push(counters(*target, CounterKind::new("-1/-1"), amount));
                    }
                    let amount = if withers { 0 } else { amount };
                    results.push(Event::MarkDamage { obj, source, amount, deathtouch });
                }
                if is(CardType::Planeswalker) {
                    let (from, kind) = (Entity::Object(obj), LOYALTY.clone());
                    results.push(Event::RemoveCounters { from, kind, count: amount, by: None });
                }
                // [CR 120.3h, 310.6]
                if is(CardType::Battle) {
                    let (from, kind) = (Entity::Object(obj), DEFENSE.clone());
                    results.push(Event::RemoveCounters { from, kind, count: amount, by: None });
                }
                let any =
                    is(CardType::Creature) || is(CardType::Planeswalker) || is(CardType::Battle);
                if any { (true, results) } else { (false, vec![]) }
            }
            // [CR 122.6, 122.6a, 614.1c]
            Event::Move(Move { entry: Some(x), .. })
            | Event::CreateToken { entry: Some(x), .. } => (true, self.entering_counters(x)),
            Event::Counter { obj, .. } if matches!(self.obj(*obj).kind, ObjKind::Ability(_)) => {
                (true, vec![Event::Cease { obj: *obj, resolved: false }])
            }
            // Nothing that was paid comes back. [CR 701.6b]
            // Its own effect has replaced this before any other one can. [CR 616.1a]
            Event::Counter { instead: Some(to), .. } => (true, vec![Event::Move((**to).clone())]),
            Event::Counter { obj, .. } => {
                (true, vec![simple_move(*obj, Zone::Graveyard, MoveCause::Countered)])
            }
            _ => (true, vec![]),
        }
    }

    /// Whether this event is that something enters the battlefield. [CR 603.6]
    pub(crate) fn enters(&self, e: &Event) -> bool {
        match e {
            Event::Move(m) => {
                // A token that has left can't come back. [CR 111.8]
                m.to == Zone::Battlefield
                    && self
                        .present(m.obj)
                        .is_some_and(|o| o.zone != m.to && !matches!(o.kind, ObjKind::Token(_)))
            }
            Event::CreateToken { .. } => true,
            _ => false,
        }
    }
    /// Give what enters its id, and work out what it would be there. [CR 614.12]
    pub(crate) fn expect(&mut self, e: &mut Event) {
        let with = match e {
            Event::Move(m) => m.counters.clone(),
            Event::CreateToken { counters, .. } => counters.clone(),
            _ => Counters::new(),
        };
        let (became, entry) = match e {
            Event::Move(m) => (&mut m.became, &mut m.entry),
            Event::CreateToken { became, entry, .. } => (became, entry),
            _ => return,
        };
        if entry.is_none() {
            let id = became.unwrap_or_else(|| self.new_id());
            *became = Some(id);
            *entry = Some(Box::new(Entry {
                id,
                copy: None,
                lasts: None,
                counters: with,
                with_copy: Counters::new(),
                then: None,
                under: None,
                prepared: false,
            }));
        }
        let entry = entry.clone().expect("it has one now");
        // Let it enter alone, in a game of its own.
        let log = std::mem::take(&mut self.log);
        let mut g = self.clone();
        self.log = log;
        g.apply(&mut e.clone());
        for (kind, n) in entry.counters.iter().chain(&entry.with_copy) {
            let o = g.objects.get_mut(entry.id);
            add_capped(o.counters.entry(kind.clone()).or_default(), *n);
        }
        g.apply_layers();
        let chars = g.chars_arc(entry.id);
        let o = g.objects.get(entry.id).expect("it has entered").clone();
        self.objects.insert(Object {
            departed: Some(Departed {
                chars,
                became: None,
                also: vec![],
                followed: false,
                modified: false,
                had: vec![],
            }),
            ..o
        });
    }
    /// The counters that something enters with. Those that say how much loyalty or defense it
    /// has come from abilities it always has. [CR 122.6, 122.6a, 306.5b, 310.4b]
    fn entering_counters(&self, x: &Entry) -> Vec<Event> {
        let (o, mut all) = (self.obj(x.id), x.counters.clone());
        let own = self.base_chars(o);
        let mut add =
            |kind: &CounterKind, n: u32| add_capped(all.entry(kind.clone()).or_default(), n);
        x.with_copy.iter().for_each(|(kind, n)| add(kind, *n));
        let starting = [
            (CardType::Planeswalker, &*LOYALTY, own.loyalty),
            (CardType::Battle, &*DEFENSE, own.defense),
        ];
        for (t, kind, n) in starting {
            if let (true, Some(n @ 1..)) = (own.is(t), n) {
                add(kind, n as u32);
            }
        }
        // [CR 715.3a]
        let c = self.chars(x.id);
        if c.is_a("Saga") && !c.with(Keyword::ReadAhead) {
            add(&LORE, 1);
        }
        let by = o.controller.unwrap_or(o.owner);
        let one = |(kind, count)| {
            let on = Entity::Object(x.id);
            Event::PutCounters { on, kind, count, by, effect: true, had: 0 }
        };
        all.into_iter().filter(|(_, n)| *n > 0).map(one).collect()
    }
    /// What it is a copy of from the start. [CR 707.5]
    fn begin_as(&mut self, x: Option<Box<Entry>>) {
        if let Some(x) = x.as_ref().filter(|x| x.prepared) {
            self.objects.get_mut(x.id).prepared = Some(None);
        }
        let Some(copy) = x.as_ref().and_then(|x| x.copy.clone()) else { return };
        let x = x.expect("it has a copy");
        self.become_copy(x.id, (*copy).clone(), x.lasts.unwrap_or(Lasts::Forever));
    }
    /// It has these copiable values, since when they say. [CR 613.2a, 707.2b]
    fn become_copy(&mut self, id: ObjId, copy: Chars, lasts: Lasts) {
        let scope = self.own_scope(id);
        self.lasting.push(Lasting {
            timestamp: copy.since,
            scope,
            on: vec![id],
            does: vec![],
            rules: vec![],
            next: None,
            becomes: Some(Arc::new(copy)),
            lasts,
            marker: 0,
            end: None,
            end_by: None,
            knows: Slots::new(),
        });
    }
    /// Whether an object is remembered as what damage was dealt to, for as long as its source is
    /// there. Nothing asks about creatures.
    fn is_remembered(&self, e: Entity) -> bool {
        e.object().is_none_or(|o| self.chars(o).is(CardType::Planeswalker))
    }
    /// Whether there is anything to note about the source of this damage.
    fn is_news(&self, source: ObjId, target: Entity, combat: bool) -> bool {
        self.object(source).is_some_and(|o| {
            !o.harmed
                || combat && !o.fought
                || !o.has_hurt.contains(&target) && self.is_remembered(target)
        })
    }
    /// What is linked to the abilities of something that has yet to enter.
    fn links_of(&self, id: ObjId) -> std::collections::BTreeMap<u64, Links> {
        self.objects.get(id).map(|o| o.linked.clone()).unwrap_or_default()
    }

    /// Carry out a batch. Nothing else modifies the state of the game proper.
    pub(crate) fn commit(&mut self, events: Vec<Event>) {
        self.carry_out_batch(events, false);
    }
    /// Events that happened before the game went back, and still have.
    /// Abilities trigger again, except mana abilities, whose effects are repeated
    /// by themselves. [CR 734.1]
    pub(crate) fn commit_again(&mut self, events: Vec<Event>) {
        self.carry_out_batch(events, true);
    }
    fn carry_out_batch(&mut self, mut events: Vec<Event>, again: bool) {
        self.clock += 1;
        self.turn.falling = Default::default();
        let before = self.before_events();
        // Whoever would both win and lose loses. [CR 104.3f]
        events.sort_by_key(|e| matches!(e, Event::WinGame { .. }));
        events.extend(self.excess(&events));
        self.sort_arrivals(&mut events);
        let leaving = self.leaving(&events);
        for e in &mut events {
            self.apply(e);
        }
        // Whatever else happened to them at the same time isn't known of them. [CR 608.2h, 704.8]
        for (id, last, modified, had) in leaving {
            let o = self.objects.get_mut(id);
            let Object { counters, stamps, attached, tapped, .. } = last;
            (o.counters, o.stamps, o.attached, o.tapped) = (counters, stamps, attached, tapped);
            if let Some(d) = &mut o.departed {
                (d.modified, d.had) = (modified, had);
            }
        }
        // What moved together arrived together. [CR 406.4]
        for e in &events {
            if let Event::Move(Move { became: Some(id), .. }) = e
                && self.objects.get(*id).is_some()
            {
                self.objects.get_mut(*id).arrived = self.clock;
            }
        }
        self.note_exiled(&events);
        let known = events.len();
        self.begin_past(&events);
        // Before anything can trigger from what has entered. [CR 603.6b]
        let changed = self.refresh();
        events.extend(changed);
        if self.end_until(&events) {
            let changed = self.refresh();
            events.extend(changed);
        }
        let entered = events.iter().filter_map(|e| match e {
            Event::Move(Move { became, attached: Some(_), .. })
            | Event::CreateToken { became, attached: Some(_), .. } => *became,
            _ => None,
        });
        let entered: Vec<_> = entered.flat_map(|o| self.no_creature_while_attached(o)).collect();
        if !entered.is_empty() {
            for mut e in entered {
                self.apply(&mut e);
                events.push(e);
            }
            let changed = self.refresh();
            events.extend(changed);
        }
        // What applies to cards in exile applies to these copies, too. [CR 613.1]
        if self.copy_prepare_spells(&events) {
            let changed = self.refresh();
            events.extend(changed);
        }
        // Before anything is checked for having triggered. [CR 702.131d, 702.195c]
        // One thing can lead to another: it becomes night, and then something is turned.
        loop {
            let mut got = self.due();
            got.extend(self.day_and_night());
            if got.is_empty() {
                break;
            }
            for mut e in got {
                self.apply(&mut e);
                events.push(e);
            }
            let changed = self.refresh();
            events.extend(changed);
        }
        for e in &events {
            if let Event::Move(Move {
                to: Zone::Stack,
                cause: MoveCause::Cast,
                became: Some(id),
                ..
            }) = e
            {
                let by = self.obj(*id).controller.expect("on the stack");
                self.begin_with(*id, by);
            }
        }
        self.settle_past(&events, known);
        self.notice_triggers(&events, &before, again);
        if !again {
            self.note_mana_events(&events);
        }
        self.record(&events);
        if self.config.record_log && !events.is_empty() {
            self.log.push(LogEntry::Events(events.clone()));
        }
        self.committed = events;
        self.show_what_is_open();
        self.check_game_over();
        if self.result.is_some() {
            self.show_face_down();
        }
    }

    /// What players get because something is so at any time. [CR 702.131b, 702.195a]
    fn due(&self) -> Vec<Event> {
        let mut out = vec![];
        for &o in &self.battlefield {
            for a in &self.chars(o).abilities {
                let Ability::AnyTime { only_if, get } = a else { continue };
                let player = self.obj(o).controller.expect("it is a permanent");
                if !self.player(player).designations.contains(*get)
                    && self.holds(only_if, &Scope::new(o, player))
                {
                    out.push(Event::Get { player, what: *get });
                }
            }
        }
        out.extend(self.sectors_over());
        out
    }
    /// Work out the characteristics of everything again, before anything sees what has
    /// happened. [CR 611.3c, 613.5]
    fn refresh(&mut self) -> Vec<Event> {
        let mut changed = vec![];
        loop {
            let fighting = self.turn.fighting();
            changed.extend(self.refresh_once());
            // What has left combat because of that, or attacks nobody any more, can matter to them
            // again. It never comes back this way, so this ends. [CR 506.4, 506.4c, 611.3a]
            if self.turn.fighting() == fighting {
                return changed;
            }
        }
    }
    fn refresh_once(&mut self) -> Vec<Event> {
        let objects = &self.objects;
        let there = |o: &ObjId| objects.get(*o).is_some_and(|o| o.departed.is_none());
        let delayed = &self.delayed;
        let of_delayed = |e: &Lasting| delayed.iter().any(|d| d.with == Some(e.timestamp));
        // What changes the rules goes on, unless it is about a spell. [CR 611.2c]
        self.lasting.retain(|e| {
            let of_rules = || e.next.is_some() || !e.rules.is_empty() || of_delayed(e);
            e.on.iter().any(there) || e.on.is_empty() && of_rules()
        });
        let of = |o: &Object| (o.id, o.controller);
        let before: Vec<_> = self.battlefield.iter().map(|o| of(self.obj(*o))).collect();
        self.apply_layers();
        // Effects whose duration is over don't begin again, and pairs that have come apart
        // don't come together again. [CR 611.2b, 702.26f, 702.95e]
        loop {
            let over: Vec<_> = self.lasting.iter().map(|e| self.is_over(e)).collect();
            if !over.contains(&true) && !self.part_pairs() {
                break;
            }
            let mut over = over.into_iter();
            self.lasting.retain(|_| over.next() == Some(false));
            self.apply_layers();
        }
        let mut changed = vec![];
        for (id, controller) in before {
            if self.obj(id).controller != controller {
                changed.extend(controller.map(|from| Event::ControlChanged { obj: id, from }));
                let o = self.objects.get_mut(id);
                o.controlled_since = self.clock;
                o.known_by = o.controller.map_or(o.known_by, |p| o.known_by.and(p)); // [CR 708.5]
                self.remove_from_combat(id); // [CR 506.4]
            }
        }
        self.leave_combat();
        changed
    }
    /// Whether creatures became unpaired. [CR 702.95a, 702.95e]
    fn part_pairs(&mut self) -> bool {
        let all = self.battlefield.iter().chain(&self.phased_out);
        let pairs = all.filter_map(|o| Some((*o, self.obj(*o).paired?)));
        let apart: Vec<_> = pairs.filter(|(a, b)| !self.can_be_paired(*a, *b)).collect();
        for (a, _) in &apart {
            self.objects.get_mut(*a).paired = None;
        }
        !apart.is_empty()
    }
    /// Whether both are creatures on the battlefield under the same player's control.
    pub(crate) fn can_be_paired(&self, a: ObjId, b: ObjId) -> bool {
        let is_there = |o| {
            let there = self.present(o).is_some_and(|o| o.zone == Zone::Battlefield);
            there && self.chars(o).is(CardType::Creature)
        };
        a != b && is_there(a) && is_there(b) && self.obj(a).controller == self.obj(b).controller
    }
    /// What isn't of the right type any more is removed from combat, as far as that type
    /// is what kept it there. [CR 506.4, 506.4d, 506.4e]
    fn leave_combat(&mut self) {
        if self.turn.attackers.is_empty() {
            return;
        }
        let mut fight = std::mem::take(&mut self.turn.attackers);
        fight.retain(|a| self.can_join(a.obj));
        for a in &mut fight {
            a.blockers.retain(|b| self.can_join(*b));
            // Somebody else may defend it now.
            a.target.take_if(|t| self.defended_by(*t) != Some(a.defender));
        }
        self.turn.attackers = fight;
        let mut blockers = std::mem::take(&mut self.turn.blockers);
        blockers.retain(|b| self.can_join(*b));
        self.turn.blockers = blockers;
    }

    /// That an ability of this has been activated, be it a mana ability or not. [CR 700.10]
    pub(crate) fn note_activation(&mut self, by: PlayerId, source: ObjId) {
        self.turn.sources.push(source);
        self.turn.activations.push((by, source));
    }

    fn counters_mut(&mut self, on: Entity) -> &mut Counters {
        match on {
            Entity::Player(p) => &mut self.players[p.index()].counters,
            Entity::Object(o) => &mut self.objects.get_mut(o).counters,
        }
    }

    /// Objects that get a timestamp together get them in APNAP order. Their controllers
    /// have already put their own in order. [CR 613.7m]
    fn sort_arrivals(&self, events: &mut [Event]) {
        let seat = |e: &Event| {
            let p = arrival(self, e)?.1;
            self.apnap().position(|q| q == p)
        };
        let seats: Vec<_> = events.iter().filter_map(seat).collect();
        if seats.is_sorted() {
            return;
        }
        let mut sorted: Vec<Event> = events.iter().filter(|e| seat(e).is_some()).cloned().collect();
        sorted.sort_by_key(seat);
        let mut sorted = sorted.into_iter();
        for e in events.iter_mut().filter(|e| seat(e).is_some()) {
            *e = sorted.next().unwrap();
        }
    }

    /// The object leaves its zone and doesn't become anything else.
    pub(crate) fn ceases(&mut self, obj: ObjId) {
        let (chars, o) = (self.chars_arc(obj), self.obj(obj));
        let (zone, owner) = (o.zone, o.owner);
        self.zone_mut(zone, owner).retain(|x| *x != obj);
        self.off_other_stacks(obj);
        self.objects.get_mut(obj).departed = Some(Departed {
            chars,
            became: None,
            also: vec![],
            followed: false,
            modified: false,
            had: vec![],
        });
    }
    fn apply(&mut self, e: &mut Event) {
        // No two timestamps are the same. [CR 613.7, 613.7m]
        self.clock += 1;
        let now = self.clock;
        match e {
            Event::TurnBegins { player, skips, extra, with, rules } => {
                self.delayed.append(with);
                let marker = self.marker();
                let begin = |e: Lasting| Lasting { timestamp: now, marker, ..e };
                self.lasting.extend(std::mem::take(rules).into_iter().map(begin));
                self.remember_dawn();
                self.record_turn(*player);
                // Forget last-known information that nothing can refer to.
                let keep = self.remembered();
                let needed = self.needed_in_other_turns();
                self.objects.retain(|o| {
                    let id = o.id;
                    let kept = id == Object::RULES || keep.contains(&id) || needed(id);
                    o.departed.is_none() || kept
                });
                let used: Vec<_> =
                    self.objects.iter().filter(|o| !o.used.is_empty()).map(|o| o.id).collect();
                for o in used {
                    self.objects.aside(o).used.clear();
                }
                let earlier = self.turn.number > 0;
                self.turn.number = self.last_number() + 1;
                self.stir = Default::default();
                let cast = std::mem::take(&mut self.turn.cast);
                self.turn.active_before = earlier.then_some(self.turn.active);
                self.turn.cast_before = cast.into_iter().map(|(by, _)| by).collect();
                self.turn.last_colors = ColorSet::default();
                self.turn.buried = 0;
                self.turn.sources.clear();
                self.turn.activations.clear();
                self.turn.used.clear();
                self.turn.done_once.clear();
                self.turn.left.clear();
                self.turn.cast_for.clear();
                self.turn.hits.clear();
                self.turn.last_blocks.clear();
                self.turn.fell_attacking.clear();
                self.turn.fell_blocking.clear();
                self.turn.fell_alone.clear();
                self.turn.falling = Default::default();
                self.turn.past_before = std::mem::take(&mut self.turn.past);
                if earlier {
                    let (whose, past) = (self.turn.active, self.turn.past_before.clone());
                    self.turn.past_of.push((whose, past));
                    // As far back as the last turn of any player who is still there.
                    let all: Vec<_> = self.apnap().collect();
                    // A team that shares its turns has those of its primary player. [CR 805.2, 805.4]
                    let last = |p: &PlayerId| {
                        let whose = self.primary(*p);
                        self.turn.past_of.iter().rposition(|x| x.0 == whose)
                    };
                    let from = all.iter().map(|p| last(p).unwrap_or(0)).min().unwrap_or(0);
                    self.turn.past_of.drain(..from);
                }
                self.turn.discarded.clear();
                self.turn.worked.clear();
                self.turn.visited.clear();
                self.turn.done.clear();
                self.turn.resolutions.clear();
                self.turn.titles_before.clone_from(&self.titles);
                self.turn.activated.clear();
                self.turn.defenders.clear();
                self.turn.defending = None;
                self.turn.attacked.clear();
                self.turn.begun.clear();
                self.turn.ignored.clear();
                self.take_control(*player);
                let planar = self.planar_controller();
                self.turn.active = *player;
                self.hand_over_planes(planar, self.planar_controller());
                let team = self.active_players();
                self.settle_ranges();
                self.turn.entered = None;
                self.turn.queue = Step::Untap.plan();
                self.skip_first_draw();
                // [CR 500.4]
                let begins = |p: &PlayerId| Lasts::NextTurnOf(*p);
                self.lasting.retain(|e| !team.iter().map(begins).any(|x| x == e.lasts));
                for p in &team {
                    self.players[p.index()].turn_began = now;
                    self.players[p.index()].turns += 1;
                    self.players[p.index()].extra_turns += u32::from(*extra);
                }
                for p in &mut self.players {
                    p.lands_played = 0;
                    p.planar_rolls = 0;
                    p.drawn = 0;
                    p.would_draw = None;
                    p.hurt = 0;
                    p.life_lost = 0;
                    p.discarded = false;
                    p.flipped = false;
                    (p.expended, p.descended, p.dilemmas) = (0, 0, 0);
                }
                let marker = self.marker();
                for step in skips {
                    let source = self.battlefield.first().copied().unwrap_or(ObjId(0));
                    self.lasting.push(Lasting {
                        timestamp: now,
                        scope: Scope::new(source, *player),
                        on: vec![],
                        does: vec![],
                        rules: vec![Ability::Replace(skip(*step))],
                        next: None,
                        becomes: None,
                        lasts: Lasts::ThisTurn,
                        marker,
                        end: None,
                        end_by: None,
                        knows: Slots::new(),
                    });
                }
            }
            Event::PhaseBegins { phase, .. } => self.turn.entered = Some(*phase),
            Event::StepBegins { step, phase } => {
                let team = self.active_players();
                if *step == Step::Upkeep {
                    for p in &team {
                        let p = &mut self.players[p.index()];
                        p.last_upkeep_began = std::mem::replace(&mut p.upkeep_began, self.clock);
                    }
                }
                if *step == Step::BeginCombat {
                    for p in &team {
                        let p = &mut self.players[p.index()];
                        p.attacks_before = std::mem::take(&mut p.attacks);
                    }
                }
                if self.turn.step == Step::Untap {
                    let objects = &self.objects;
                    let whose = |o: ObjId| {
                        let here = |o: &&Object| o.departed.is_none();
                        objects.get(o).filter(here).map(|o| o.controller)
                    };
                    let ends =
                        |o: ObjId| whose(o).is_some_and(|p| p.is_some_and(|p| team.contains(&p)));
                    self.lasting.change(
                        |e| matches!(e.lasts, Lasts::AfterUntapsOf(o, _) if ends(o)),
                        |e| {
                            if let Lasts::AfterUntapsOf(_, n) = &mut e.lasts {
                                *n -= 1;
                            }
                        },
                    );
                    self.lasting.retain(|e| match e.lasts {
                        Lasts::AfterUntapOf(p) => !team.contains(&p),
                        Lasts::AfterUntapsOf(o, n) => whose(o).is_some() && n > 0,
                        _ => true,
                    });
                }
                (self.turn.step, self.turn.phase) = (*step, *phase);
                self.players.iter_mut().for_each(|p| p.drawn_in_step = 0);
                let marker = self.marker();
                // [CR 500.4]
                self.lasting.retain(|e| {
                    let theirs =
                        matches!(e.lasts, Lasts::NextStepOf(s, p) if s == *step && team.contains(&p));
                    let next = e.lasts == Lasts::NextStep(*step) && e.marker == marker;
                    !next && !theirs
                });
                // [CR 506.1, 507.1]
                if *step == Step::BeginCombat {
                    self.lasting.change(
                        |e| matches!(e.lasts, Lasts::DuringCombatOf(p) if team.contains(&p)),
                        |e| e.lasts = Lasts::DuringPhase(*phase),
                    );
                }
                self.turn.begun.push(Planned { step: *step, phase: *phase });
            }
            // The most recently added ones come first. [CR 500.8]
            Event::AddPhases { phases, with, before } => {
                let t = &mut self.turn;
                let later = t.queue.iter().position(|s| s.phase != t.phase);
                let (mut at, there) = match before {
                    None => (later.unwrap_or(t.queue.len()), true),
                    Some(step) => {
                        let at = t.queue.iter().position(|s| s.step == *step);
                        (at.unwrap_or(0), at.is_some())
                    }
                };
                let last = t.queue.iter().map(|s| s.phase).fold(t.phase, u32::max);
                for (phase, steps) in (last + 1..).zip(phases).filter(|_| there) {
                    let theirs =
                        with.iter().map(|d| Delayed { in_phase: Some(phase), ..d.clone() });
                    self.delayed.extend(theirs);
                    for &step in steps.iter() {
                        t.queue.insert(at, Planned { step, phase });
                        at += 1;
                    }
                }
            }
            Event::ExtraTurn { player, skips, with, rules } => {
                let (player, skips, with) = (*player, skips.clone(), with.clone());
                self.turn.extra.push(ExtraTurn { player, skips, with, rules: rules.clone() });
            }
            Event::AddSteps { steps, before } => {
                let queue = &mut self.turn.queue;
                let (at, phase) = match before {
                    None => (Some(0), self.turn.phase),
                    Some(s) => {
                        let at = queue.iter().position(|x| x.step == *s);
                        (at, at.map_or(0, |i| queue[i].phase))
                    }
                };
                for &step in steps.iter().rev().filter(|_| at.is_some()) {
                    queue.insert(at.unwrap_or(0), Planned { step, phase });
                }
            }
            Event::Move(m) => {
                let (allowed, used) = (self.cast_this_way(m), self.uses_up(m));
                self.forget_unused(m);
                let by = m.controller.filter(|_| m.cause == MoveCause::Cast);
                let (any, colorless, snow) = match (&m.thanks_to, by) {
                    (Some(t), Some(_)) => (t.any_mana, t.colorless, t.snow),
                    (_, Some(p)) => (
                        self.allows_any_mana(p, m.obj),
                        self.allows_colorless(p, m.obj),
                        self.allows_snow(p, m.obj),
                    ),
                    _ => (None, false, false),
                };
                m.became = self.move_object(m);
                if let Some(new) = m.became {
                    self.find_on_stack(&allowed, m.obj, new);
                    let spell = self.objects.get_mut(new);
                    (spell.any_mana, spell.colorless_as_any) = (any, colorless);
                    spell.snow_as_any = snow;
                    if m.to == Zone::Exile {
                        spell.exiled_by = m.caused_by;
                    }
                    used.into_iter().for_each(|at| self.has_used_up(at));
                    self.join_combat(new, &mut m.joins);
                }
            }
            Event::Join { obj, joins } => self.join_combat(*obj, joins),
            Event::BecomeBlocked { obj } => {
                for a in self.turn.attackers.iter_mut().filter(|a| a.obj == *obj) {
                    a.blocked = Some(true);
                    a.blocked_anyway = true;
                    self.objects.aside(*obj).was_blocked_at = now;
                }
            }
            Event::PhaseOut { obj, with, held } => self.phase_out(*obj, *with, *held),
            Event::PhaseIn { obj, tapped } => self.phase_in(*obj, *tapped),
            Event::RemoveFromCombat { obj, unblocks } => {
                if *unblocks {
                    let blocked = |a: &&mut Attacker| a.blockers.contains(obj);
                    for a in self.turn.attackers.iter_mut().filter(blocked) {
                        if a.blocked_by == [*obj] && !a.blocked_anyway {
                            a.blocked = Some(false);
                            a.blocked_by.clear();
                        }
                    }
                }
                self.remove_from_combat(*obj);
            }
            Event::StopsBlocking { blocker, attacker } => {
                for a in self.turn.attackers.iter_mut().filter(|a| a.obj == *attacker) {
                    a.blockers.retain(|b| b != blocker);
                }
            }
            // It hasn't attacked again. [CR 508.7a]
            Event::Reselect { obj, target } => {
                if let Some(defender) = self.defended_by(*target) {
                    let walker = self.is_walker(*target);
                    for a in self.turn.attackers.iter_mut().filter(|a| a.obj == *obj) {
                        (a.target, a.defender, a.walker) = (Some(*target), defender, walker);
                    }
                    self.turn.defenders.push((*obj, defender, *target));
                }
            }
            // It gets a new timestamp. [CR 701.3c]
            Event::Lasting(effect) => {
                if !effect.knows.is_empty() {
                    let s = &effect.scope;
                    let link = AbilityId::given(now, 0, s.source).link;
                    for o in &effect.on {
                        let own = s.source == *o && s.this.is_some(); // [CR 607.1a]
                        let links = &mut self.objects.get_mut(*o).linked;
                        let links = links.entry(if own { s.given } else { link }).or_default();
                        links.things.extend(effect.knows.clone());
                    }
                }
                let marker = self.marker();
                self.lasting.push(Lasting { timestamp: now, marker, ..(**effect).clone() });
            }
            Event::Pair { a, b } => {
                self.objects.get_mut(*a).paired = Some(*b);
                self.objects.get_mut(*b).paired = Some(*a);
            }
            Event::Unattach { obj, from } => {
                let o = self.objects.get_mut(*obj);
                *from = o.attached.take();
                o.end_bestowed(); // [CR 702.103f]
            }
            Event::EndBestowed { obj } => self.objects.get_mut(*obj).end_bestowed(),
            // [CR 613.7e, 701.3c]
            Event::Attach { obj, to, from } => {
                let o = self.objects.get_mut(*obj);
                *from = o.attached;
                (o.attached, o.timestamp) = (Some(*to), now);
            }
            Event::Shuffle { player, except, under, .. } => {
                self.note_chance();
                self.shuffle(*player, except, under);
            }
            Event::FlipCoin { .. } | Event::RollDice { .. } => self.note_chance(),
            Event::ShuffleDeck { player, zone } => self.shuffle_deck(*player, *zone),
            Event::Arrange { player, by, cards } => self.arrange(*player, *by, cards),
            Event::Reveal { cards, to } => self.show(cards, *to),
            Event::Search { player, whose, zones, top } => {
                let all = zones.iter().flat_map(|z| self.seen_in(*z, *whose, *top));
                self.show(&all.collect::<Vec<_>>(), PlayerSet::one(*player));
            }
            Event::StoreDice { obj, given, dice } => {
                self.objects.get_mut(*obj).linked.entry(*given).or_default().dice = dice.clone();
            }
            Event::Coin { player, .. } => self.players[player.index()].flipped = true,
            Event::PlanarDie { player, special, .. } => {
                self.players[player.index()].planar_rolls += u32::from(*special);
                self.note_chance();
            }
            // The draws themselves come after this. [CR 121.2a]
            Event::DrawCards { .. } | Event::Assigns { .. } => {}
            // [CR 121.8]
            Event::SeeDrawn { cards } => {
                for id in cards {
                    let o = self.objects.get_mut(*id);
                    (o.face_down, o.known_by) = (None, o.known_by.and(o.owner));
                }
            }
            Event::Draw { player } => {
                let for_step = self.draws_for_step(*player);
                let p = &mut self.players[player.index()];
                if !for_step {
                    p.would_draw = Some(vec![]);
                }
                p.drawn += 1;
                p.drawn_in_step += 1;
            }
            // Its own values and those it has copied are there again, and effects still
            // apply. [CR 613.7f, 613.7j, 708.8]
            Event::TurnFaceUp { obj, .. } => {
                let o = self.objects.get_mut(*obj);
                (o.face_down, o.known_by, o.timestamp) = (None, PlayerSet::ALL, now);
                self.each_component(*obj, |p| p.face_down = None); // [CR 731.2f]
            }
            Event::Merge { spell, onto, over } => self.merge(*spell, *onto, *over),
            // It is still the same object. [CR 613.7g, 701.27c, 701.28c, 712.15]
            Event::Transform { obj } => {
                self.turn_over(*obj);
                let o = self.objects.get_mut(*obj);
                (o.timestamp, o.turned_at) = (now, now);
            }
            Event::TurnFaceDown { obj, being } => {
                let like = being.as_ref().map_or_else(Chars::face_down, |c| (**c).clone());
                let chars = Arc::new(Chars { since: now, ..like });
                let down = FaceDown { chars, cast: false, manifested: false };
                let o = self.objects.get_mut(*obj);
                (o.face_down, o.timestamp) = (Some(down.clone()), now);
                // Each that isn't already. [CR 731.2f]
                self.each_component(*obj, |p| {
                    p.face_down.get_or_insert_with(|| down.clone());
                });
            }
            Event::EndEffect { at } => {
                self.lasting.retain(|e| e.timestamp != *at || e.end.is_none());
            }
            Event::ControlChanged { .. } => {}
            Event::Ignore { player, obj, ability } => {
                self.turn.ignored.push((*player, *obj, *ability));
            }
            Event::Damage { source, target, amount: 1.., combat }
                if self.is_news(*source, *target, *combat) =>
            {
                let whom = self.is_remembered(*target);
                let o = self.objects.get_mut(*source);
                (o.harmed, o.fought) = (true, o.fought || *combat);
                if whom && !o.has_hurt.contains(target) {
                    o.has_hurt.push(*target);
                }
                self.apply(e);
            }
            Event::Damage { source, target: Entity::Player(p), amount, combat } => {
                add_capped(&mut self.players[p.index()].hurt, *amount);
                if *combat && *amount > 0 {
                    self.note_leader_damage(*source, *p, *amount);
                    let c = self.chars_arc(*source);
                    if c.is(CardType::Creature) {
                        self.players[p.index()].hurt_by.extend(c.names().map(Arc::from));
                    }
                    let it = self.obj(*source);
                    let (by, chars) = (it.controller.unwrap_or(it.owner), self.chars_arc(*source));
                    let hit = Hit { source: *source, by, chars };
                    if !self.turn.hits.contains(&hit) {
                        self.turn.hits.push(hit);
                    }
                }
            }
            Event::Damage { .. }
            | Event::Destroy { .. }
            | Event::Mill { .. }
            | Event::Die { .. }
            | Event::Regenerated { .. }
            | Event::Prevented { .. }
            | Event::Counter { .. }
            | Event::Do { .. }
            | Event::Excess { .. } => {}
            Event::PutSticker { obj, sticker, after, .. } => self.stick(*obj, *sticker, *after),
            Event::Heal { obj } => self.objects.aside(*obj).unmark(),
            Event::NoLonger { obj, is } => {
                let made = |e: &Lasting| e.does.contains(&Modify::Become(*is));
                self.lasting.change(made, |e| e.on.retain(|o| o != obj));
                self.lasting.retain(|e| !made(e) || !e.on.is_empty());
            }
            Event::Protect { battle, by } => {
                self.objects.get_mut(*battle).protector = Some(*by);
            }
            Event::PutCounters { on, kind, count, had, .. } => {
                // The poison counters of a team are those of each of its players. [CR 810.10]
                for on in self.sharing(*on, kind) {
                    let n = self.counters_mut(on).entry(kind.clone()).or_default();
                    *had = *n;
                    add_capped(n, *count);
                }
                // [CR 613.7c]
                if let Entity::Object(o) = on
                    && Keyword::from_counter(kind).is_some()
                {
                    let stamps = &mut self.objects.get_mut(*o).stamps;
                    stamps.retain(|(k, _)| k != kind);
                    stamps.push((kind.clone(), now));
                }
            }
            Event::RemoveCounters { from, kind, count, by } => {
                let keeps = by.is_none() && *kind == *LOYALTY && self.keeps_loyalty(*from);
                // [CR 810.10b]
                for from in self.sharing(*from, kind) {
                    let on = self.counters_mut(from);
                    let n = on.get(kind).copied().unwrap_or(0);
                    *count = n.saturating_sub(u32::from(keeps)).min(*count);
                    if n > *count {
                        on.insert(kind.clone(), n - *count);
                    } else {
                        on.remove(kind);
                    }
                }
            }
            // [CR 111.2, 111.5]
            Event::CreateToken { token, by, tapped, attached, joins, became, entry, .. } => {
                let copy = entry.as_ref().and_then(|x| x.copy.as_ref());
                if copy.unwrap_or(token).types.is_permanent() {
                    let id = became.unwrap_or_else(|| self.new_id());
                    self.objects.insert(Object {
                        maker: self.maker(),
                        controller: entry.as_ref().and_then(|x| x.under).or(Some(*by)),
                        linked: self.links_of(id),
                        known_by: PlayerSet::ALL,
                        tapped: *tapped,
                        attached: *attached,
                        ..Object::new(
                            id,
                            ObjKind::Token(token.clone()),
                            Zone::Battlefield,
                            *by,
                            now,
                        )
                    });
                    self.battlefield.push(id);
                    self.begin_as(entry.clone());
                    if let Some(Joins::For(p)) = joins {
                        self.turn.made_for.push((id, *p));
                    }
                    self.join_combat(id, joins);
                    *became = Some(id);
                }
            }
            // [CR 112.1b, 112.2a, 707.12]
            Event::CopyCard { card, by, to, became } => {
                let (id, zone) = (self.new_id(), to.unwrap_or(self.obj(*card).zone));
                let kind = ObjKind::Copy(Arc::new(self.made_as_copy(*card, |c| c)));
                let known_by = PlayerSet::ALL;
                self.objects.insert(Object { known_by, ..Object::new(id, kind, zone, *by, now) });
                self.zone_mut(zone, *by).push(id);
                *became = Some(id);
            }
            Event::CopyNamedCard { card, by, became } => {
                let (id, kind) = (self.new_id(), ObjKind::Copy(card.clone()));
                let known_by = PlayerSet::ALL;
                let copy = Object::new(id, kind, Zone::Outside, *by, now);
                self.objects.insert(Object { known_by, ..copy });
                self.zone_mut(Zone::Outside, *by).push(id);
                *became = Some(id);
            }
            Event::Sector { obj, sector } => self.objects.get_mut(*obj).sector = *sector,
            // [CR 109.4c, 114.2]
            Event::CreateEmblem { emblem, player, knows, this_turn } => {
                let id = self.new_id();
                self.objects.insert(Object {
                    maker: self.maker(),
                    controller: Some(*player),
                    known_by: PlayerSet::ALL,
                    this_turn: *this_turn,
                    linked: knows.iter().map(|l| (0, (**l).clone())).collect(),
                    ..Object::new(id, ObjKind::Emblem(emblem.clone()), Zone::Command, *player, now)
                });
                self.command.push(id);
            }
            // [CR 112.1a, 112.2]
            Event::PutOnStack { kind, controller, announced, side, became } => {
                let id = became.unwrap_or_else(|| self.new_id());
                self.objects.insert(Object {
                    owner: *controller,
                    controller: Some(*controller),
                    announced: Some(Arc::new(Announced {
                        cast_by: None,
                        cast_from: None,
                        was: Designations::EMPTY,
                        // What was noted as the spell was cast isn't copied either.
                        numbers: {
                            let mut kept = announced.numbers.clone();
                            kept.retain(|name, _| !name.starts_with(crate::eval::AS_CAST));
                            kept
                        },
                        ..(**announced).clone()
                    })),
                    known_by: PlayerSet::ALL,
                    side: *side,
                    ..Object::new(id, kind.clone(), Zone::Stack, *controller, now)
                });
                self.stack.push(id);
                *became = Some(id);
            }
            Event::Announce { obj, announced, .. } => {
                self.objects.get_mut(*obj).announced = Some(announced.clone());
            }
            Event::Cease { obj, .. } => self.ceases(*obj),
            Event::Voted { .. } => {}
            Event::NoLongerGoaded { obj } => self.end_goading(*obj),
            Event::Did { act, player, what, to, .. } => {
                if !self.turn.done.contains(&(*player, *act)) {
                    self.turn.done.push((*player, *act));
                }
                self.players[player.index()].dilemmas += u32::from(*act == Act::FaceDilemma);
                if *act == Act::Cycle {
                    for o in what.iter() {
                        let c = self.chars(*o);
                        let name = c.same_as.as_ref().unwrap_or(&c.name).clone();
                        *self.players[player.index()].cycled_names.entry(name).or_default() += 1;
                    }
                }
                // [CR 901.11]
                if *act == Act::PlaneswalkAway {
                    let plane = what.iter().any(|o| self.chars(*o).is(CardType::Plane));
                    self.lasting.retain(|e| match e.lasts {
                        Lasts::OnPlane => !plane,
                        Lasts::UntilPlaneswalk => false,
                        _ => true,
                    });
                }
                if *act == Act::Visit {
                    self.turn.visited.extend(what.iter().map(|o| (*player, *o)));
                }
                if matches!(act, Act::Crew | Act::BecomeCrewed | Act::Saddle) {
                    self.turn.worked.extend(what.iter().map(|o| (*act, *o, *to)));
                }
            }
            Event::Activating { player, word } => {
                if !self.turn.activated.contains(&(*player, *word)) {
                    self.turn.activated.push((*player, *word));
                }
            }
            Event::Used { obj, ability, once, done } => {
                self.count_use(*obj, *ability);
                self.turn.done_once.extend(done.map(|p| (*obj, *ability, p)));
                let spent = &mut self.objects.aside(*obj).spent;
                // As often as it has been: something may let it be activated again.
                if *once {
                    spent.push(*ability);
                }
            }
            Event::Link { obj, given, slot, what, number, word, anew, also } => {
                let o = self.objects.get_mut(*obj);
                let l = o.linked.entry(*given).or_default();
                let things = l.things.entry(slot.clone()).or_default();
                if *anew {
                    things.clear();
                }
                // What is remembered already isn't remembered twice, or it would be destroyed twice.
                for e in what {
                    if !things.contains(e) {
                        things.push(*e);
                    }
                }
                l.numbers.extend(number.map(|n| (slot.clone(), n)));
                if let Some(w) = word
                    && let Some(old) = l.words.insert(slot.clone(), w.clone())
                    && *also
                    && old != *w
                {
                    l.older.entry(slot.clone()).or_default().push(old);
                }
            }
            // [CR 104.1, 104.2b]
            Event::WinGame { player } => {
                if self.player(*player).lost.is_none() && self.result.is_none() {
                    self.result = Some(self.won_by(*player));
                    self.win_ante();
                }
            }
            Event::Own { player, obj } => self.now_owned_by(*obj, *player),
            Event::Defending { player } => self.turn.defending = Some(*player),
            Event::ReverseTurnOrder => self.reversed = !self.reversed,
            Event::DrawGame => {
                self.result.get_or_insert(GameResult::Draw);
            }
            Event::CreateDelayed(d) => {
                let mut d = *d.clone();
                let end = d.unless.take();
                if end.is_some() {
                    d.lasts.get_or_insert(Lasts::Forever);
                    d.next = true;
                }
                if let Some(lasts) = d.lasts.take() {
                    d.with = Some(now);
                    let scope = Scope {
                        slots: d.slots.clone(),
                        given: d.given,
                        ..Scope::new(d.source, d.controller)
                    };
                    let marker = self.marker();
                    self.lasting.push(Lasting {
                        timestamp: now,
                        scope,
                        on: vec![],
                        does: vec![],
                        rules: vec![],
                        next: None,
                        becomes: None,
                        lasts,
                        marker,
                        end_by: end.as_ref().map(|x| x.0.clone()),
                        end: end.map(|x| x.1),
                        knows: Slots::new(),
                    });
                }
                self.delayed.push(d);
            }
            Event::TappedForMana { .. } => {}
            Event::CreateReturn(r) => self.returns.push(r.clone()),
            Event::DrawFromEmpty { player } => {
                let for_step = self.draws_for_step(*player);
                let p = &mut self.players[player.index()];
                p.drew_from_empty = true;
                if !for_step {
                    p.would_draw = Some(vec![]);
                }
            }
            Event::Tap { obj, .. } => self.objects.aside(*obj).tapped = true,
            Event::Untap { obj } => self.objects.aside(*obj).tapped = false,
            Event::AddMana { player, mana, .. } => {
                self.players[player.index()].mana.extend(mana.iter().cloned());
            }
            Event::SpendMana { player, mana } => {
                let pool = &mut self.players[player.index()].mana;
                for m in mana {
                    let i = pool.iter().position(|x| x == m).expect("mana is in the pool");
                    pool.remove(i);
                }
            }
            Event::EmptyMana { player, after } => {
                let mana = std::mem::take(&mut self.players[player.index()].mana);
                let stays = mana.into_iter().filter_map(|m| match after {
                    None => None,
                    Some(step) => self.mana_after(*player, m, *step),
                });
                self.players[player.index()].mana = stays.collect();
            }
            Event::Tempted { player } => self.players[player.index()].tempted += 1,
            Event::UpkeepPaid { .. } => {}
            Event::TimeOfDay { to, .. } => self.time = Some(*to),
            Event::Take { player, title } => {
                self.titles.insert(*title, *player);
                if *title == Title::Monarch {
                    self.crowned.retain(|(p, _)| p != player);
                    self.crowned.push((*player, now));
                }
            }
            Event::ControlNextTurn { player, by, extra } => {
                self.to_control.push((*player, *by, now));
                self.afterwards.extend(extra.then_some(*player));
            }
            Event::EnterDungeon { player, card, became } => {
                *became = Some(self.enter_dungeon(*player, card));
            }
            Event::EnterRoom { player, dungeon, room } => {
                self.players[player.index()].marker =
                    Some(Marker { dungeon: *dungeon, room: *room });
            }
            Event::CompleteDungeon { player, dungeon } => self.complete_dungeon(*player, *dungeon),
            Event::Prepare { obj, on } => {
                if self.present(*obj).is_some() {
                    self.objects.get_mut(*obj).prepared = on.then_some(None);
                }
            }
            Event::Flip { obj } => {
                if self.present(*obj).is_some() {
                    self.objects.get_mut(*obj).flipped = true;
                    self.remerge(*obj); // [CR 731.2h]
                }
            }
            Event::Door { obj, half, unlock, .. } => {
                if self.present(*obj).is_some() {
                    let doors = &mut self.objects.get_mut(*obj).doors;
                    *doors = if *unlock { *doors | 1 << *half } else { *doors & !(1 << *half) };
                }
            }
            Event::Level { obj, to } => {
                if self.present(*obj).is_some() {
                    self.objects.get_mut(*obj).level = *to;
                }
            }
            Event::Speed { player, to } => self.players[player.index()].speed = Some(*to),
            Event::Activated { player, source, .. } => self.note_activation(*player, *source),
            Event::Find { .. } => {}
            Event::UsePermission { source, this, .. } => self.turn.used.push((*source, *this)),
            Event::Expend { player, now, .. } => self.players[player.index()].expended = *now,
            Event::Get { player, what } => {
                self.players[player.index()].designations.insert(*what);
            }
            Event::LoseLife { player, amount, .. } => {
                // It happens to one player, but to the life total of the team. [CR 119.4a, 810.9]
                for p in self.sharers(*player) {
                    let life = &mut self.players[p.index()].life;
                    *life = life.saturating_sub_unsigned(*amount);
                }
                let lost = &mut self.players[player.index()].life_lost;
                *lost = lost.saturating_add(*amount);
            }
            Event::GainLife { player, amount, .. } => {
                for p in self.sharers(*player) {
                    let life = &mut self.players[p.index()].life;
                    *life = life.saturating_add_unsigned(*amount);
                }
            }
            Event::MarkDamage { obj, source, amount, deathtouch } => {
                let o = self.objects.aside(*obj);
                o.damage = o.damage.saturating_add(*amount);
                match o.marked.iter_mut().find(|m| m.0 == *source) {
                    Some(m) => m.1 = m.1.saturating_add(*amount),
                    None if *amount > 0 => o.marked.push((*source, *amount)),
                    None => {}
                }
                o.touched |= *deathtouch;
            }
            Event::HealDamage { obj } => {
                let o = self.objects.aside(*obj);
                (o.damage, o.touched) = (0, false);
                o.marked.clear();
            }
            Event::CreateTokens { .. } => unreachable!("they are created one by one"),
            Event::UseShield { at, rule, amount } => self.use_shield(*at, *rule, *amount),
            Event::CleanupEffects => {
                let marker = self.marker();
                self.delayed.retain(|d| !d.this_turn || d.marker != marker);
                let (team, turn) = (self.active_players(), self.turn.number);
                self.lasting.retain(|e| match e.lasts {
                    Lasts::ThisTurn => e.marker != marker,
                    Lasts::EndOfTurnOf(p, after)
                    | Lasts::EndOfCombatOf(p, after)
                    | Lasts::DuringTurnOf(p, after) => !team.contains(&p) || turn <= after,
                    Lasts::EndOfTurnAfter(after) => turn <= after,
                    _ => true,
                });
                let hurt: Vec<_> = self
                    .battlefield
                    .iter()
                    .chain(&self.phased_out)
                    .copied()
                    .filter(|o| self.obj(*o).damage > 0 && !self.stays_hurt(*o))
                    .collect(); // [CR 514.2]
                let over = |o: &ObjId| self.obj(*o).this_turn;
                for o in self.command.iter().copied().filter(over).collect::<Vec<_>>() {
                    self.ceases(o);
                }
                for o in hurt {
                    self.objects.aside(o).unmark();
                }
            }
            Event::Leave { players, gone } => {
                for p in players.iter() {
                    gone.extend(self.leave(*p));
                }
                self.leave_markers(players);
                self.share_hands();
            }
            Event::LoseGame { player, reason } => {
                for (p, reason) in self.falls_with(*player, *reason) {
                    self.players[p.index()].lost.get_or_insert(reason);
                }
                let lost = &mut self.players[player.index()].lost;
                // Its own reason rather than that of a teammate at the same time.
                if matches!(lost, None | Some(LossReason::Teammate)) {
                    *lost = Some(*reason);
                }
            }
            Event::Attack { attackers, with } => {
                let phase = self.turn.phase;
                for &(obj, target) in attackers.iter() {
                    let had_to = with.had_to.contains(&obj);
                    // One of the attacking players. [CR 805.10a, 805.10c]
                    let by = self.obj(obj).controller.unwrap_or(self.turn.active);
                    self.turn.attacked.push(Attacked { obj, by, target, phase, had_to });
                    self.objects.aside(obj).attacked_at = now;
                    if let Entity::Player(whom) = target {
                        self.players[by.index()].attacks.push((obj, whom));
                    }
                    self.now_attacks(obj, target, None);
                }
                for a in &mut self.turn.attackers {
                    let band = with.bands.iter().position(|b| b.contains(&a.obj));
                    a.band = a.band.or(band.map(|i| i as u32));
                }
            }
            Event::Block { by, blocks, .. } => {
                // What blocks one of a band blocks all of it. [CR 702.22h]
                for (b, a) in blocks.clone() {
                    for other in self.band(a) {
                        if !blocks.contains(&(b, other)) {
                            blocks.push((b, other));
                        }
                    }
                }
                for (b, a) in blocks.iter() {
                    self.objects.aside(*b).blocked_at = now;
                    self.objects.aside(*a).was_blocked_at = now;
                }
                let team = self.side(*by);
                for a in self.turn.attackers.iter_mut().filter(|a| team.contains(&a.defender)) {
                    let blockers = blocks.iter().filter(|(_, x)| *x == a.obj).map(|(b, _)| *b);
                    a.blockers.extend(blockers.clone());
                    a.blocked_by.extend(blockers);
                    a.blocked = Some(a.blocked == Some(true) || !a.blockers.is_empty());
                }
                self.turn.blockers.extend(blocks.iter().map(|(b, _)| *b));
                self.turn.blockers.sort();
                self.turn.blockers.dedup();
            }
            Event::CombatEnds => {
                // [CR 500.5a]
                let marker = self.marker();
                let (team, turn) = (self.active_players(), self.turn.number);
                self.lasting.retain(|e| match e.lasts {
                    Lasts::ThisCombat => e.marker != marker,
                    Lasts::EndOfCombatOf(p, after) => !team.contains(&p) || turn <= after,
                    _ => true,
                });
                self.turn.attackers.clear();
                self.turn.blockers.clear();
                self.turn.struck = None;
                self.turn.fought = false;
            }
            Event::Companion { player, card } => {
                self.players[player.index()].companion = Some(*card);
                self.show(&[*card], PlayerSet::ALL);
            }
            Event::SpellCast { spell } => {
                let cast = |o: &ObjId| {
                    let departed = self.object(*o).and_then(|o| o.departed.as_ref());
                    departed.is_some_and(|d| d.became == Some(*spell))
                };
                let over = |e: &Lasting| matches!(&e.lasts, Lasts::UntilCast(o) if cast(o));
                let over: Vec<_> = self.lasting.iter().map(over).collect();
                if over.contains(&true) {
                    let mut over = over.into_iter();
                    self.lasting.retain(|_| !over.next().unwrap_or(false));
                }
                let by = self.obj(*spell).controller;
                self.turn.cast.extend(by.map(|p| (p, *spell)));
                self.turn.last_colors = self.chars(*spell).colors;
                if let Some(p) = by {
                    self.note_leader_cast(p, *spell);
                    let c = self.chars(*spell);
                    let name = c.same_as.as_ref().unwrap_or(&c.name).clone();
                    let who = &mut self.players[p.index()];
                    if name.is_empty() {
                        who.cast_nameless += 1;
                    } else {
                        *who.cast_names.entry(name).or_default() += 1;
                    }
                }
                let words = self.paid_for(*spell);
                self.turn.cast_for.extend(words);
                self.use_up(*spell);
                if let Some(a) = &mut self.objects.get_mut(*spell).announced {
                    Arc::make_mut(a).cast_by = by;
                }
            }
        }
    }

    /// The name of the source of what is being carried out. [CR 111.2, 114.1]
    fn maker(&self) -> Option<Arc<str>> {
        let source = self.frames.iter().rev().find_map(|f| match f {
            Frame::Run(run) => Some(run.source()),
            _ => None,
        })?;
        self.object(source)?;
        Some(self.chars(source).name.clone()).filter(|n| !n.is_empty())
    }
    pub(crate) fn new_id(&mut self) -> ObjId {
        self.next_obj += 1;
        ObjId(self.next_obj)
    }

    /// [CR 400.7]
    pub(crate) fn move_object(&mut self, m: &mut Move) -> Option<ObjId> {
        let Move {
            obj: id,
            to,
            bottom,
            nth,
            controller,
            tapped,
            random,
            protector,
            attached,
            cause,
            by,
            shown,
            ..
        } = *m;
        let old = self.obj(id);
        if !old.is_there() {
            return None; // Already moved by another part of the same batch.
        }
        // Hands, libraries, and graveyards are always the owner's. [CR 400.3]
        let (owner, from) = (old.owner, old.zone);
        let in_main = old.in_main;
        let melded = m.melds.and_then(|with| self.melded(id, with));
        if m.melds.is_some() && melded.is_none() {
            return None; // One of them has moved already.
        }
        // Stickers stay on it in another public zone, and on one of several objects.
        // [CR 123.5, 123.5a, 123.5c, 400.7m]
        let mut stickers = old.stickers.clone();
        if let Some(with) = m.melds {
            stickers.extend(self.obj(with).stickers.iter().cloned());
            stickers.sort_by_key(|s| s.timestamp);
        }
        // [CR 109.4e, 109.4f, 109.4g, 313.5, 314.5, 315.6, 902.6, 904.7, 905.5]
        let commands = to == Zone::Command && self.stays_in_command_zone(&old.kind);
        // [CR 109.4d, 311.5, 312.4, 901.6]
        let controller = if commands && self.is_planar(id) {
            let by = controller.or(by).unwrap_or(owner);
            self.planeswalker(by).or_else(|| self.planar_controller())
        } else if commands {
            Some(owner)
        } else {
            controller
        };
        let (mut stuck_to, mut face_downs) = (0, vec![]);
        // An Attraction card in it goes to the junkyard, unless all of it goes somewhere that it can.
        // [CR 718.6]
        let elsewhere = !matches!(to, Zone::Battlefield | Zone::Exile | Zone::Command);
        let cards = self.cards.clone();
        let to_junkyard = |kind: &ObjKind| match kind {
            ObjKind::Card(c) => elsewhere && cards[c.index()].def.is_attraction(),
            _ => false,
        };
        let parts: Vec<ObjKind> = match &old.kind {
            // [CR 713.8, 713.8a, 731.3, 731.3a, 731.3b]
            ObjKind::Merged(_) => {
                let parts = self.parts(old);
                let of = |was: &ObjId| parts.iter().find(|p| p.was == *was);
                let mut all: Vec<_> = if m.order.is_empty() {
                    parts.iter().collect()
                } else {
                    m.order.iter().filter_map(of).collect()
                };
                // The last one is put at the very bottom.
                if bottom {
                    all.reverse();
                }
                if m.cards_to.is_some() {
                    all.sort_by_key(|p| !p.kind.is_token());
                }
                if m.leaders_to.is_some() {
                    all.sort_by_key(|p| self.leads(&p.kind));
                }
                all.sort_by_key(|p| to_junkyard(&p.kind));
                let keeps = |p: &&crate::merged::Part| Some(p.was) == m.stickers_to;
                stuck_to = all.iter().position(keeps).unwrap_or(0);
                face_downs = all.iter().map(|p| p.face_down.is_some()).collect();
                all.into_iter().map(|p| p.kind.clone()).collect()
            }
            _ => vec![],
        };
        // The components that were face down are shown to everybody. [CR 708.9]
        let is_shown = |i: usize| face_downs.get(i) == Some(&true);
        let kind = match &old.kind {
            _ if melded.is_some() => ObjKind::Merged(Arc::new(melded.expect("it is there"))),
            ObjKind::Merged(_) => parts[0].clone(),
            // [CR 111.8]
            ObjKind::Token(_) if from != Zone::Battlefield => return None,
            // A copy of a permanent spell becomes a token. [CR 111.13, 608.3f, 707.10f]
            ObjKind::Copy(c) if to == Zone::Battlefield => ObjKind::Token(c.clone()),
            kind => kind.clone(),
        };
        let announced = old.announced.clone();
        // [CR 110.2b]
        let first_controller =
            old.first_controller.filter(|_| from == Zone::Stack && controller == old.controller);
        // The permanent a face-down spell becomes is face down as well. [CR 708.4]
        let carried = (from, to) == (Zone::Stack, Zone::Battlefield);
        // Elsewhere only the front face counts, and an Adventure is one only as a spell.
        // [CR 712.6a, 712.10, 712.11, 716.4, 719.3b]
        let layout = self.ordinary_chars(old).other.as_ref().map(|s| s.layout);
        // As which half or face it was cast is remembered with the rest.
        let like = m.as_spell.filter(|_| to == Zone::Stack);
        let again = like.and_then(|o| self.obj(o).announced.as_deref()).map(|a| {
            // It isn't cast, and mana isn't an object. [CR 707.10]
            Arc::new(Announced { cast_by: None, spent: vec![], ..a.clone() })
        });
        let side = match to {
            Zone::Stack if like.is_some() => like.map_or(0, |o| self.obj(o).side),
            Zone::Stack | Zone::Battlefield if m.side > 0 => m.side,
            Zone::Battlefield if carried && layout.is_some_and(|l| l.lasts()) => old.side,
            _ => 0,
        };
        // [CR 709.5d]
        let doors = if carried && layout == Some(Layout::Room) { old.side } else { 0 };
        let face_down = old.face_down.clone().filter(|_| carried).or_else(|| m.face_down.clone());
        // Shown to everybody as it leaves. [CR 708.9]
        let turned_over =
            old.face_down.is_some() && matches!(from, Zone::Battlefield | Zone::Stack) && !carried;
        let unseen_before = !turned_over && (from.is_hidden() || old.face_down.is_some());
        let unseen_after = to.is_hidden() || face_down.is_some();
        // Everyone sees that it is the top card.
        let is_top = self.player(owner).library.last() == Some(&id);
        let from_top =
            cause == MoveCause::Draw || is_top && face_down.as_ref().is_some_and(|f| f.manifested);
        // Who can tell which card it is that moves from one hidden zone to another.
        let followed_by = by.map_or(PlayerSet::NONE, PlayerSet::one).and(owner);
        let hand_seen_by = self.hand_seen_by(owner);
        let through_hand = [from, to].contains(&Zone::Hand);
        let followed_by = if through_hand { followed_by.or(hand_seen_by) } else { followed_by };
        let known_by = if random && matches!(to, Zone::Library | Zone::Planes) {
            PlayerSet::NONE
        } else if carried {
            old.known_by
        } else if !unseen_after || !unseen_before {
            PlayerSet::ALL
        } else if cause == MoveCause::Mulligan && to == Zone::Library && !bottom {
            PlayerSet::NONE // About to be shuffled.
        } else if from_top {
            if to == Zone::Hand { old.known_by.or(hand_seen_by) } else { old.known_by }
        } else if shown {
            PlayerSet::ALL
        } else {
            let known = old.known_by.both(followed_by);
            if to == Zone::Hand { known.or(hand_seen_by) } else { known }
        };
        // Which of them is on top isn't revealed. [CR 713.8a]
        let known_by = if !parts.is_empty() && to == Zone::Library && !random {
            PlayerSet::one(owner)
        } else {
            known_by
        };
        // Others no longer know which cards are left if one goes unseen.
        if from.is_hidden() && unseen_after && !from_top && !shown {
            for o in self.zone(from, owner).to_vec() {
                let o = self.objects.get_mut(o);
                o.known_by = o.known_by.both(followed_by);
            }
        }
        let chars = self.chars_arc(id);
        // As it last was where it was. [CR 122.2, 603.10a]
        let kept = (!to.is_hidden() && chars.abilities.contains(&Ability::KeepsCounters))
            .then(|| (self.obj(id).counters.clone(), self.obj(id).stamps.clone()));
        let new = m.became.unwrap_or_else(|| self.new_id());
        self.next_obj = self.next_obj.max(new.0);
        self.zone_mut(from, owner).retain(|x| *x != id);
        let followed = cause == MoveCause::Followed && !to.is_hidden();
        let also: Vec<_> = parts.iter().skip(1).map(|_| self.new_id()).collect();
        for (i, (new, kind)) in also.iter().zip(parts.into_iter().skip(1)).enumerate() {
            let to = m.cards_to.filter(|_| !kind.is_token()).unwrap_or(to);
            let to = m.leaders_to.filter(|_| self.leads(&kind)).unwrap_or(to);
            let to = if to_junkyard(&kind) { Zone::Command } else { to };
            let known = to == Zone::Command || is_shown(i + 1);
            let known_by = if known { PlayerSet::ALL } else { known_by };
            self.objects
                .insert(Object { known_by, ..Object::new(*new, kind, to, owner, self.clock) });
        }
        self.objects.get_mut(id).departed = Some(Departed {
            chars,
            became: Some(new),
            also: also.clone(),
            followed,
            modified: false,
            had: vec![],
        });
        if let Some(with) = m.melds {
            let (from, chars) = (self.obj(with).zone, self.chars_arc(with));
            self.zone_mut(from, owner).retain(|x| *x != with);
            self.objects.get_mut(with).departed = Some(Departed {
                chars,
                became: Some(new),
                also: vec![],
                followed: false,
                modified: false,
                had: vec![],
            });
        }
        // What changed a permanent spell still applies to the permanent.
        // [CR 110.2b, 112.4, 400.7a]
        if (from, to) == (Zone::Stack, Zone::Battlefield) {
            self.lasting.change(
                |e| e.on.contains(&id),
                |e| {
                    e.on.iter_mut().filter(|o| **o == id).for_each(|o| *o = new);
                    // What the card was given to be cast with, it still gives itself. [CR 400.7b, 611.3d]
                    if e.scope.source == id {
                        e.scope.source = new;
                    }
                },
            );
            // As is a chosen source of damage. [CR 400.7c, 609.7a]
            let is = Entity::Object(id);
            let knows = |e: &Lasting| {
                !e.rules.is_empty() && e.scope.slots.values().any(|v| v.contains(&is))
            };
            self.lasting.change(knows, |e| {
                let known = e.scope.slots.values_mut().flatten();
                known.filter(|x| **x == is).for_each(|x| *x = new.into());
            });
        }
        if from == Zone::Battlefield {
            for a in &self.turn.attackers {
                let with = a.blockers.iter().filter(|b| a.obj == id || **b == id);
                self.turn.last_blocks.extend(with.map(|b| (a.obj, *b)));
            }
            self.fall(id);
            self.turn.buried += u32::from(to == Zone::Graveyard);
            let types = self.chars(id).types;
            if !self.turn.left.contains(&types) {
                self.turn.left.push(types);
            }
        }
        // While something is being cast or activated, nobody sees a card that is drawn.
        // [CR 121.8]
        let unseen = cause == MoveCause::Draw && self.is_announcing();
        let shown = is_shown(0) || cause == MoveCause::Draw && self.reveals_drawn(owner);
        let known_by = if shown { PlayerSet::ALL } else { known_by };
        let (known_by, face_down) = if unseen {
            self.unseen.push(new);
            let chars = Arc::new(Chars::none());
            (PlayerSet::NONE, Some(FaceDown { chars, cast: false, manifested: false }))
        } else {
            (known_by, face_down)
        };
        if let Some(obj) = in_main {
            self.leaves_main_game(obj);
        }
        // What the abilities it has now are linked by: see `Chars::since`.
        let own = if face_down.is_some() { self.clock } else { 0 };
        self.objects.insert(Object {
            controller,
            first_controller: first_controller.filter(|_| to == Zone::Battlefield),
            // [CR 708.5]
            known_by: controller.map_or(known_by, |p| known_by.and(p)),
            face_down: face_down.map(|f| {
                let chars = Arc::new(Chars { since: self.clock, ..(*f.chars).clone() });
                FaceDown { chars, ..f }
            }),
            announced: match (from, to) {
                (_, Zone::Stack) if cause == MoveCause::Cast => Some(Arc::new(Announced {
                    cast_from: Some(from),
                    bestowed: m.bestowed,
                    ..Announced::default()
                })),
                (_, Zone::Stack) => Some(again.unwrap_or_default()),
                (Zone::Stack, Zone::Battlefield) => announced,
                _ => None,
            },
            side,
            flipped: m.flipped && to == Zone::Battlefield,
            doors,
            tapped: tapped && to == Zone::Battlefield,
            attached: attached.filter(|_| to == Zone::Battlefield),
            linked: {
                let mut all = m.entry.as_ref().map(|x| self.links_of(x.id)).unwrap_or_default();
                if !m.remembers.is_empty() {
                    all.entry(own).or_default().things.extend(m.remembers.clone());
                    // For what it gains as it enters as well. [CR 607.5]
                    if let Some(e) = &m.being {
                        let link = AbilityId::given(self.clock, 0, e.scope.source).link;
                        all.entry(link).or_default().things.extend(m.remembers.clone());
                    }
                }
                all
            },
            protector: protector.filter(|_| to == Zone::Battlefield),
            tied: m.tied.filter(|_| to == Zone::Exile),
            set_aside: m.set_aside.clone().filter(|_| to == Zone::Exile),
            // It has no counters. [CR 122.2]
            ..Object::new(new, kind, to, owner, self.clock)
        });
        if let Some((counters, stamps)) = kept {
            let o = self.objects.get_mut(new);
            (o.counters, o.stamps) = (counters, stamps);
        }
        let begins = to == Zone::Battlefield || cause == MoveCause::Cast;
        if let Some(e) = m.being.as_ref().filter(|_| begins) {
            let timestamp = self.clock;
            self.lasting.push(Lasting { on: vec![new], timestamp, ..(**e).clone() });
        }
        self.begin_as(m.entry.clone().filter(|_| to == Zone::Battlefield));
        // The card has those values anyway, unless that spell was something else.
        if let Some(of) = like.filter(|o| {
            let o = self.obj(*o);
            o.copiable.is_some() || o.face_down.is_some()
        }) {
            let copy = self.copiable(of).begun(self.clock);
            self.become_copy(new, copy, Lasts::Forever);
        }
        for new in [new].into_iter().chain(also.iter().copied()) {
            let list = self.zone_mut(self.obj(new).zone, owner);
            if bottom {
                list.insert(0, new);
            } else {
                // At the bottom if there are fewer cards. [CR 401.7]
                list.insert(list.len().saturating_sub((nth as usize).saturating_sub(1)), new);
            }
        }
        for o in [new].iter().chain(&also).copied() {
            let there = matches!(self.obj(o).zone, Zone::Graveyard | Zone::Exile);
            if there && self.is_commander(o) {
                self.objects.get_mut(o).fallen = true; // [CR 903.9a]
            }
        }
        let stuck = [new].iter().chain(&also).nth(stuck_to).copied().expect("one of them");
        if !self.obj(stuck).zone.is_hidden() {
            self.objects.get_mut(stuck).stickers = stickers;
        }
        let also_new = also.clone();
        m.also = also;
        // Each card that is put there counts, whatever becomes of it. [CR 700.11, 731.3e]
        if to == Zone::Graveyard {
            let cards = [new].into_iter().chain(also_new);
            let permanent = cards.filter(|o| {
                let there = self.obj(*o);
                there.zone == Zone::Graveyard
                    && matches!(there.kind, ObjKind::Card(_))
                    && self.printed(*o).types.is_permanent()
            });
            let n = permanent.count() as u32;
            self.players[owner.index()].descended += n;
        }
        // [CR 701.9a]
        if cause == MoveCause::Discard {
            self.players[owner.index()].discarded = true;
            self.turn.discarded.push(new);
        }
        // [CR 121.9, 702.94a]
        if cause == MoveCause::Draw {
            self.objects.get_mut(new).drawn = Some(self.turn.number);
            self.players[owner.index()].last_drawn = Some((self.turn.number, new));
        }
        if cause == MoveCause::Draw && self.players[owner.index()].drawn == 1 {
            self.first_drawn.push(new);
        }
        if cause == MoveCause::PlayLand
            && let Some(p) = controller
        {
            self.players[p.index()].lands_played += 1;
        }
        Some(new)
    }

    /// Every card gets a new id in the new order, so ids carry no information
    /// about where a card used to be. [CR 701.20d]
    fn shuffle(&mut self, player: PlayerId, except: &[ObjId], under: &[ObjId]) {
        let all = std::mem::take(&mut self.players[player.index()].library);
        let (lowest, all): (Vec<_>, Vec<_>) = all.into_iter().partition(|o| under.contains(o));
        let (rest, mut ids): (Vec<_>, Vec<_>) = all.into_iter().partition(|o| except.contains(o));
        self.shufflers[player.index()].shuffle(&mut ids);
        let cards: Vec<_> = ids.iter().map(|id| self.obj(*id).clone()).collect();
        self.objects.retain(|o| {
            o.departed.is_some()
                || o.zone != Zone::Library
                || o.owner != player
                || except.contains(&o.id)
                || under.contains(&o.id)
        });
        self.players[player.index()].library.extend(lowest);
        for o in cards {
            let id = self.new_id();
            self.objects.insert(Object { id, known_by: PlayerSet::NONE, ..o });
            self.players[player.index()].library.push(id);
        }
        self.players[player.index()].library.extend(rest);
    }

    /// The same for a supplementary deck. [CR 103.3a, 718.2]
    fn shuffle_deck(&mut self, player: PlayerId, zone: Zone) {
        let mut ids = std::mem::take(self.zone_mut(zone, player));
        self.shufflers[player.index()].shuffle(&mut ids);
        for old in ids {
            let o = self.obj(old).clone();
            self.objects.retain(|o| o.id != old);
            let id = self.new_id();
            self.objects.insert(Object { id, known_by: PlayerSet::NONE, ..o });
            self.zone_mut(zone, player).push(id);
        }
    }

    /// What becomes of this mana as a step ends, if it isn't lost. [CR 106.4, 500.5]
    pub(crate) fn mana_after(&self, p: PlayerId, mut m: Mana, step: Step) -> Option<Mana> {
        if !m.wears_off(step) {
            return Some(m);
        }
        let mut kept = false;
        let mut change = None;
        for w in self.working(&[Has::KeepsMana]) {
            let Ability::KeepsMana { who, kinds, becomes } = w.ability else { continue };
            if (kinds.is_empty() || kinds.contains(&m.kind))
                && self.ref_players(who, &w.scope()).contains(&p)
            {
                match becomes {
                    Some(kind) => change = change.or(Some(*kind)),
                    None => kept = true,
                }
            }
        }
        if let Some(kind) = change.filter(|_| !kept) {
            m.kind = kind;
        }
        (kept || change.is_some()).then_some(m)
    }
    /// This player loses their unspent mana, all of it or what isn't kept as this step ends.
    pub(crate) fn empty_mana(&self, player: PlayerId, after: Option<Step>) -> Vec<Event> {
        let mut out = vec![Event::EmptyMana { player, after }];
        let burns = self.working(&[Has::ManaBurns]).any(|w| match w.ability {
            Ability::ManaBurns(who) => self.ref_players(who, &w.scope()).contains(&player),
            _ => false,
        });
        if burns {
            let lost = |m: &&Mana| {
                after.is_none_or(|step| self.mana_after(player, (*m).clone(), step).is_none())
            };
            let amount = self.player(player).mana.iter().filter(lost).count() as u32;
            let lose =
                Event::LoseLife { player, amount, damage: false, paid: false, radiation: false };
            out.extend((amount > 0).then_some(lose));
        }
        out
    }
    /// Only the player who does it knows which card is where, so they become new objects
    /// to everybody else, as when shuffling.
    fn arrange(&mut self, player: PlayerId, by: PlayerId, cards: &[ObjId]) {
        // Everybody can follow which card is which. [CR 404.2]
        if cards.first().is_some_and(|c| self.obj(*c).zone == Zone::Graveyard) {
            let graveyard = &mut self.players[player.index()].graveyard;
            graveyard.retain(|c| !cards.contains(c));
            return graveyard.extend(cards.iter().rev());
        }
        let library = &mut self.players[player.index()].library;
        library.retain(|c| !cards.contains(c));
        for old in cards.iter().rev() {
            let o = self.obj(*old).clone();
            self.objects.retain(|o| o.id != *old);
            let id = self.new_id();
            self.objects.insert(Object { id, known_by: PlayerSet::one(by), ..o });
            self.players[player.index()].library.push(id);
        }
    }

    pub(crate) fn show(&mut self, cards: &[ObjId], to: PlayerSet) {
        for id in cards {
            let o = self.objects.aside(*id);
            o.known_by = o.known_by.or(to);
        }
    }
    /// Reveal what is played with revealed. Not while something is being cast or
    /// activated. [CR 401.5, 601.2i]
    pub(crate) fn show_what_is_open(&mut self) {
        // [CR 401.5]
        let busy = |f: &Frame| match f {
            Frame::Announce(_) => true,
            Frame::Run(r) => r.is_special_action(),
            _ => false,
        };
        if self.frames.iter().any(busy) {
            return;
        }
        let mut open: Vec<ObjId> = vec![];
        for (mut what, to) in self.open_to() {
            if self.apnap().all(|p| to.contains(p)) {
                let now: Vec<_> = what.iter().map(|o| self.revealed_again(*o)).collect();
                if now != what {
                    self.apply_layers();
                }
                open.extend(&now);
                what = now;
            }
            self.show(&what, to);
        }
        for i in 0..self.players.len() {
            let mut tops = std::mem::take(&mut self.players[i].tops);
            let own = |o: &&ObjId| self.obj(**o).zone == Zone::Library;
            let mine = |o: &&ObjId| self.obj(**o).owner.index() == i;
            let now: Vec<_> = open.iter().filter(own).filter(mine).copied().collect();
            tops.retain(|(o, _)| self.present(*o).is_some());
            tops.iter_mut().for_each(|(o, covered)| *covered = !now.contains(o));
            let new: Vec<_> =
                now.into_iter().filter(|o| tops.iter().all(|(t, _)| t != o)).collect();
            tops.extend(new.into_iter().map(|o| (o, false)));
            self.players[i].tops = tops;
        }
    }
    /// What this card is if it is revealed on top of a library now: another object if it had been
    /// before, and then no longer was. [CR 401.6]
    fn revealed_again(&mut self, card: ObjId) -> ObjId {
        let o = self.obj(card);
        let tops = &self.player(o.owner).tops;
        if o.zone != Zone::Library || !tops.contains(&(card, true)) {
            return card;
        }
        self.move_object(&mut Move::new(card, Zone::Library, MoveCause::Effect)).unwrap_or(card)
    }

    /// Who can protect a battle that `you` control. [CR 310.9a, 310.12a]
    pub(crate) fn protectors(&self, battle: &Chars, you: PlayerId) -> Vec<PlayerId> {
        let near = |p: &PlayerId| self.in_range(you, (*p).into());
        if battle.is_siege() { self.opponents_of(you).filter(near).collect() } else { vec![you] }
    }

    /// The permanents that these events take from the battlefield, as they are before that, and
    /// whether each is modified, and what is attached to it.
    fn leaving(&self, events: &[Event]) -> Vec<(ObjId, Object, bool, Vec<ObjId>)> {
        let moved = events.iter().flat_map(|e| match e {
            Event::Move(m) => [Some(m.obj), m.melds].into_iter().flatten().collect(),
            Event::Leave { players, .. } => {
                let theirs = |o: &&ObjId| players.contains(&self.obj(**o).owner);
                self.battlefield.iter().filter(theirs).copied().collect()
            }
            _ => vec![],
        });
        let there = moved.filter(|o| self.obj(*o).zone == Zone::Battlefield);
        there.map(|o| (o, self.obj(o).clone(), self.is_modified(o), self.attached_to(o))).collect()
    }

    /// The damage beyond what these permanents could take, before it is dealt.
    // [CR 120.10, 702.2c]
    fn excess(&self, events: &[Event]) -> Vec<Event> {
        let mut dealt: Vec<(ObjId, u32, bool, bool)> = vec![];
        for e in events {
            let Event::Damage { source, target: Entity::Object(o), amount, combat } = e else {
                continue;
            };
            let deathtouch = self.chars(*source).has(Keyword::Deathtouch);
            match dealt.iter_mut().find(|d| d.0 == *o) {
                Some(d) => (d.1, d.2) = (d.1 + amount, d.2 || deathtouch),
                None => dealt.push((*o, *amount, deathtouch, *combat)),
            }
        }
        let beyond = |(obj, dealt, deathtouch, combat): (ObjId, u32, bool, bool)| {
            let amount = dealt.saturating_sub(self.can_take(obj, deathtouch)?);
            (amount > 0).then_some(Event::Excess { obj, amount, combat })
        };
        dealt.into_iter().filter_map(beyond).collect()
    }
    /// The most damage that isn't excess damage. The least of these for something with
    /// several of the types. [CR 120.4a, 120.10]
    pub(crate) fn can_take(&self, obj: ObjId, deathtouch: bool) -> Option<u32> {
        let c = self.chars(obj);
        let of = |t, n: Option<i32>| c.is(t).then_some(n.unwrap_or(0).max(0) as u32);
        let toughness = c.is(CardType::Creature).then(|| self.lethal_to(obj)).map(|n| {
            let left = n.saturating_sub(self.obj(obj).damage);
            if deathtouch { left.min(1) } else { left }
        });
        let others = [of(CardType::Planeswalker, c.loyalty), of(CardType::Battle, c.defense)];
        toughness.into_iter().chain(others.into_iter().flatten()).min()
    }

    /// A creature becomes an attacker. [CR 508.1k, 508.4]
    pub(crate) fn now_attacks(&mut self, obj: ObjId, target: Entity, blocked: Option<bool>) {
        let Some(defender) = self.defended_by(target) else { return };
        let walker = self.is_walker(target);
        let target = Some(target);
        self.turn.fought = true;
        self.turn.attackers.push(Attacker {
            obj,
            target,
            defender,
            walker,
            blocked,
            blockers: vec![],
            blocked_by: vec![],
            blocked_anyway: false,
            band: None,
        });
        self.turn.defenders.extend(target.map(|t| (obj, defender, t)));
    }
    pub(crate) fn is_walker(&self, e: Entity) -> bool {
        e.object().is_some_and(|o| self.chars(o).is(CardType::Planeswalker))
    }
    /// It leaves the battlefield. What it was doing is still known. [CR 506.4, 603.10a, 608.2h]
    fn fall(&mut self, id: ObjId) {
        let turn = &mut self.turn;
        let attacks = turn.attackers.iter().any(|a| a.obj == id);
        let blocks = turn.blockers.contains(&id);
        // What left at the same time was there with it. [CR 506.5]
        let first = turn.falling;
        if attacks && turn.attackers.len() == 1 && first.attackers == 0
            || blocks && turn.blockers.len() == 1 && first.blockers == 0
        {
            turn.fell_alone.push(id);
        }
        turn.falling.attackers += u32::from(attacks);
        turn.falling.blockers += u32::from(blocks);
        turn.fell_attacking.extend(turn.attackers.iter().filter(|a| a.obj == id).cloned());
        turn.fell_blocking.extend(turn.blockers.contains(&id).then_some(id));
        self.remove_from_combat(id);
    }
    /// [CR 506.4, 506.4c]
    pub(crate) fn remove_from_combat(&mut self, id: ObjId) {
        self.in_each_turn(|turn| {
            turn.attackers.retain(|a| a.obj != id);
            turn.blockers.retain(|b| *b != id);
            for a in &mut turn.attackers {
                a.blockers.retain(|b| *b != id);
                a.target.take_if(|t| *t == id.into());
            }
        });
    }

    /// [CR 104.2a, 104.2c, 104.3g, 104.4a, 104.4d, 104.4g]
    fn check_game_over(&mut self) {
        if self.result.is_some() || self.players.iter().all(Player::is_playing) {
            return;
        }
        let mut left = self.players_from(PlayerId(0));
        let result = match left.next() {
            None => GameResult::Draw,
            Some(p) if left.any(|q| self.are_opponents(p, q)) => return,
            Some(p) => self.won_by(p),
        };
        drop(left);
        self.result = Some(result);
        self.win_ante();
    }
}

pub(crate) fn simple_move(obj: ObjId, to: Zone, cause: MoveCause) -> Event {
    Event::Move(Move::new(obj, to, cause))
}

/// The same to pay a cost. [CR 118.1]
pub(crate) fn paid_with(obj: ObjId, to: Zone, cause: MoveCause) -> Event {
    Event::Move(Move { as_cost: true, ..Move::new(obj, to, cause) })
}

/// How something enters combat other than by being declared. `None` inside until it has
/// been chosen.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Joins {
    Attack(Option<Entity>),
    /// That player or a planeswalker they control, still to be chosen.
    AttackNear(PlayerId),
    /// Not at all: it is only created for that player. [CR 702.141a]
    For(PlayerId),
    Block {
        attacker: Option<ObjId>,
        /// Whether the attacker wasn't blocked, and the blocker not blocking, before.
        /// Filled in when the event is committed.
        unblocked: bool,
        fresh: bool,
    },
}

/// What lets a player play a card, where several effects would.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct ThanksTo {
    /// The lasting effects, by their timestamps.
    pub(crate) effects: Vec<u64>,
    /// See `Game::allows_any_mana`, `Game::allows_colorless`, and `Game::allows_snow`. [CR 609.4b]
    pub(crate) any_mana: Option<bool>,
    pub(crate) colorless: bool,
    pub(crate) snow: bool,
}

/// See [`Event::Move`].
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Move {
    pub obj: ObjId,
    pub to: Zone,
    /// To the bottom of the library instead of the top.
    pub bottom: bool,
    /// So many cards from the top, counting from 1; 0 is the same as 1. [CR 401.7]
    #[serde(default, skip_serializing_if = "crate::card::is_zero")]
    pub nth: u32,
    /// Among others in a random order, so nobody knows which card is which.
    pub random: bool,
    /// Which effects let the player play it, if it matters: only they are used. [CR 400.7h, 601.3]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub thanks_to: Option<Box<ThanksTo>>,
    /// Who will control it, on the battlefield or the stack.
    pub controller: Option<PlayerId>,
    /// It enters the battlefield tapped. [CR 110.5b]
    pub tapped: bool,
    /// What it enters the battlefield attached to. [CR 303.4]
    pub attached: Option<Entity>,
    /// "With a +1/+1 counter on it." [CR 122.6]
    #[serde(default, skip_serializing_if = "Counters::is_empty")]
    pub counters: Counters,
    /// Who will protect a battle. [CR 310.9a]
    pub protector: Option<PlayerId>,
    /// It enters the battlefield attacking or blocking.
    pub joins: Option<Joins>,
    /// The effect that says what it is from the start. [CR 611.2e]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub being: Option<Box<Lasting>>,
    /// It is face down in its new zone. [CR 406.3, 708.3, 708.4]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub face_down: Option<FaceDown>,
    /// What it is there: see `Object::side`. [CR 709.3a, 712.8a, 712.11a]
    #[serde(default, skip_serializing_if = "is_ordinary")]
    pub side: u8,
    /// It is flipped there. [CR 710.2]
    #[serde(default, skip_serializing_if = "crate::card::is_false")]
    pub flipped: bool,
    /// It becomes a bestowed Aura spell. [CR 702.103b]
    #[serde(default, skip_serializing_if = "crate::card::is_false")]
    pub bestowed: bool,
    /// What it haunts or is encoded on in exile. [CR 702.55a, 702.99a]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tied: Option<ObjId>,
    /// The name of the card for which it is set aside before the game. [CR 607.2n]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub set_aside: Option<Arc<str>>,
    /// If several cards represent it, where those of them go that are commanders. [CR 903.9c]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub leaders_to: Option<Zone>,
    pub cause: MoveCause,
    /// Who picked it, if somebody did.
    pub by: Option<PlayerId>,
    /// Who controls the spell or ability that has a player discard it, or that destroys or
    /// exiles it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub caused_by: Option<PlayerId>,
    /// Whom an effect has put it onto the battlefield. [CR 110.2a]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub put_by: Option<PlayerId>,
    /// It pays a cost, so that no spell or ability has done it. [CR 118.1]
    #[serde(default, skip_serializing_if = "crate::card::is_false")]
    pub as_cost: bool,
    /// "Only creatures can be enchanted this way": what an Aura that enters can enchant.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub onto: Option<Arc<[Filter]>>,
    /// It goes onto the stack as a copy of this spell, which has left it. [CR 707.2, 707.10]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub as_spell: Option<ObjId>,
    /// It is revealed, so that everybody knows which card it is even in a hidden zone.
    pub shown: bool,
    /// What its abilities know from the start: see `Links`.
    #[serde(default, skip_serializing_if = "Slots::is_empty")]
    pub remembers: Slots,
    /// The new object. Filled in when the event is committed, or before if there is an
    /// `entry`.
    pub became: Option<ObjId>,
    /// The other new objects, if several cards represented it. [CR 713.8]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub also: Vec<ObjId>,
    /// Which of those cards keeps the stickers that are on it, as what it was before. [CR 123.5c]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stickers_to: Option<ObjId>,
    /// In which order those cards are put there, as what they were before. [CR 713.8a, 713.8b]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub order: Vec<ObjId>,
    /// Where the cards in a merged token go instead. [CR 731.3e]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cards_to: Option<Zone>,
    /// This enters the battlefield together with it, as one permanent. [CR 701.42a, 713.6]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub melds: Option<ObjId>,
    /// What effects have made of how it enters the battlefield, if there can be any.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub entry: Option<Box<Entry>>,
}

/// How something enters the battlefield, apart from what is said about every such move. What
/// it would be there is an object of its own before it is one: it has "departed", so
/// that nothing counts it, and has the id that the permanent will have.
/// [CR 614.12]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Entry {
    pub id: ObjId,
    /// Its copiable values, if effects have changed them. `since` is the timestamp of that.
    pub copy: Option<Arc<Chars>>,
    /// How long it has those, if that isn't as long as it is there. [CR 611.2]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) lasts: Option<Lasts>,
    /// It enters with these, and with these because of what comes after "except" in the last
    /// copy effect. [CR 707.9e]
    pub counters: Counters,
    pub with_copy: Counters,
    /// What the last copy effect does afterwards. [CR 707.9g]
    pub(crate) then: Option<Aftermath>,
    /// Who controls a token instead of who creates it.
    pub under: Option<PlayerId>,
    /// [CR 723.3a]
    #[serde(default, skip_serializing_if = "crate::card::is_false")]
    pub prepared: bool,
}

impl Move {
    pub(crate) fn new(obj: ObjId, to: Zone, cause: MoveCause) -> Self {
        Move {
            obj,
            to,
            bottom: false,
            nth: 0,
            controller: None,
            tapped: false,
            counters: Counters::new(),
            attached: None,
            protector: None,
            tied: None,
            set_aside: None,
            bestowed: false,
            random: false,
            joins: None,
            being: None,
            thanks_to: None,
            leaders_to: None,
            face_down: None,
            side: 0,
            flipped: false,
            cause,
            by: None,
            caused_by: None,
            put_by: None,
            as_cost: false,
            onto: None,
            as_spell: None,
            shown: false,
            remembers: Slots::new(),
            became: None,
            also: vec![],
            order: vec![],
            stickers_to: None,
            cards_to: None,
            melds: None,
            entry: None,
        }
    }
    pub(crate) fn controlled(self, by: PlayerId) -> Self {
        Move { controller: Some(by), ..self }
    }
    /// Who puts it onto the battlefield: whoever plays a land, controls the spell that becomes a
    /// permanent, or is told to by an effect. Nobody does if it is only back because a time is
    /// over. [CR 110.2a, 305.1, 608.3a, 610.3]
    pub(crate) fn putter(&self) -> Option<PlayerId> {
        match self.cause {
            _ if self.to != Zone::Battlefield => None,
            MoveCause::PlayLand | MoveCause::Resolve => self.controller,
            _ => self.put_by,
        }
    }
}

/// Moves are carried out in list order, so these are put in the order chosen.
fn sort_moves(events: &mut [Event], chosen: &[ObjId]) {
    let rank = |e: &Event| match e {
        Event::Move(Move { obj, .. }) | Event::Attach { obj, .. } => {
            chosen.iter().position(|c| c == obj)
        }
        _ => None,
    };
    let mut sorted: Vec<Event> = events.iter().filter(|e| rank(e).is_some()).cloned().collect();
    sorted.sort_by_key(|e| rank(e));
    let mut sorted = sorted.into_iter();
    for e in events.iter_mut().filter(|e| rank(e).is_some()) {
        *e = sorted.next().unwrap();
    }
}

fn is_ordinary(side: &u8) -> bool {
    *side == 0
}

/// What gets a new timestamp by entering the battlefield or becoming attached, if it exists
/// already, and who controls it then. [CR 613.7d, 613.7e]
fn arrival(g: &Game, e: &Event) -> Option<(Option<ObjId>, PlayerId)> {
    match e {
        Event::Move(m) if m.to == Zone::Battlefield => Some((Some(m.obj), m.controller?)),
        Event::CreateToken { by, entry, .. } => {
            Some((None, entry.as_ref().and_then(|x| x.under).unwrap_or(*by)))
        }
        Event::Attach { obj, .. } => Some((Some(*obj), g.present(*obj)?.controller?)),
        _ => None,
    }
}

/// Objects with continuous effects that enter the battlefield or become attached under this
/// player's control, and what they are there, perhaps a copy of something. [CR 613.7m, 707.5]
fn arriving_with_effects<'a>(
    g: &'a Game,
    events: &[Event],
    p: PlayerId,
) -> Vec<(ObjId, &'a Chars)> {
    let one = |e: &Event| {
        let (obj, by) = arrival(g, e)?;
        let c: &Chars = match e {
            Event::Move(m) if m.face_down.is_some() => return None,
            Event::Move(m) => g.face_up_chars(g.obj(m.entry.as_ref().map_or(m.obj, |x| x.id))),
            _ => g.chars(obj?),
        };
        obj.filter(|_| by == p && c.has_statics()).map(|o| (o, c))
    };
    events.iter().filter_map(one).collect()
}

/// Objects these events put into one player's graveyard.
fn to_graveyard(g: &Game, events: &[Event], owner: PlayerId) -> Vec<ObjId> {
    events
        .iter()
        .filter_map(|e| match e {
            Event::Move(m) if m.to == Zone::Graveyard && g.obj(m.obj).owner == owner => {
                Some(g.each_part(m.obj))
            }
            _ => None,
        })
        .flatten()
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{game::GameBuilder, state::GameResult};

    // [CR 104.3f]
    #[test]
    fn winning_and_losing_at_once() {
        let new = || {
            let b = GameBuilder::new(Config::default(), 2);
            b.start_at(PlayerId(0), Step::Upkeep, 5).build().unwrap()
        };
        let (win, lose) = (
            Event::WinGame { player: PlayerId(0) },
            Event::LoseGame { player: PlayerId(0), reason: LossReason::Effect },
        );
        for both in [vec![win.clone(), lose.clone()], vec![lose, win.clone()]] {
            let mut g = new();
            g.commit(both);
            assert_eq!(g.result(), Some(&GameResult::Win(PlayerId(1))));
        }
        let mut g = new();
        g.commit(vec![win]);
        assert_eq!(g.result(), Some(&GameResult::Win(PlayerId(0))));
    }
}
