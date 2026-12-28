//! Card definitions: what is printed on a card, and the ability language.
//!
//! These types *are* the card file format (see docs/CARD_FORMAT.md). Everything
//! here is immutable data; nothing refers to a running game.

pub use crate::keywords::{Keyword, Named};
use crate::stickers::StickerKind;
use crate::{
    actions::Act,
    state::{Step, Zone},
    token::Token,
    types::{
        CardType, CardTypes, Color, ColorSet, CounterKind, Designation, ManaCost, ManaType,
        Subtype, SubtypeKind, Supertype, Supertypes, TimeOfDay, Title,
    },
    view::AbilityId,
    words::{Word, WordKind},
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

/// One card as printed. Fields that are absent on the card are left out.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CardDef {
    pub name: Arc<str>,
    /// Absent means "no mana cost", which is unpayable. [CR 118.6, 202.1b]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub mana_cost: Option<ManaCost>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub color_indicator: Option<ColorSet>,
    #[serde(default, skip_serializing_if = "Supertypes::is_empty")]
    pub supertypes: Supertypes,
    pub types: CardTypes,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub subtypes: Vec<Subtype>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub abilities: Vec<Ability>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub power: Option<i32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub toughness: Option<i32>,
    /// [CR 306.5a, 209.1]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub loyalty: Option<i32>,
    /// [CR 310.4a, 210.1]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub defense: Option<i32>,
    /// What else is printed on it, if it is more than one ordinary face.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub other: Option<Box<Other>>,
    /// The name of the original printing, if this one's name is interchangeable with that.
    /// [CR 201.3, 201.3c]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub same_as: Option<Arc<str>>,
    /// The numbers that are lit up on an Attraction card. Cards with the same name can have
    /// different ones: this lists what there is, and the card has the first of them. [CR 718.1]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub lights: Vec<Vec<u8>>,
    /// How many colors are to be circled on it as a deck is made. [CR 207.5]
    #[serde(default)]
    pub circles: usize,
    /// Those that have been, for a card in a deck: "Cryptic Spires (W U)". [CR 207.5]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub circled: Vec<Color>,
    /// Of a vanguard. [CR 211.1]
    #[serde(default, skip_serializing_if = "is_unmodified")]
    pub hand_modifier: i32,
    /// [CR 212.1]
    #[serde(default, skip_serializing_if = "is_unmodified")]
    pub life_modifier: i32,
}
impl CardDef {
    /// It has an Astrotorium card back. [CR 718.1, 718.6]
    pub fn is_attraction(&self) -> bool {
        self.subtypes.iter().any(|s| s.name() == "Attraction")
    }
}

/// Another set of characteristics on the same card.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Other {
    /// The back face of a nonmodal double-faced card. [CR 712.2]
    Back(CardDef),
    /// The back face of a modal double-faced card. [CR 712.3]
    Modal(CardDef),
    /// The Adventure of an adventurer card: subtype and all. [CR 716.2]
    Adventure(CardDef),
    /// The Omen of an omen card. [CR 721.2]
    Omen(CardDef),
    /// The prepare spell of a preparation card. [CR 723.2]
    Prepare(CardDef),
    /// The right half of a split card. The rest of the definition is the left half. [CR 709.1]
    Split(CardDef),
    /// One card of a meld pair, with the name of its counterpart. One of the two also says what they
    /// are together. [CR 713.1, 713.1a]
    Meld {
        with: Arc<str>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        into: Option<CardDef>,
    },
    /// The bottom half of a flip card, without its color and mana cost. [CR 710.1b, 710.1c]
    Flip(CardDef),
    /// The right half of a split card with a shared type line, such as a Room. [CR 709.5]
    Room(CardDef),
    /// What a prototype card has instead if it is cast prototyped. [CR 719.2, 702.160a]
    Prototype { mana_cost: ManaCost, power: i32, toughness: i32 },
}
impl Other {
    /// The other face, half, or inset frame. A prototype is not a card in itself.
    pub fn def(&self) -> Option<&CardDef> {
        match self {
            Other::Back(c)
            | Other::Modal(c)
            | Other::Adventure(c)
            | Other::Omen(c)
            | Other::Prepare(c)
            | Other::Split(c)
            | Other::Flip(c)
            | Other::Room(c) => Some(c),
            Other::Meld { into, .. } => into.as_ref(),
            Other::Prototype { .. } => None,
        }
    }
}

/// The general categories of abilities. [CR 113.3]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Ability {
    /// What an instant or sorcery does when it resolves. [CR 113.3a]
    Spell(Arc<Body>),
    /// "[what] is a copy of the chosen creature", as that was when it was chosen: `slot` is
    /// linked to this by `Effect::RememberCopy` and `Link`. [CR 707.2c, 613.2a]
    IsCopy {
        what: Ref,
        slot: Slot,
    },
    /// A continuous effect on objects. [CR 604.2, 611.3]
    Static(Arc<Static>),
    /// A characteristic-defining ability: "[This]'s power is equal to". It works in every
    /// zone. [CR 604.3]
    Defines(Arc<Vec<Modify>>),
    /// "Enchant [what]", for an Aura. With several, all of them count.
    /// [CR 303.4, 702.5a, 702.5c]
    Enchant(Vec<Filter>),
    /// "You can't choose [something that isn't what] as this spell's target as you cast it", for an
    /// Aura. It matters neither as it resolves nor when its target is changed. [CR 303.4a, 601.2c]
    EnchantAsCast(Vec<Filter>),
    /// "Lethal damage dealt to [what] is determined by their power rather than their toughness":
    /// at least 1. [CR 120.4a, 510.1c, 704.5g]
    LethalByPower(Vec<Filter>),
    /// "For each generic mana in this spell's total cost, you may [tap one of these] rather
    /// than pay that mana." Applies once the total cost is known. [CR 702.51b, 702.126b, 702.66b]
    PayInstead {
        /// Exile them rather than tap them.
        #[serde(default)]
        exile: bool,
        what: Vec<Filter>,
        /// For each colored mana one of that color as well.
        #[serde(default)]
        colored: bool,
        /// Those used are stored in this slot of the spell. [CR 702.51c]
        #[serde(default)]
        slot: Option<Slot>,
    },
    /// "As an additional cost to cast this spell, ..." [CR 118.8, 202.4]
    AdditionalCost(Vec<Cost>),
    /// "You may pay [cost] as you cast this spell"; whether that was done is asked
    /// with `Condition::Paid(name)`. [CR 118.8b]
    OptionalCost {
        name: Slot,
        cost: Vec<Cost>,
        /// It may be paid any number of times.
        #[serde(default)]
        repeat: bool,
    },
    /// "Splice onto [onto] [cost]": it may be revealed from the hand to add its text to a spell
    /// like this. It can't have modes. [CR 702.47a]
    Splice {
        onto: Vec<Filter>,
        cost: Vec<Cost>,
    },
    /// "You may choose all modes of this spell instead of just the number specified." Whether
    /// that was done is asked with `Condition::Paid(name)`. [CR 702.42a]
    AllModes {
        name: Slot,
    },
    /// "[If only_if,] you may [cost] rather than pay this spell's mana cost." An
    /// empty cost is "without paying its mana cost". [CR 118.9]
    AlternativeCost {
        cost: Vec<Cost>,
        /// Whether it was paid is asked with `Condition::Paid(name)`.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        name: Option<Slot>,
        #[serde(default)]
        only_if: Option<Condition>,
        /// "You may cast this card converted": with its back face up, and only for this.
        /// [CR 702.162a, 712.8a]
        #[serde(default, skip_serializing_if = "is_false")]
        transformed: bool,
        /// "Spend only mana produced by [Treasures] to cast it this way." It needs a `name`.
        /// [CR 106.3, 106.6]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        only_from: Vec<Filter>,
    },
    /// "Any time [only_if] and you don't have [this], you get it for the rest of the game."
    /// [CR 702.131b, 702.195a]
    AnyTime {
        only_if: Condition,
        get: Designation,
    },
    /// "You can't enter this dungeon unless you 'venture into [its type]'."
    OnlyByType,
    /// Only in the definition of a keyword: what the card says after it.
    Given,
    /// Only in the definition of a keyword: all abilities printed below it.
    Below,
    /// "Morph [cost]", or if `mega`, "megamorph [cost]": you may cast this card face down
    /// as a 2/2 creature for {3}, and turn it face up for its morph cost. If `disguise`,
    /// "disguise [cost]": the same, but it has ward {2} face down.
    /// [CR 702.37a, 702.37b, 702.168a]
    Morph {
        cost: Vec<Cost>,
        #[serde(default)]
        mega: bool,
        #[serde(default, skip_serializing_if = "is_false")]
        disguise: bool,
    },
    /// "[Those] cost {1} less to cast." [CR 601.2f]
    CostChange(Arc<CostChange>),
    /// "[If only_if,] [something] can't [happen]." It says nothing about gaining
    /// and losing abilities. [CR 101.2, 101.2a, 614.17]
    Cant {
        what: Cant,
        #[serde(default)]
        only_if: Option<Condition>,
        /// "Any player may pay [cost] for that player to ignore this effect until end
        /// of turn." [CR 116.2d]
        #[serde(default)]
        unless_paid: Option<Vec<Cost>>,
        /// "That creature's controller may": only they.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        paid_by: Option<Box<Ref>>,
        /// `Stack` if it only works while this is a spell. [CR 702.61a]
        #[serde(default = "battlefield", skip_serializing_if = "is_battlefield")]
        zone: Zone,
    },
    /// "If [something] would [happen], [something else] instead", "prevent all damage that
    /// would be dealt to". [CR 614.1, 615.1]
    Replace(Arc<Replace>),
    /// "[Something] attacks or blocks if able [if only_if]." [CR 508.1d, 509.1c]
    Must {
        what: Must,
        #[serde(default)]
        only_if: Option<Condition>,
    },
    /// "[what] can't attack [whom] unless their controller pays [cost] [for each of
    /// `times`]." [CR 508.1d, 508.1h]
    AttackCost {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        whom: Option<Ref>,
        cost: Vec<Cost>,
        #[serde(default = "value_one")]
        times: Value,
        #[serde(default)]
        only_if: Option<Condition>,
    },
    /// "You may [cost] as [this] attacks. When you do, [body]", such as "you may exert this
    /// creature as it attacks". [CR 508.1g, 603.11, 607.2h, 701.43d]
    MayAsAttacks {
        cost: Vec<Cost>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        only_if: Option<Condition>,
        #[serde(default)]
        body: Arc<Body>,
    },
    /// "You may reveal this card from your hand as you draw it if it's the first card you've
    /// drawn this turn. When you reveal this card this way, [body]". [CR 121.9, 702.94a]
    MayRevealAsDrawn(Arc<Body>),
    /// "Reveal the first card you draw each turn. Whenever you reveal a [what] card this way,
    /// [body]". That card is `Triggering`. [CR 603.11, 607.2h]
    RevealsFirstDrawn {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        body: Arc<Body>,
        /// "You may reveal the first card you draw each turn as you draw it."
        #[serde(default, skip_serializing_if = "is_false")]
        may: bool,
    },
    /// "[who] reveals each card they draw." [CR 121.9, 701.20a]
    RevealsDrawn(Ref),
    /// "You draw cards from the bottom of your library rather than the top." [CR 121.1]
    DrawsFromBottom,
    /// "After you roll a die, you may [cost]. If you do, increase or decrease the result by 1",
    /// or reroll it, and others with it. [CR 706.2, 706.2a, 706.2b]
    AfterRoll {
        cost: Vec<Cost>,
        #[serde(default, skip_serializing_if = "is_false")]
        reroll: bool,
        /// "Only once each turn".
        #[serde(default, skip_serializing_if = "is_false")]
        once: bool,
    },
    /// "If you would roll one or more [six]-sided dice, instead roll them and you may exchange one
    /// result with this creature's base power or base toughness." [CR 706.2, 701.12g]
    ExchangesRoll {
        sides: u32,
    },
    /// "If you would roll one or more planar dice, instead roll that many planar dice plus one and
    /// ignore one." [CR 901.3a, 706.6]
    ExtraPlanarDie,
    /// "Attacking doesn't cause [what] to tap [if ...]." [CR 508.1f]
    AttacksUntapped {
        what: Vec<Filter>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        only_if: Option<Condition>,
    },
    /// "[what] can't block [whom] unless their controller pays [cost]."
    /// [CR 509.1c, 509.1d]
    BlockCost {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        whom: Vec<Filter>,
        cost: Vec<Cost>,
        #[serde(default = "value_one")]
        times: Value,
        #[serde(default)]
        only_if: Option<Condition>,
    },
    /// "[what] can block an additional [n] creatures", or any number of them if there is
    /// no `n`. [CR 509.1a]
    MoreBlocks {
        what: Vec<Filter>,
        #[serde(default)]
        n: Option<u32>,
        /// "For each ...".
        #[serde(default = "value_one")]
        times: Value,
    },
    /// "[what] can attack as though they didn't have defender." [CR 609.4]
    AttackAsThough {
        what: Vec<Filter>,
        lacks: Keyword,
        /// "Can attack [these players]".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        whom: Option<Ref>,
    },
    /// "[what] can block [whom] as though [they] had [keyword]". [CR 609.4]
    BlockAsThough {
        /// Any, if it names none.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        what: Vec<Filter>,
        whom: Vec<Filter>,
        /// Whether that is about the attackers and not the blockers.
        #[serde(default)]
        attackers: bool,
        keyword: Keyword,
        /// False for "didn't have".
        has: bool,
        /// Which landwalk it is about, if the keyword is `Landwalk` and it isn't any: "islandwalk"
        /// is `[Subtype("Island")]`. [CR 702.14a]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        land: Vec<Filter>,
    },
    /// "Tapped [creatures] can block as though they were untapped." [CR 509.1a, 609.4]
    BlockTapped(Vec<Filter>),
    /// "Rather than the attacking player, you assign the combat damage of each creature attacking
    /// you", divided among the creatures blocking it as you like. [CR 510.1c]
    AssignsForAttackers,
    /// "Damage [by these sources] is dealt as though its source had [has]". [CR 609.4]
    DamageAsThough {
        #[serde(default)]
        by: Vec<Filter>,
        has: Keyword,
        /// "To you": to anything, if there is nothing here.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        to: Vec<Filter>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        only_if: Option<Condition>,
    },
    /// "[what] with [lacks] can be the targets of spells and abilities you control as though they
    /// didn't have [lacks]", hexproof or shroud. [CR 609.4, 702.11e]
    TargetAsThough {
        what: Vec<Filter>,
        lacks: Keyword,
        /// Whose spells and abilities, if not only yours.
        #[serde(default = "you", skip_serializing_if = "is_you")]
        by: Ref,
    },
    /// "[who] has [these abilities]", such as "you have hexproof". `This` in them is that player.
    /// [CR 702.11c, 702.16b, 702.18a]
    PlayersHave {
        #[serde(default = "you")]
        who: Ref,
        have: Vec<Ability>,
        #[serde(default)]
        only_if: Option<Condition>,
    },
    /// "If damage dealt to [what] would result in all loyalty counters on it being removed, instead
    /// all but one of those counters are removed." [CR 120.3c, 614.1a]
    KeepsLoyalty {
        what: Vec<Filter>,
        #[serde(default)]
        only_if: Option<Condition>,
    },
    /// "You may have [what] assign its combat damage as though it weren't blocked."
    /// [CR 510.1c]
    AssignsAsUnblocked(Vec<Filter>),
    /// "You may have [what] assign its combat damage to a creature defending player controls", if it
    /// is unblocked. If it is `divided`, "divided as you choose among defending player and/or any
    /// number of creatures they control", blocked or not. [CR 510.1c]
    AssignsElsewhere {
        what: Vec<Filter>,
        #[serde(default, skip_serializing_if = "is_false")]
        divided: bool,
    },
    /// "[what] are colorless sources of damage." Their color stays what it is for everything else.
    /// [CR 609.7]
    ColorlessSources(Vec<Filter>),
    /// "Each player chooses one of these types during their untap step. That player can untap only
    /// permanents of the chosen type this step." [CR 502.3]
    UntapsOneOf {
        types: Vec<CardType>,
        #[serde(default)]
        only_if: Option<Condition>,
    },
    /// "[what] assigns combat damage equal to its toughness rather than its power", and
    /// "stations permanents using its toughness rather than its power". [CR 510.1a, 702.184c]
    UsesToughness {
        what: Vec<Filter>,
        to: Vec<PowerUse>,
    },
    /// "If its power is negative, [what] assigns combat damage as though its power were positive."
    /// [CR 510.1a, 609.4]
    AssignsNegative(Vec<Filter>),
    /// "Counters remain on [this] as it moves to any zone other than a player's hand or library."
    /// [CR 122.2]
    KeepsCounters,
    /// "Note the mana value of each card as it's put into exile", while this is on the battlefield.
    /// `Value::GreatestNoted` is the greatest one of this turn. [CR 202.3, 406.3a, 607.2d]
    NotesExiled,
    /// "If this card is in a graveyard, effects from spells named [name] count it as a card named
    /// [name]." `Filter::Named` in the text of such a spell finds it.
    CountsAs(Arc<str>),
    /// "[what] crews Vehicles as though its power were 2 greater." [CR 609.4, 702.122a]
    StrongerFor {
        #[serde(default = "itself")]
        what: Vec<Filter>,
        to: Vec<PowerUse>,
        by: Value,
    },
    /// "You may activate abilities of [what] as though those creatures had haste", and "[what] can
    /// attack as though it had haste". [CR 302.6, 609.4]
    AsThoughHaste {
        #[serde(default = "itself")]
        what: Vec<Filter>,
        to: Vec<HasteUse>,
        /// "Can attack your opponents and planeswalkers they control": only these, as in `AttackAsThough`.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        whom: Option<Ref>,
    },
    /// "Untap [what] during each other player's untap step." [CR 502.3]
    AlsoUntaps(Vec<Filter>),
    /// "During your untap step, as you untap your permanents, return [what] to its owner's hand",
    /// whether or not it can untap. [CR 502.3]
    ReturnsAsUntaps(Vec<Filter>),
    /// "You draw a card during each [opponent]'s draw step": as that player does, without a
    /// trigger. [CR 504.1]
    AlsoDraws {
        in_step_of: Ref,
    },
    /// "[Type]walk": it can't be blocked as long as the defending player controls a land
    /// like this. [CR 702.14a, 702.14c]
    Landwalk(Vec<Filter>),
    /// "If [when] causes a triggered ability of [of] to trigger, that ability triggers an
    /// additional time." Any cause will do if `when` is absent. [CR 603.2d]
    TriggersAgain {
        #[serde(default)]
        when: Option<When>,
        of: Vec<Filter>,
    },
    /// "[who] has no maximum hand size", or one that is larger, smaller, or some number.
    /// [CR 402.2]
    HandSize {
        who: Ref,
        to: HandSize,
    },
    /// "You may choose not to untap [what] during your untap step." [CR 502.3]
    MayStayTapped(Vec<Filter>),
    /// "You may play an additional land on each of your turns." [CR 305.2]
    MoreLands(u32),
    /// "You may activate the loyalty abilities of [what] twice each turn rather than only once."
    /// [CR 606.3]
    LoyaltyTwice(Vec<Filter>),
    /// "You may activate [its] loyalty abilities [n] more times this turn". [CR 606.3]
    LoyaltyMore {
        what: Vec<Filter>,
        n: u32,
    },
    /// "Creatures you control can boast twice during each of your turns rather than once": you can
    /// activate abilities of `what` with this word [n] more times each turn. [CR 602.5b]
    MoreActivations {
        what: Vec<Filter>,
        word: Keyword,
        #[serde(default = "one")]
        n: u32,
    },
    /// "If you would copy a spell one or more times, instead copy it that many times plus an
    /// additional time. You may choose new targets for the additional copy." [CR 707.10, 614.1a]
    MoreCopies,
    /// "You may pay [cost] rather than pay the equip cost of [an ability you activate]". What else
    /// belongs to cycling, that the card is discarded, stays. "The first equip ability you activate
    /// each turn" is asked in `only_if`. [CR 118.9, 602.2b]
    MayPayToActivate {
        of: Affected,
        cost: Vec<Cost>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        only_if: Option<Condition>,
    },
    /// "A player losing unspent mana causes that player to lose that much life." Said by several
    /// permanents, it is the same rule. [CR 106.4, 500.5]
    ManaBurns(Ref),
    /// "You don't lose unspent [green] mana as steps and phases end", or with `becomes`, "if you
    /// would lose unspent mana, that mana becomes colorless instead". [CR 106.4, 500.5]
    KeepsMana {
        who: Ref,
        /// Any, if it names none.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        kinds: Vec<ManaType>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        becomes: Option<ManaType>,
    },
    /// "[who] may pay [cost] rather than pay the mana cost for [what] spells they cast [from
    /// there]". Without paying is `[]`. `This` in the cost is the spell. [CR 118.9]
    MayPayFor {
        who: Ref,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        what: Vec<Filter>,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        from: Vec<Zone>,
        cost: Vec<Cost>,
        /// "Once during each of your turns, you may", used up by a spell cast for this cost.
        #[serde(default, skip_serializing_if = "is_false")]
        once: bool,
        /// Together with `once`: "once each turn", whoever's it is.
        #[serde(default, skip_serializing_if = "is_false")]
        any_turn: bool,
        /// What paying it is called: "if you cast a spell this way, you may cast it as though it had
        /// flash" is `AsThoughFlash` of `Spells(paid: ..)`.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        name: Option<Slot>,
    },
    /// "You may activate loyalty abilities of [what] on any player's turn any time you could cast an
    /// instant", still only once each turn. [CR 606.3]
    LoyaltyAsInstant(Vec<Filter>),
    /// "While voting, you get an additional vote", or "you may vote an additional time".
    /// [CR 701.38d]
    MoreVotes {
        #[serde(default)]
        may: bool,
    },
    /// "You choose how each player votes." Whether somebody votes an additional time is still up to
    /// them. Of several of these, the one from the latest effect counts. [CR 701.38a, 613.7]
    ChoosesVotes,
    /// "You may spend mana as though it were mana of any color to [of]", or of any type
    /// unless `colors_only`. For anything if `of` is absent. [CR 609.4b]
    AnyMana {
        #[serde(default)]
        of: Option<Affected>,
        #[serde(default)]
        colors_only: bool,
        /// "You may spend white mana as though": only mana of these types.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        spent: Vec<ManaType>,
        /// "As though it were red mana": of these types.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        like: Vec<ManaType>,
        /// "You may spend other mana only as though it were colorless mana."
        #[serde(default, skip_serializing_if = "is_false")]
        others_colorless: bool,
    },
    /// "Rather than pay {2} for each previous time you've cast this spell from the command zone this
    /// game, pay [cost] that many times." [CR 903.8]
    CommanderTax(Vec<Cost>),
    /// "You may pay [cost] rather than pay the echo cost for [of]." [CR 702.30a]
    MayPayEcho {
        of: Vec<Filter>,
        cost: Vec<Cost>,
    },
    /// "For each {B} in a cost, you may pay 2 life rather than pay that mana." [CR 118.9]
    LifeFor(Vec<Color>),
    /// "You may play lands from your graveyard", "You may cast creature spells from the
    /// top of your library": cards like this from this zone of yours. From a library,
    /// that is only the top card. [CR 601.3]
    MayPlayFrom {
        from: Zone,
        /// "From outside the game or from your graveyard": also from there.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        or_from: Option<Zone>,
        what: Vec<Filter>,
        /// "Each player may play lands and cast spells from among those cards": each of these, who
        /// is `You` in `what`. [CR 601.3]
        #[serde(default = "you", skip_serializing_if = "is_you")]
        who: Ref,
        /// "From any graveyard": whose cards. Theirs can be cast for their usual costs only, not
        /// for what they say themselves of being cast from there. [CR 601.3]
        #[serde(default = "you", skip_serializing_if = "is_you")]
        whose: Ref,
        /// "Using their [sneak] abilities": only for the alternative costs of this keyword.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        word: Option<Keyword>,
        /// "And mana of any type can be spent to cast those spells." [CR 609.4b]
        #[serde(default, skip_serializing_if = "is_false")]
        any_mana: bool,
        /// Together with `any_mana`: "as though it were mana of any color".
        #[serde(default, skip_serializing_if = "is_false")]
        colors_only: bool,
        /// "And you may spend mana from snow sources as though it were mana of any color to cast
        /// those spells." [CR 609.4b, 107.4h]
        #[serde(default, skip_serializing_if = "is_false")]
        snow_as_any: bool,
        /// "Once during each of your turns".
        #[serde(default, skip_serializing_if = "is_false")]
        once: bool,
        /// "Once each turn", with `once`.
        #[serde(default, skip_serializing_if = "is_false")]
        any_turn: bool,
        /// "If you cast a spell this way, pay [cost] rather than pay its mana cost". `This` in it is
        /// the spell. Lands are played as always. [CR 118.9]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        paying: Option<Vec<Cost>>,
        /// "You may cast spells ... by [cost] in addition to paying their other costs". Lands can't
        /// be played like this. [CR 118.8]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        plus: Vec<Cost>,
        /// "If you do, it gains [...]": the land, or the spell and the permanent it becomes. It
        /// lasts whatever happens to this. [CR 400.7b, 400.7i, 611.3d]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        gains: Vec<Modify>,
    },
    /// "You may play lands and cast spells from other players' [graveyards] as though those cards
    /// were in your [graveyard]": they still need something that says so there. [CR 609.4a]
    AsThoughOwn(Zone),
    /// "If you controlled a [Dragon] as you cast this spell": whether that was so when it had been
    /// cast. It is asked with `Condition::SoAsCast(name)`, of the spell or of the permanent that it
    /// became. A copy wasn't cast. [CR 601.2i, 707.10]
    NotesAsCast {
        name: Slot,
        only_if: Condition,
    },

    /// "Where X is the greatest power among creatures you controlled as you cast this spell": how
    /// much that was, for `Value::AsCast(name)`. 0 for a copy. [CR 601.2i, 707.10]
    NotesNumber {
        name: Slot,
        number: Value,
    },
    /// "Elemental spells you cast from your hand gain [evoke {4}] as you cast them." They keep it
    /// whatever happens to this. [CR 610.5, 601.2a]
    AsCast {
        of: Affected,
        gain: Vec<Modify>,
        /// "[Spells] you cast *have* convoke": only as long as this ability works, so not any more if
        /// what has it is sacrificed for mana before the spell is paid for. [CR 611.3a, 601.2g]
        #[serde(default, skip_serializing_if = "is_false")]
        meanwhile: bool,
    },
    /// "You may play [these cards]", which something has exiled. [CR 601.3]
    MayPlay(Arc<MayPlay>),
    /// "You control [who]", as long as something is so, or only "while they're searching their
    /// libraries". [CR 724.2]
    ControlPlayers {
        who: Ref,
        #[serde(default, skip_serializing_if = "is_false")]
        searching: bool,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        only_if: Option<Condition>,
    },
    /// "You choose which creatures attack", "you choose which creatures block this turn and how
    /// those creatures block": for each player. They still pay for it themselves.
    /// [CR 508.1, 509.1]
    ChoosesCombat {
        /// "The attacking player chooses".
        #[serde(default = "you", skip_serializing_if = "is_you")]
        who: Ref,
        #[serde(default, skip_serializing_if = "is_false")]
        attacks: bool,
        #[serde(default, skip_serializing_if = "is_false")]
        blocks: bool,
    },
    /// "Instead of declaring blockers, each defending player divides any number of creatures they
    /// control into a number of piles equal to the number of attacking creatures. Assign each pile to
    /// a different one of those at random. Each creature in a pile that can block that creature does
    /// so." [CR 509.1]
    BlocksInPiles,
    /// "Spend only [black] mana on X", for this spell or the abilities of this. [CR 107.3a, 601.2h]
    XOnly(ManaType),
    /// "Spend only black and/or red mana on X": of any of these types. [CR 107.3a]
    XOnlyAmong(Vec<ManaType>),
    /// "Spend only colored mana on X. No more than one mana of each color may be spent this way."
    /// [CR 107.3a]
    XOneOfEach,
    /// "Spend only mana produced by [creatures] to cast this spell": what produced it is like this,
    /// or was when it was last there. [CR 106.3, 601.2h]
    OnlyManaFrom(Vec<Filter>),
    /// "You can't spend mana to cast this spell." What pays for mana without being mana, such as
    /// convoke, still does. [CR 118.14, 601.2h]
    CastWithoutMana,
    /// "[This] can't have more than N [kind] counters on it." [CR 122.4]
    MaxCounters {
        kind: CounterKind,
        n: u32,
    },
    /// "You may cast this card from your graveyard [as long as ...]. Its owner may.
    /// [CR 113.6f, 604.6]
    MayCastFrom {
        zones: Vec<Zone>,
        /// "You may play this card": it can be a land. [CR 701.18b]
        #[serde(default, skip_serializing_if = "is_false")]
        play: bool,
        #[serde(default)]
        only_if: Option<Condition>,
        /// "By paying [cost] rather than its mana cost": only this way. [CR 118.9, 118.9a]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        paying: Option<Vec<Cost>>,
        /// "By [cost] in addition to paying its other costs". [CR 118.8]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        plus: Vec<Cost>,
        /// Whether it was cast like this is asked with `Condition::Paid(name)`.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        name: Option<Slot>,
        /// "You may cast this card transformed". [CR 702.146a, 712.8a]
        #[serde(default, skip_serializing_if = "is_false")]
        transformed: bool,
        /// "Using its [blitz] ability": only for the alternative costs of this keyword.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        word: Option<Keyword>,
    },
    /// "While you're searching your library, you may cast this card from your library."
    /// [CR 608.2g, 113.6e]
    CastWhileSearching,
    /// "Your devotion to each color and each combination of colors is increased by one."
    /// [CR 700.5a]
    MoreDevotion,
    /// "Play with the top card of your library revealed", "your opponents play with
    /// their hands revealed", or `to: You` for "you may look at ... any time".
    /// [CR 401.5]
    Shows {
        what: Ref,
        #[serde(default = "everybody")]
        to: Ref,
    },
    /// "If this card is in your opening hand, you may ..." [CR 103.6, 113.6b]
    OpeningHand(Arc<Body>),
    /// "Any time you could mulligan and this card is in your hand, you may ..." [CR 103.5b]
    CouldMulligan(Arc<Body>),
    /// "[As long as only_if,] you may activate [exhaust] abilities as though they haven't been
    /// activated." [CR 609.4, 702.177b]
    AsThoughUnused {
        word: Keyword,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        only_if: Option<Condition>,
    },
    /// "You may tap [lands you don't control] for mana. Spend this mana only [so]": their mana
    /// abilities with {T} can be activated. [CR 106.12]
    TapsForMana {
        what: Vec<Filter>,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        only: Vec<Spending>,
    },
    /// "Any time you have priority, you may [pay cost and do this]", without using the stack.
    /// [CR 116.2]
    Special(Arc<Special>),
    /// "You may [plot] these cards from [the top of your library]", as though they were in your
    /// hand. [CR 702.170f]
    SpecialFrom {
        word: Keyword,
        zone: Zone,
        what: Vec<Filter>,
    },
    /// It changes the rules for making decks, and does nothing in a game. [CR 113.6n]
    DeckRule(crate::decks::DeckRule),
    /// "Each blank roll of the planar die is a {CHAOS} roll." [CR 901.3a]
    BlankIsChaos,
    /// "You are the starting player." [CR 103.1c]
    StartingPlayer,
    /// "Your starting deck can't have [these]": while there are any in it, this can't be put into
    /// the command zone. [CR 905.4]
    DeckWithout(Vec<Filter>),
    /// "Your starting hand size is [five]." [CR 103.5]
    StartingHand(u32),
    /// "Before drawing your opening hand, [do this]." [CR 103.5]
    BeforeHand(Arc<Body>),
    /// "Draw an additional hand of [seven] cards as the game begins. Before taking mulligans,
    /// shuffle all but one of your hands into your library." [CR 103.5]
    ExtraHand(u32),
    /// "Hidden agenda", or "double agenda". What is chosen is `Chosen("name")`, and for the second one
    /// `Chosen("other name")`. [CR 702.106]
    HiddenAgenda {
        #[serde(default)]
        double: bool,
    },
    /// "Companion — Each [each] card in your starting deck is [is]." [CR 702.139a]
    Companion {
        #[serde(default)]
        each: Vec<Filter>,
        #[serde(default)]
        is: Vec<Filter>,
        /// "At least [twenty] cards more than the minimum deck size". [CR 100.2a, 100.2b, 903.5a]
        #[serde(default, skip_serializing_if = "is_zero")]
        larger: u32,
        /// "Each [each] card has a different name", "shares a card type".
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        together: Vec<Together>,
    },
    /// "Before you shuffle your deck to start the game, you may reveal this card from your deck and
    /// exile" so many of these "you drafted that aren't in your deck." [CR 607.2n]
    SetsAside {
        what: Vec<Filter>,
        #[serde(default = "one", skip_serializing_if = "is_one")]
        min: u32,
        /// Any number if it is `None`.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        max: Option<u32>,
    },
    /// "Cast this spell only [if ...]." [CR 601.3]
    CastOnlyIf(Condition),
    /// "[You] may cast [something] as though it had flash." [CR 601.3b]
    AsThoughFlash(Arc<AsThoughFlash>),
    Activated(Arc<Activated>),
    Triggered(Arc<Triggered>),
    /// An ability named by a word. [CR 702.1]
    Keyword(Keyword),
    /// One with a cost, a number, or a quality: "cycling {2}". [CR 702.1a]
    Named(Arc<Named>),
}

/// A replacement or prevention effect. In everything but `would`, `Triggering` is the object
/// that the event is about, `TriggeringPlayer` the player, `TriggeringOther` the other party,
/// and `TriggeringAmount` the amount, as for triggered abilities. [CR 614.1, 615.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Replace {
    pub would: Would,
    #[serde(default)]
    pub only_if: Option<Condition>,
    /// What happens to the event. Several things are done in this order.
    pub does: Vec<Instead>,
    /// "You may".
    #[serde(default)]
    pub may: bool,
    /// It is used up by this. Only if a resolving spell or ability creates it.
    #[serde(default)]
    pub next: Option<Next>,
    /// It works from every zone, not only from the battlefield: "put into a graveyard from
    /// anywhere". [CR 113.6]
    #[serde(default)]
    pub anywhere: bool,
    /// Where it works: also in a graveyard or on the stack, and then only there. [CR 113.6b]
    #[serde(default = "battlefield")]
    pub zone: Zone,
}

/// [CR 500.1]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Phase {
    Beginning,
    /// Either of them.
    Main,
    Combat,
    Ending,
}

/// How much a shield can take. [CR 614.3, 615.3]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Next {
    /// "The next time". With `Enter`, that is all that enter at the same time. [CR 615.8]
    Time,
    /// "The next [N] damage". [CR 615.7]
    Damage(Value),
}

/// An event that would happen.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Would {
    /// [what] would change zones: "die", "be put into a graveyard from anywhere".
    Move {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        from: Option<Zone>,
        #[serde(default)]
        to: Option<Zone>,
        /// "As it resolves", of an instant or sorcery. [CR 608.2n]
        #[serde(default)]
        resolving: bool,
        /// "If a player would discard [what]". [CR 701.9a]
        #[serde(default)]
        discard: bool,
        /// "If a spell or ability [they] control causes" that. Only of discarding.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        caused_by: Option<Ref>,
    },
    /// [what] would be destroyed. [CR 701.8]
    Destroy {
        what: Vec<Filter>,
        /// "As the result of an effect": not by a state-based action.
        #[serde(default)]
        by_effect: bool,
    },
    /// [by], or any source, would deal damage to [to], or to anything. [CR 609.7]
    Damage {
        #[serde(default)]
        by: Vec<Filter>,
        #[serde(default)]
        to: Vec<Filter>,
        /// "Combat damage", or "noncombat damage" if it is false.
        #[serde(default)]
        combat: Option<bool>,
        /// "If damage would be dealt to [to]" is about all that is dealt to it at the same
        /// time, and "if a source would deal damage" about that of each source. It matters if
        /// what happens doesn't depend on the amount. [CR 122.1c]
        #[serde(default)]
        whole: bool,
        /// "If a spell or ability that is [so] would cause a source to deal damage".
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        caused_by: Vec<Filter>,
    },
    /// One card. [CR 614.11]
    Draw {
        who: Ref,
        /// "Except the first one they draw in each of their draw steps".
        #[serde(default)]
        but_first: bool,
        /// "The first time they would draw a card each turn except" that one, which doesn't
        /// count as the first time.
        #[serde(default, skip_serializing_if = "is_false")]
        first_other: bool,
        /// "If a cycling ability of [this] would cause" it. The source of that ability, which is
        /// the cycled card, is `Triggering`.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        cycled: Option<Vec<Filter>>,
    },
    /// [who], or one of [what] that they control, would do this keyword action.
    Act {
        act: Act,
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
    },
    GainLife {
        who: Ref,
        /// "If a spell or ability would cause its controller to gain life". [CR 608.2c]
        #[serde(default, skip_serializing_if = "is_false")]
        by_own: bool,
    },
    LoseLife {
        who: Ref,
        /// "Damage that would reduce [their] life total". [CR 120.4c]
        #[serde(default)]
        from_damage: bool,
        /// "Lose life from radiation". [CR 729.1a]
        #[serde(default, skip_serializing_if = "is_false")]
        radiation: bool,
    },
    /// "If you would pay life". The amount is `Value::TriggeringAmount`. What happens instead
    /// still pays the cost. [CR 118.11, 119.4]
    PayLife {
        who: Ref,
    },
    /// "If you would lose the game". It doesn't apply to conceding. [CR 104.3a, 704.7]
    LoseGame {
        who: Ref,
    },
    /// Counters would be put on [on]. [CR 614.16]
    PutCounters {
        on: Vec<Filter>,
        #[serde(default)]
        kind: Option<CounterKind>,
        /// "If an effect would": not to pay a cost.
        #[serde(default)]
        by_effect: bool,
        /// "If it would enter with counters on it". [CR 122.6, 702.150a]
        #[serde(default, skip_serializing_if = "is_false")]
        entering: bool,
        /// "If [they] would put": whoever does it. [CR 614.16]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<Ref>,
    },
    /// One or more tokens would be created under the control of [who]. [CR 614.16]
    CreateTokens {
        who: Ref,
        /// "Creature tokens", as they are created: what continuous effects will do to them
        /// doesn't matter. [CR 701.7b]
        #[serde(default)]
        types: Vec<CardType>,
        /// "Clue, Food, or Treasure tokens": with one of these.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        subtypes: Vec<Subtype>,
    },
    /// [who] would draw at least that many cards at once: "two or more". Before any of the
    /// single draws. [CR 121.2a]
    DrawCards {
        who: Ref,
        at_least: u32,
    },
    /// [CR 701.17]
    Mill {
        who: Ref,
    },
    /// [who] would flip a coin, or with `first`, flip any for the first time in a turn. Of several
    /// flipped at once, each is such an event. [CR 705.1]
    FlipCoin {
        who: Ref,
        #[serde(default)]
        first: bool,
    },
    /// [who] would roll one or more dice. [CR 706.1]
    RollDice {
        who: Ref,
    },
    /// [who] would find a card while searching their library, there or in another zone.
    /// [CR 701.23]
    Find {
        who: Ref,
    },
    /// "If a spell or ability [they] control would counter" [what]. [CR 701.6a]
    Counter {
        what: Vec<Filter>,
        #[serde(default = "players")]
        by: Ref,
    },
    /// [who] would search a library. [CR 701.23f]
    Search {
        who: Ref,
    },
    /// Mana would be produced as [who] taps [from] for mana. [CR 106.12b]
    Mana {
        #[serde(default)]
        from: Vec<Filter>,
        #[serde(default = "players")]
        who: Ref,
        /// "For two or more mana".
        #[serde(default = "one")]
        at_least: u32,
    },
    /// Spells and abilities [who] controls would add mana, whether or not something is tapped for it.
    /// [CR 106.4, 106.3]
    AddsMana {
        #[serde(default = "you")]
        who: Ref,
    },
    /// [who] would begin a turn. Doing nothing instead is skipping it. [CR 614.10]
    Turn {
        who: Ref,
        /// Only "an extra turn". [CR 500.7]
        #[serde(default, skip_serializing_if = "is_false")]
        extra: bool,
    },
    /// A phase of [whose] turn would begin.
    Phase {
        phase: Phase,
        whose: Ref,
    },
    Step {
        step: Step,
        whose: Ref,
    },
    /// [what] would become untapped.
    Untap {
        what: Vec<Filter>,
    },
    /// [what] would become tapped.
    Tap {
        what: Vec<Filter>,
    },
    /// [what] would assign combat damage, before any is assigned. [CR 510.1]
    Assign {
        what: Vec<Filter>,
    },
    /// [what] would enter the battlefield, as it would be there. An ability about how its own
    /// source enters has `This`; one about others never applies to its source.
    /// [CR 614.1c, 614.1d, 614.12]
    Enter {
        #[serde(default = "itself")]
        what: Vec<Filter>,
        /// From one of these zones, if there are any.
        #[serde(default)]
        from: Vec<Zone>,
        /// Whether it was cast.
        #[serde(default)]
        cast: Option<bool>,
        /// Played by one of these players, as a land or as a spell. [CR 701.18b]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        played: Option<Ref>,
        /// "If [a player] would put [what] onto the battlefield", as in `Moves`.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        put_by: Option<Ref>,
    },
    /// "As [this] is turned face up". [CR 614.1e]
    TurnFaceUp {
        #[serde(default = "itself")]
        what: Vec<Filter>,
    },
    /// "As [what] becomes attached to [to]", when it enters attached to it as well. Not if it is
    /// attached to that already. [CR 614.1c, 701.3a]
    Attach {
        #[serde(default = "itself")]
        what: Vec<Filter>,
        #[serde(default)]
        to: Vec<Filter>,
    },
    /// "As [this] transforms". [CR 701.27i]
    Transform {
        #[serde(default = "itself")]
        what: Vec<Filter>,
    },
}

/// What happens to an event that would happen.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Instead {
    /// It doesn't happen. This does, which may be nothing.
    Do(Effects),
    /// It happens, and this directly afterwards. In a prevention effect, the damage that was
    /// prevented is the number "prevented". [CR 615.5]
    Also(Effects),
    /// It enters untapped, whatever says that it enters tapped. [CR 614.1d]
    Untapped,
    /// It is this much damage or life, or this many counters or tokens.
    Amount(Value),
    /// Prevent the damage, or this much of it. [CR 615.1a]
    Prevent(Option<Value>),
    /// The damage is dealt to this instead. [CR 614.9]
    Redirect(Ref),
    /// It goes to this zone.
    To {
        zone: Zone,
        /// "Reveal it".
        #[serde(default)]
        reveal: bool,
        /// "On the bottom".
        #[serde(default)]
        bottom: bool,
        /// "Shuffle it into its owner's library".
        #[serde(default)]
        shuffle: bool,
    },
    /// Remove all damage from it, tap it, and remove it from combat instead of destroying it.
    /// [CR 614.8, 701.19]
    Regenerate,
    /// "Flip two coins and ignore one", for each that would be flipped. [CR 705.2]
    TwoCoins,
    /// The coin comes up heads, and they win the flip. [CR 705.3]
    Heads,
    /// "Roll that many dice plus one and ignore the lowest roll". [CR 706.6]
    ExtraDie,
    /// "Roll that many dice plus one and [who] chooses one of those rolls to ignore", having seen
    /// all of them. [CR 706.6]
    ExtraDieFor(Ref),
    /// "It enters attached to that creature", if it can be. [CR 301.5b]
    AttachedTo(Ref),
    /// It enters tapped.
    Tapped,
    /// It enters prepared, if it has a prepare spell. [CR 723.3a]
    Prepared,
    /// It enters transformed, if it is a nonmodal double-faced card. [CR 616.1d, 702.145b]
    Transformed,
    /// It enters, or is turned face up, with these counters. [CR 122.6]
    Counters {
        kind: CounterKind,
        #[serde(default = "value_one")]
        count: Value,
    },
    /// It enters under the control of this player.
    Under(Ref),
    /// It enters, or is turned face up, as a copy of this. If there is nothing to copy, nothing
    /// changes. [CR 707.5, 614.1e]
    CopyOf {
        of: Ref,
        #[serde(default)]
        except: Vec<Except>,
        /// "When you do", or what else happens after it has entered, unless it became a copy
        /// of something else after that. [CR 603.11, 707.9g]
        #[serde(default)]
        then: Effects,
        /// "Until end of turn": how long it is one. [CR 611.2, 707.4]
        #[serde(default = "forever", skip_serializing_if = "is_forever")]
        until: Until,
    },
    /// "Exchange [its] text box and another creature's". [CR 612.5, 701.12h]
    ExchangeText(Ref),
    /// It is this as well: a part of its copiable values. [CR 208.2b, 707.2]
    Being(Vec<Modify>),
    /// Another permanent says that it is or has this as well, as long as it is there: that isn't
    /// copied. [CR 611.2e, 707.2]
    Gains(Vec<Modify>),
    /// It enters attacking or blocking as well, unless something else says how. [CR 508.4e]
    Joins(InCombat),
    /// "That many [these] tokens are created instead".
    Tokens(Arc<crate::token::TokenDef>),
    /// The same for any token: "that many tokens that are copies of [this]". [CR 707.2]
    TokensLike(crate::token::Token),
    /// "Create one of each [of these] instead" of each token that this is about, with as many of
    /// each. [CR 701.7b]
    OneTokenOfEach(Vec<crate::token::Predefined>),
    /// "Those tokens plus [count] [token]" are created instead. They are tapped, or attacking, or
    /// whatever, if the others are. [CR 701.7b]
    AndTokens {
        token: crate::token::Token,
        #[serde(default = "value_one")]
        count: Value,
    },
    /// Only this many cards from the top of the library are searched. [CR 701.23f]
    TopOnly(u32),
    /// "Twice as much of that mana": that many times as much.
    ManaTimes(u32),
    /// "[of] instead of any other type", the first type if there are several, and
    /// "[count] mana" if it says so. [CR 106.12b]
    ManaOf {
        of: Palette,
        #[serde(default)]
        count: Option<Value>,
        /// "Colorless mana instead of white mana": only mana of these types becomes that.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        rather_than: Vec<ManaType>,
    },
    /// "Enters with a counter of that kind for each kind of counter on [of]".
    CountersLike(Ref),
    /// Do this before it happens: "as [this] enters, ...". `Effect::Change` in it is about the
    /// event, and `Effect::Link` remembers something for the abilities of what enters.
    /// [CR 614.12a]
    First(Effects),
}
impl Instead {
    /// What types of mana this produces instead, and whether that is a color of somebody's choice.
    pub(crate) fn mana_instead(&self) -> Vec<(&Palette, bool)> {
        fn within<'a>(e: &'a Effect, picks: &[&Slot], out: &mut Vec<(&'a Palette, bool)>) {
            if let Effect::Change(all) = e {
                for (p, _) in all.iter().flat_map(Instead::mana_instead) {
                    let picks = |p: &Palette| matches!(p, Palette::Chosen(s) if picks.contains(&s));
                    let picked = match p {
                        Palette::AnyOf(v) => v.iter().any(picks),
                        p => picks(p),
                    };
                    out.push((p, picked));
                }
            }
            e.nested().for_each(|e| within(e, picks, out));
        }
        let mut out = vec![];
        match self {
            Instead::ManaOf { of, rather_than, .. } if rather_than.is_empty() => {
                out.push((of, false));
            }
            Instead::First(effects) => {
                let picks = effects.iter().filter_map(|e| match e {
                    Effect::ChooseWord { from: Words::Any(WordKind::Color), slot, .. } => {
                        Some(slot)
                    }
                    _ => None,
                });
                let picks: Vec<_> = picks.collect();
                effects.iter().for_each(|e| within(e, &picks, &mut out));
            }
            _ => {}
        }
        out
    }
    /// Whether it does this somewhere.
    pub(crate) fn includes(&self, what: &dyn Fn(&Instead) -> bool) -> bool {
        fn within(e: &Effect, what: &dyn Fn(&Instead) -> bool) -> bool {
            match e {
                Effect::Change(v) => v.iter().any(|i| i.includes(what)),
                e => e.nested().any(|e| within(e, what)),
            }
        }
        what(self) || matches!(self, Instead::First(does) if does.iter().any(|e| within(e, what)))
    }
}

/// "[If only_if,] [of] cost [by] [for each of `times`]." [CR 118.7, 601.2f]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CostChange {
    #[serde(default = "this_one")]
    pub of: Affected,
    pub by: Adjust,
    #[serde(default = "value_one")]
    pub times: Value,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub only_if: Option<Condition>,
    /// "As long as this is in the command zone or on the battlefield". [CR 113.6b]
    #[serde(default, skip_serializing_if = "is_false")]
    pub in_command_zone: bool,
    /// "As long as this is on the stack", and nowhere else. [CR 113.6b]
    #[serde(default, skip_serializing_if = "is_false")]
    pub on_stack: bool,
}

fn this_one() -> Affected {
    Affected::This
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum HandSize {
    Is(Value),
    /// Increased by this, or reduced if it is negative.
    Change(Value),
    Unlimited,
}

/// The spells or abilities that something is about. The player casting or activating
/// them is `Ref::TriggeringPlayer`.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Affected {
    /// "This spell". [CR 113.6d]
    This,
    /// "[what] spells [cast_by] casts", or anybody. Targets are asked about with
    /// `Filter::Targets`.
    Spells {
        #[serde(default)]
        cast_by: Option<Ref>,
        #[serde(default)]
        what: Vec<Filter>,
        /// "Cast from graveyards or from exile": from any zone if it doesn't say.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        from: Vec<Zone>,
        /// "Flashback costs", "blitz costs": spells for which the cost with this name is paid.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        paid: Option<Slot>,
    },
    /// The spell that `Effect::NextSpell` is about: any that it could be, until one has
    /// been cast. [CR 611.2f]
    Next {
        /// The effect's own `what`, filled in when it begins.
        #[serde(default)]
        like: Vec<Filter>,
    },
    /// "Activated abilities of [of] that [activated_by] activates", of anything if `of`
    /// is empty.
    Abilities {
        #[serde(default)]
        activated_by: Option<Ref>,
        #[serde(default)]
        of: Vec<Filter>,
        /// False if it says "unless they're mana abilities".
        #[serde(default = "yes")]
        mana: bool,
        /// "Mana abilities of [of]": no others.
        #[serde(default, skip_serializing_if = "is_false")]
        only_mana: bool,
        /// Only loyalty abilities.
        #[serde(default)]
        loyalty: bool,
        /// Not loyalty abilities: "unless they're loyalty abilities".
        #[serde(default, skip_serializing_if = "is_false")]
        but_loyalty: bool,
        /// "Cycling abilities", "equip costs". [CR 702.29f]
        #[serde(default)]
        word: Option<Keyword>,
        /// "That target [this]": one of its targets is like this. Only for what they cost.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        targets: Vec<Filter>,
        /// "The first activated ability you activate each turn that targets [this]".
        #[serde(default, skip_serializing_if = "is_false")]
        first: bool,
        /// "Activated abilities with {T} in their costs".
        #[serde(default, skip_serializing_if = "is_false")]
        tap: bool,
    },
    /// "Those abilities": the activated ones that this has given itself, or that the effect
    /// has given that gave it this rule too. [CR 613.1f]
    OwnGiven,
    /// "Unlock costs you pay", "plotting cards from your hand". Only for what they cost.
    /// [CR 116.2k, 116.2m, 118.7]
    Special {
        of: SpecialCost,
        #[serde(default)]
        by: Option<Ref>,
        #[serde(default)]
        what: Vec<Filter>,
    },
}
impl Affected {
    /// What spells have to be like.
    pub(crate) fn like(&self) -> &[Filter] {
        match self {
            Affected::Spells { what, .. } | Affected::Next { like: what } => what,
            _ => &[],
        }
    }
}
fn yes() -> bool {
    true
}
fn everybody() -> Ref {
    Ref::Players
}

/// "[what] [does this] as long as [only_if]". [CR 113.3d, 604.1, 611.3, 405.6b]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Static {
    /// Permanents, unless another zone is named.
    #[serde(default = "itself")]
    pub what: Vec<Filter>,
    pub does: Vec<Modify>,
    #[serde(default)]
    pub only_if: Option<Condition>,
    /// Where the ability works from.
    #[serde(default = "battlefield")]
    pub zone: Zone,
    /// "As long as this isn't on the battlefield": it works everywhere but in `zone`.
    /// [CR 113.6c]
    #[serde(default, skip_serializing_if = "is_false")]
    pub elsewhere: bool,
}
fn itself() -> Vec<Filter> {
    vec![Filter::This]
}

/// What comes after "except" when something is copied. It becomes part of what copies of
/// the copy will have. [CR 707.9]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Except {
    /// "Its starting loyalty is 1". [CR 306.5b, 707.9b]
    Loyalty(Value),
    /// "It's 7/7", "it's an artifact in addition to its other types", "it has haste".
    /// [CR 707.9a, 707.9b]
    Is(Vec<Modify>),
    /// "It has this ability": the one that is resolving. [CR 707.9a]
    ThisAbility,
    /// "It has [this]'s other abilities": what it has printed besides the one that makes it a copy.
    /// Only for something that enters as a copy. [CR 707.9a]
    OtherAbilities,
    /// "It has no mana cost". [CR 707.9b]
    NoManaCost,
    /// "It doesn't copy that creature's color", but keeps its own. [CR 707.9c]
    KeepsColor,
    /// "It enters with [count] additional [kind] counters on it." Only for something that
    /// enters as a copy. [CR 707.9e]
    Counters {
        kind: CounterKind,
        #[serde(default = "value_one")]
        count: Value,
    },
    /// "If it's [what], ...". Only for something that enters as a copy. [CR 707.9f]
    IfIs { what: Vec<Filter>, then: Vec<Except> },
}

/// One thing that a continuous effect does. Each kind has its place in the layers, so an
/// effect that does several things is a list of these. In the numbers, and in
/// `Control`, `Slot("it")` is the object being changed. [CR 613.1, 613.6]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Modify {
    /// This player controls it. [CR 613.1b]
    Control(Ref),
    /// It has only this name. [CR 612.8]
    Name(Arc<str>),
    /// "Has all names of nonlegendary creature cards in addition to its name." [CR 612.7]
    CreatureNames,
    /// Each `from` in its own text is `to` instead. [CR 612.2]
    Reword {
        from: Word,
        to: Word,
    },
    /// It says "each" where it says "target". [CR 702.96a, 702.96c]
    EachTarget,
    /// Without what is in square brackets: `Filter::Bracketed`. [CR 702.148a]
    NoBrackets,
    /// Its rules text says this as well, after what it says already. [CR 702.47c]
    AddText(Vec<Ability>),
    /// Its rules text is this. [CR 612.5]
    Text(Vec<Ability>),
    /// "It has the full text of [of] and has the text [and]". [CR 612.6]
    FullText {
        of: Ref,
        #[serde(default)]
        and: Vec<Ability>,
    },
    /// Its card types are these, or it has them in addition if `keep`. "It's still a
    /// land" and "becomes an artifact creature" are `keep`. [CR 205.1a, 205.1b]
    CardTypes {
        types: Vec<CardType>,
        #[serde(default)]
        keep: bool,
    },
    LoseCardTypes(Vec<CardType>),
    /// These replace the subtypes from the same set, or are added if `keep`. A land that
    /// gets a basic land type loses its own abilities. [CR 205.1a, 305.7]
    Subtypes {
        types: Vec<Subtype>,
        #[serde(default)]
        keep: bool,
    },
    /// Its name is the chosen one. Nothing if none was chosen. [CR 607.2d, 607.5a, 612.8]
    ChosenName(Slot),
    /// Its subtypes are the chosen one, or it has that in addition if `keep`. Nothing if none
    /// was chosen. [CR 607.2d, 607.5a]
    ChosenType {
        slot: Slot,
        #[serde(default)]
        keep: bool,
    },
    /// "If [this] is your commander, choose a color before the game begins. [This] is the chosen
    /// color." It stays that wherever it goes. [CR 607.2p, 903.4b]
    CommanderColor,
    /// "It has the creature types of [this]", instead of those it had. [CR 205.1a]
    CreatureTypesOf(Ref),
    /// Its color is the chosen one, or it has that in addition.
    ChosenColor {
        slot: Slot,
        #[serde(default)]
        keep: bool,
    },
    /// It is every creature type, for example.
    EverySubtype(SubtypeKind),
    /// It loses all creature types, for example.
    LoseSubtypes(SubtypeKind),
    /// [CR 205.4b]
    Supertypes {
        #[serde(default)]
        add: Vec<Supertype>,
        #[serde(default)]
        lose: Vec<Supertype>,
    },
    /// Its colors are these, or it has them in addition if `keep`; with an empty list it is
    /// colorless. [CR 105.3]
    Colors {
        colors: Vec<Color>,
        #[serde(default)]
        keep: bool,
    },
    /// The word of a name sticker, after so many of the words of its name. [CR 123.6, 612.9]
    AddWord {
        word: Arc<str>,
        after: usize,
    },
    /// "It has all abilities of ability stickers on [these]". [CR 123.7a]
    GainStickers(Ref),
    /// It has or gains these abilities. [CR 113.10]
    Gain(Vec<Ability>),
    /// "It has flying if [one of from] has flying. The same is true for" these keywords: all
    /// that any of those have, with their costs and qualities. [CR 702.1c]
    GainLike {
        words: Vec<Keyword>,
        from: Ref,
    },
    /// "Gains all activated abilities of [these]", those they have when the effect begins. If
    /// they are linked, those it gains are too. [CR 607.5]
    GainActivated(Ref),
    /// The same, and "you may activate each of those abilities only once each turn". [CR 602.5b]
    GainActivatedOnce(Ref),
    /// "Has all triggered abilities of [those]". [CR 603.1, 607.5]
    GainTriggered(Ref),
    /// "Has all activated abilities of [those] except mana abilities". [CR 605.1a, 607.5]
    GainNonmana(Ref),
    /// "Has all loyalty abilities of [those]". [CR 606.1]
    GainLoyalty(Ref),
    LoseAbilities,
    /// "Loses all abilities except mana abilities". [CR 605.1a, 605.1b]
    LoseButMana,
    /// "Loses this ability": the one that says so.
    LoseThis,
    /// The same, once it is known which one that is.
    LoseAbility(AbilityId),
    /// "Loses islandwalk", which isn't every landwalk: all instances of abilities that are exactly
    /// like one of these. [CR 113.10b, 702.14a]
    LoseThese(Vec<Ability>),
    /// "It gets +X/+0, where X is its power": 2 is "double", and 3 is "triple". What that adds is
    /// settled when the effect begins. [CR 701.10a, 701.10b, 701.10c, 701.11a, 701.11b, 701.11c]
    Multiply {
        #[serde(default = "one")]
        power: u32,
        #[serde(default = "one")]
        toughness: u32,
    },
    /// It is goaded by the controller of this effect. "Goad [that]" lasts `NextTurn(You)`.
    /// [CR 701.15a, 701.15b]
    Goaded,
    /// "It becomes monstrous" and the like. [CR 701.37b, 701.60b, 701.64b]
    Become(Designation),
    /// It loses all instances of these. [CR 113.10b]
    Lose(Vec<Keyword>),
    /// It loses them, and nothing can give it any. [CR 113.11]
    CantHave(Vec<Keyword>),
    /// Its base power and toughness are these, or one of them is. [CR 613.4a, 613.4b]
    Base {
        #[serde(default)]
        power: Option<Value>,
        #[serde(default)]
        toughness: Option<Value>,
    },
    /// It gets +N/+N. [CR 613.4c]
    Boost {
        #[serde(default = "zero")]
        power: Value,
        #[serde(default = "zero")]
        toughness: Value,
    },
    /// Its power and toughness are switched. [CR 613.4d]
    Switch,
}
fn zero() -> Value {
    Value::N(0)
}

/// How long an effect lasts. [CR 611.2a]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Until {
    /// "Until end of turn" or "this turn". [CR 514.2]
    #[default]
    EndOfTurn,
    /// [CR 500.5a]
    EndOfCombat,
    /// "Until [their] next turn". [CR 500.4]
    NextTurn(Ref),
    /// "Until the next end step". [CR 500.4]
    NextStep(Step),
    /// "Until [their] next upkeep". [CR 500.4]
    NextStepOf(Step, Ref),
    /// Until [their] next untap step has ended. Together with `Cant::UntapInStep` and
    /// `TurnOf` that is "it doesn't untap during your next untap step". [CR 701.43a]
    AfterUntap(Ref),
    /// Until so many untap steps of this object's controller have ended, whoever that is each time:
    /// "it doesn't untap during its controller's next two untap steps".
    AfterUntapsOf(Ref, Value),
    /// "Until the end of [their] next turn".
    EndOfNextTurn(Ref),
    /// "Until end of combat on [their] next turn", or until the end of that turn if there is none.
    EndOfCombatNextTurn(Ref),
    /// "During [their] next turn": it does nothing before that turn. Only for `Rules`.
    DuringNextTurn(Ref),
    /// "That combat": during the phase after this one, which `Effect::Extra` has just added. It does
    /// nothing before that. Only for `Rules`. [CR 500.8]
    DuringNextPhase,
    /// "During [their] next combat phase": the first one of theirs to begin after this, whatever turn
    /// it is in. It does nothing before that. Only for `Rules`. [CR 500.11, 611.2a]
    DuringNextCombat(Ref),
    /// "For as long as". What the effect affects is `Slot("#those")`, be it a spell or the
    /// permanent it becomes. [CR 611.2b]
    While(Condition),
    /// "Until another player gains control of it", which this one controls now. [CR 701.54a]
    TakenFrom(Ref),
    /// "Until this card is cast from exile": where it is now. If it isn't there any more, it is
    /// over already.
    CastFromExile(Ref),
    /// "Until a player casts a creature spell": until this happens. [CR 611.2a]
    Event(Box<When>),
    /// "Until a player planeswalks". [CR 901.11]
    Planeswalk,
    /// "Until a player planeswalks away from a plane", not only from a phenomenon. [CR 901.11]
    LeavesPlane,
    /// "This turn and next turn", whoever's that is. [CR 514.2]
    EndOfFollowingTurn,
    /// It says nothing about that. [CR 611.2a]
    Forever,
}

/// What can't happen.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Cant {
    /// "Creatures in each sector can be blocked only by creatures in the same sector".
    /// [CR 702.158e]
    BlockAcrossSectors,
    /// These spells can't be cast, or these abilities can't be activated.
    Use(Affected),
    /// "[who] can't cast more than one spell each turn."
    CastMoreThan {
        who: Ref,
        each_turn: u32,
    },
    /// "[who] can't draw more than one card each turn", or 0 for none. [CR 121.2b]
    DrawMoreThan {
        who: Ref,
        each_turn: u32,
    },
    /// [CR 119.7]
    GainLife(Ref),
    /// [CR 119.8]
    LoseLife(Ref),
    LoseGame(Ref),
    /// "[who] don't lose the game for having 0 or less life." [CR 104.3b]
    LoseForLife(Ref),
    WinGame(Ref),
    /// "[who] can't become the monarch." [CR 101.2, 725.1]
    Take(Ref, Title),
    /// "[what] can't become suspected." [CR 701.60a]
    Become(Vec<Filter>, Designation),
    /// "[who] can't venture into the dungeon more than once each turn." [CR 701.49]
    VentureMoreThan {
        who: Ref,
        each_turn: u32,
    },
    /// "[who] can't gain control of [what]." Whoever has it already keeps it. [CR 101.2]
    GainControl {
        who: Ref,
        what: Vec<Filter>,
    },
    /// Spells or abilities like this can't be countered.
    BeCountered(Vec<Filter>),
    /// "[what] can't be countered by [blue or black spells]".
    BeCounteredBy {
        what: Vec<Filter>,
        by: Vec<Filter>,
    },
    /// "This spell can't be copied." [CR 101.2, 113.6g]
    BeCopied(Vec<Filter>),
    /// Damage dealt by [by], or any damage, can't be prevented. [CR 615.12]
    PreventDamage {
        #[serde(default)]
        by: Vec<Filter>,
        #[serde(default)]
        combat: Option<bool>,
        /// "Damage that would be dealt to [this]".
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        to: Vec<Filter>,
    },
    /// "Damage that would be dealt to [that] can't be dealt instead to another permanent or
    /// player." [CR 101.2, 614.9]
    RedirectDamage(Vec<Filter>),
    /// The same for damage from [by] only.
    RedirectDamageFrom {
        by: Vec<Filter>,
        to: Vec<Filter>,
    },
    /// [CR 701.19c]
    BeRegenerated(Vec<Filter>),
    /// "[what] can't transform", which goes for converting as well. [CR 701.28g]
    Transform(Vec<Filter>),
    /// "[what] can't crew Vehicles" or "be beamed up": that can't be paid for with it.
    /// [CR 702.122d, 702.196b]
    BeUsedFor {
        what: Vec<Filter>,
        act: Act,
    },
    /// Nobody can do this keyword action: "schemes can't be set in motion".
    Do(Act),
    /// "[what] can't phase out".
    PhaseOut(Vec<Filter>),
    /// "[what] can't be destroyed". [CR 702.12b]
    BeDestroyed(Vec<Filter>),
    /// "[what] can't be destroyed by lethal damage unless lethal damage dealt by a single source is
    /// marked on it." Deathtouch isn't lethal damage. [CR 704.5g, 704.5h]
    DieOfManySources(Vec<Filter>),
    /// "[what] can't be the target of [from] spells or abilities from [from] sources [that [of]
    /// control]". `This` can be a player who has the ability. [CR 702.11b, 702.11d, 702.16b]
    BeTargeted {
        what: Vec<Filter>,
        #[serde(default)]
        from: Vec<Filter>,
        #[serde(default)]
        of: Option<Ref>,
        /// Only of abilities, not of spells: "can't be the target of abilities".
        #[serde(default, skip_serializing_if = "is_false")]
        abilities: bool,
        /// "Of spells or activated abilities": triggered ones still can. [CR 113.3b, 113.3c]
        #[serde(default, skip_serializing_if = "is_false")]
        not_triggered: bool,
    },
    /// "[to] can't be enchanted, equipped, or fortified by [what]". What is attached already
    /// and is like `spares`, if that says anything, stays. [CR 702.16c, 702.16d, 702.16n]
    BeAttached {
        what: Vec<Filter>,
        to: Vec<Filter>,
        #[serde(default)]
        spares: Vec<Filter>,
    },
    /// "[what] can't enter the battlefield [from these zones]." [CR 614.17d]
    Enter {
        what: Vec<Filter>,
        #[serde(default)]
        from: Vec<Zone>,
    },
    /// "Counters can't be put on [what]." [CR 113.6i]
    PutCounters(Vec<Filter>),
    /// "[Stun] counters can't be removed from [these]."
    RemoveCounters {
        kind: CounterKind,
        from: Vec<Filter>,
    },
    /// Of one kind only.
    PutCountersOf {
        kind: CounterKind,
        on: Vec<Filter>,
    },
    /// "[what] can't be sacrificed", neither by an effect nor to pay a cost. [CR 701.21a]
    BeSacrificed(Vec<Filter>),
    /// "[what] aren't put into their owners' graveyards for having 0 loyalty." [CR 704.5i]
    DieWithoutLoyalty(Vec<Filter>),
    /// "The "legend rule" doesn't apply to [what]." [CR 704.5j]
    LegendRule(Vec<Filter>),
    /// "[when] doesn't cause abilities [of these] to trigger." [CR 603.2f]
    Trigger {
        when: When,
        #[serde(default)]
        of: Vec<Filter>,
    },
    /// "[Ward] abilities of [these] don't trigger." [CR 603.2f]
    TriggerWord {
        word: Keyword,
        of: Vec<Filter>,
    },
    /// "[They] can cast spells only any time they could cast a sorcery": `unless` is asked when that
    /// is about to be done, and `TriggeringPlayer` is who does it. [CR 601.3]
    UseUnless {
        of: Affected,
        unless: Condition,
    },
    /// "Damage isn't removed from [what] during cleanup steps." [CR 514.2]
    HealInCleanup(Vec<Filter>),
    /// "Can't be turned face up". [CR 708.7]
    TurnFaceUp(Vec<Filter>),
    /// "[what] assigns no combat damage". That isn't prevention. [CR 510.1a]
    AssignCombatDamage(Vec<Filter>),
    /// "[who] can't pay life or sacrifice [these] to cast spells or activate abilities". Other
    /// costs aren't meant, nor what an effect does. [CR 101.2, 118.3]
    PayWith {
        #[serde(default = "players")]
        who: Ref,
        #[serde(default, skip_serializing_if = "is_false")]
        life: bool,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        sacrifice: Option<Vec<Filter>>,
        /// "To activate abilities that aren't mana abilities".
        #[serde(default, skip_serializing_if = "is_false")]
        but_mana: bool,
    },
    /// "[who] can't play lands."
    PlayLands(Ref),
    /// "Players can't play lands" like this.
    PlayLandsLike(Vec<Filter>),
    /// "[who] can't play lands from their [graveyards]."
    PlayLandsFrom(Ref, Zone),
    /// "[what] doesn't untap during its controller's untap step." [CR 502.3]
    UntapInStep(Vec<Filter>),
    /// "Players can't untap more than [n] [what] during their untap steps."
    UntapMoreThan {
        n: u32,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// "[They] can't search libraries."
    Search(Ref),
    /// "Spells and abilities [by] control can't cause [who] to [do this]", or "their controller", if
    /// it doesn't say. Costs aren't meant, which are paid by whoever wants to. [CR 101.2]
    Cause {
        by: Ref,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        who: Option<Ref>,
        to: Vec<Caused>,
    },
    /// "Triggered abilities [by] control can't cause them to sacrifice or exile [what]". [CR 101.2]
    TriggersRemove {
        by: Ref,
        what: Vec<Filter>,
    },
    /// "[what] can't phase in".
    PhaseIn(Vec<Filter>),
    /// "[what] can't attack [whom]": players, planeswalkers, or battles, or anything if
    /// it doesn't say. A condition may speak of the `Ref::Defender`. [CR 508.1c]
    Attack {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        whom: Option<Ref>,
    },
    /// "No more than [n] [what] can attack [whom] each combat", or "each turn".
    AttackMoreThan {
        n: u32,
        #[serde(default, skip_serializing_if = "is_false")]
        each_turn: bool,
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        whom: Option<Ref>,
    },
    /// "[what] can only attack alone": no other creature attacks if it does. [CR 506.5]
    AttackBeside(Vec<Filter>),
    /// "[what] can't attack unless at least [n] [others] also attack". "Can't attack
    /// alone" is one of any.
    AttackWithout {
        what: Vec<Filter>,
        #[serde(default)]
        others: Vec<Filter>,
        #[serde(default = "one")]
        n: u32,
    },
    /// "[what] can't block [whom]". "[This] can't be blocked by [what]" is the same.
    /// [CR 509.1b]
    Block {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        whom: Vec<Filter>,
    },
    /// "No more than [n] [what] can block each combat."
    BlockMoreThan {
        n: u32,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// The same as `AttackWithout`, for blocking.
    BlockWithout {
        what: Vec<Filter>,
        #[serde(default)]
        others: Vec<Filter>,
        #[serde(default = "one")]
        n: u32,
    },
    /// "[what] can't be blocked by more than [n] creatures."
    BeBlockedByMoreThan {
        n: u32,
        what: Vec<Filter>,
    },
    /// "[what] can't be blocked unless all creatures defending player controls block it."
    BeBlockedByFewerThanAll(Vec<Filter>),
    /// "[what] can't be blocked except by [n] or more creatures."
    BeBlockedByFewerThan {
        n: u32,
        what: Vec<Filter>,
    },
}

/// What spells and abilities can't cause players to do.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Caused {
    Discard,
    Sacrifice,
    /// "Search their library": their own.
    Search,
}

/// Requirements for attacking and blocking: each is "if able". [CR 508.1d, 509.1c]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Must {
    /// "[what] attacks [whom] each combat": one requirement for each of them.
    Attack {
        what: Vec<Filter>,
        #[serde(default)]
        whom: Option<Ref>,
        /// "If [if_attacks] attacks, [what] attacks if able." There, `Slot("it")` is the
        /// creature that this is about.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        if_attacks: Vec<Filter>,
    },
    /// "[who] must attack [whom] with at least one creature each combat."
    AttackWithOne {
        who: Ref,
        #[serde(default)]
        whom: Option<Ref>,
    },
    /// "[what] blocks [whom] each combat", or "all creatures able to block [whom] do so".
    Block {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        whom: Vec<Filter>,
    },
    /// "[what] must be blocked."
    BeBlocked {
        what: Vec<Filter>,
        /// "By a Dalek", which one of them does.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        by: Vec<Filter>,
        /// "By two or more creatures": as long as so many can.
        #[serde(default = "one", skip_serializing_if = "is_one")]
        least: u32,
        /// "By exactly one creature".
        #[serde(default, skip_serializing_if = "is_false")]
        exactly: bool,
    },
    /// "While choosing targets as part of casting a spell or activating an ability, [who] must
    /// choose at least one [what] if able." [CR 601.2c]
    Target {
        who: Ref,
        what: Vec<Filter>,
        /// Also as part of putting a triggered ability on the stack. [CR 603.3d]
        #[serde(default, skip_serializing_if = "is_false")]
        triggers: bool,
    },
}

/// "You may cast [of] as though it had flash [if only_if / if you pay {2} more]."
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AsThoughFlash {
    pub of: Affected,
    /// An additional cost, if it is cast when only this allows it. [CR 601.3c]
    #[serde(default)]
    pub cost: Vec<Cost>,
    /// May be about choices, such as X or the targets. [CR 601.3b]
    #[serde(default)]
    pub only_if: Option<Condition>,
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Adjust {
    /// "Cost {1} more", or "cost an additional ...".
    More(Vec<Cost>),
    /// "Cost {1} less". [CR 118.7a, 118.7b, 118.7c, 118.7d]
    Less {
        mana: ManaCost,
        /// "This effect reduces only the amount of colored mana you pay."
        #[serde(default)]
        colored_only: bool,
        /// "This effect can't reduce the mana in that cost to less than one mana."
        #[serde(default)]
        leaves_one: bool,
    },
    /// "Its total cost is reduced by [that]'s mana cost". [CR 118.7, 702.48a]
    LessLike(Ref),
    /// "Each spell that would cost less than N mana to cast costs N mana to cast."
    AtLeast(u32),
}

/// Phases and steps that effects add to a turn.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Extra {
    /// A combat phase.
    Combat,
    /// A main phase, which is a postcombat one. [CR 505.1a]
    Main,
    /// A step, in a phase without any others if it comes after a phase. [CR 500.10]
    Step(Step),
}
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum After {
    #[default]
    ThisPhase,
    ThisStep,
    /// Directly before the next one of these this turn. [CR 500.9]
    Before(Step),
}

/// How something enters combat by an effect. Its controller chooses what it attacks or
/// blocks if the effect doesn't say. [CR 508.4, 509.4]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum InCombat {
    Attacking {
        #[serde(default)]
        whom: Option<Ref>,
    },
    /// For tokens: that many for each of these players, attacking "that player or a planeswalker
    /// they control". [CR 702.116a]
    AttackingEach(Ref),
    /// The same, but attacking that player.
    AttackingPlayers(Ref),
    Blocking {
        #[serde(default)]
        what: Option<Ref>,
    },
    /// For tokens that are copies of attacking creatures: each is "blocking that creature".
    BlockingCopied,
}

/// The part of a spell or ability that is announced and then carried out.
/// `Target(n)` in the effects means the `n`th entry of `targets`.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Body {
    /// For a mode: "[cost] — [effects]", an additional cost if it is chosen. [CR 700.2h]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub cost: Vec<Cost>,
    /// For a mode: how many pawprint symbols it has. [CR 107.18, 700.2i]
    #[serde(default, skip_serializing_if = "is_zero")]
    pub paws: u32,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub targets: Vec<Target>,
    #[serde(default)]
    pub effects: Effects,
    /// "Choose one —". Each mode has its own targets and effects. [CR 700.2]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub modes: Option<Modes>,
    /// "This ability can't be countered." It isn't part of the effect. [CR 603.1a]
    #[serde(default, skip_serializing_if = "is_false")]
    pub uncounterable: bool,
    /// "This ability can't be copied." [CR 101.2, 707.10]
    #[serde(default, skip_serializing_if = "is_false")]
    pub uncopiable: bool,
    /// "This ability still resolves if its target becomes illegal." [CR 101.1, 608.2b]
    #[serde(default, skip_serializing_if = "is_false")]
    pub always_resolves: bool,
    /// "This effect always happens before any other spell abilities of the card." [CR 702.174j]
    #[serde(default, skip_serializing_if = "is_false")]
    pub first: bool,
    /// "Of an opponent's choice", for a spell: its controller chooses an opponent, who is this
    /// slot, before the targets are chosen. For an ability it is `Activated::opponent`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub opponent: Option<Slot>,
    /// See `AbilityId::link`, for a spell ability that something gave the spell. Not for cards.
    #[serde(default, skip_serializing_if = "is_none_given")]
    pub given: u64,
}
/// Whether each of these descriptions of a target says all of this by itself, and there are any.
pub(crate) fn all_say(targets: &[&[Filter]], those: &[Filter]) -> bool {
    fn says(what: &[Filter], f: &Filter) -> bool {
        what.iter().any(|x| match x {
            Filter::AllOf(v) => says(v, f),
            Filter::OneOf(v) => !v.is_empty() && v.iter().all(|x| says(std::slice::from_ref(x), f)),
            x => x == f,
        })
    }
    !targets.is_empty() && targets.iter().all(|what| those.iter().all(|f| says(what, f)))
}
impl Body {
    /// What each target has to be, in any mode.
    pub(crate) fn all_targets<'a>(&'a self, out: &mut Vec<&'a [Filter]>) {
        out.extend(self.targets.iter().map(|t| &t.what[..]));
        self.modes.iter().flat_map(|m| &m.options).for_each(|b| b.all_targets(out));
    }
    /// Whether it can target nothing but [those]: "that can target only Walls".
    pub(crate) fn targets_only(&self, those: &[Filter]) -> bool {
        let mut out = vec![];
        self.all_targets(&mut out);
        all_say(&out, those)
    }
    /// Of an ability with this `AbilityId::link`.
    pub(crate) fn given_with(self: &Arc<Self>, link: u64) -> Arc<Self> {
        if link == self.given {
            return self.clone();
        }
        let mut b = (**self).clone();
        b.given = link;
        for m in b.modes.iter_mut().flat_map(|m| &mut m.options) {
            *m = m.given_with(link);
        }
        Arc::new(b)
    }
}
fn is_you(r: &Ref) -> bool {
    *r == Ref::You
}
fn is_none_given(n: &u64) -> bool {
    *n == 0
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Modes {
    #[serde(default = "one")]
    pub min: u32,
    #[serde(default = "one")]
    pub max: u32,
    /// "You may choose the same mode more than once." [CR 700.2d]
    #[serde(default)]
    pub repeat: bool,
    /// "Choose up to N {P} worth of modes": the pawprints of the chosen ones together.
    /// [CR 700.2i]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub paws: Option<u32>,
    /// "An opponent chooses one": that player is then in the slot `chooser`. [CR 700.2e]
    #[serde(default = "you", skip_serializing_if = "is_you")]
    pub by: Ref,
    /// "If this spell was kicked, choose [another number] instead." [CR 601.4]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub if_paid: Option<OtherNumber>,
    /// "Choose X", "choose up to X": as many as this instead of `min` and `max`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub number: Option<(Value, Value)>,
    /// "If you control a commander as you cast this spell, you may choose both instead."
    /// [CR 601.2b, 603.3c]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub if_so: Option<IfSo>,
    /// "Choose one that hasn't been chosen", by this ability of this object. [CR 400.7, 700.2]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub fresh: Option<Fresh>,
    /// "Choose one at random": nobody chooses.
    #[serde(default, skip_serializing_if = "is_false")]
    pub random: bool,
    /// "You may choose two": that many or none. Without a mode, the ability is removed from the
    /// stack. [CR 603.3c, 700.2b]
    #[serde(default, skip_serializing_if = "is_false")]
    pub optional: bool,
    /// "Each mode must target a different player."
    #[serde(default, skip_serializing_if = "is_false")]
    pub other_players: bool,
    pub options: Vec<Arc<Body>>,
}
/// How many modes are chosen if something is so as they are chosen.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct IfSo {
    pub cond: Condition,
    #[serde(default = "one")]
    pub min: u32,
    pub max: u32,
}
/// Since when a mode hasn't been chosen.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Fresh {
    /// "That hasn't been chosen this turn".
    Turn,
    /// "That hasn't been chosen".
    Ever,
}
/// How many modes are chosen if an optional cost of the spell is paid.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct OtherNumber {
    /// The name of that cost.
    pub name: Slot,
    pub min: u32,
    pub max: u32,
}

fn a_player() -> Vec<Filter> {
    vec![Filter::Player]
}
fn players() -> Ref {
    Ref::Players
}
fn one() -> u32 {
    1
}
fn is_one(n: &u32) -> bool {
    *n == 1
}

/// One instance of the word "target". [CR 115.1, 601.2c]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Target {
    pub what: Vec<Filter>,
    #[serde(default = "value_one")]
    pub min: Value,
    #[serde(default = "value_one")]
    pub max: Value,
    /// An amount divided among these targets on announcement. [CR 601.2d]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub divide: Option<Value>,
    /// "Distribute up to that many": how many of them is announced as well.
    #[serde(default, skip_serializing_if = "is_false")]
    pub up_to: bool,
    /// "Of an opponent's choice": who chooses, if that isn't the controller.
    /// [CR 601.7, 602.3]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub by: Option<Ref>,
    /// "For each opponent, ... target ... that player controls": this many for each of these
    /// players, at most one. All of them are `Target(n)`. [CR 608.2f]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub each: Option<Ref>,
    /// "With different names", "with total mana value 3 or less". They are chosen one after the
    /// other then.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub together: Vec<Together>,
    /// "Who controlled more creatures than you did as you activated this ability": what they have
    /// to be like only as they are chosen, neither as it resolves nor when a target is changed.
    /// [CR 601.2c, 608.2b]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub as_chosen: Vec<Filter>,
    /// "Chosen at random": nobody chooses it, and each that is legal is as likely as another.
    /// Only for one target. [CR 601.2c]
    #[serde(default, skip_serializing_if = "is_false")]
    pub random: bool,
}

/// What several things have to be like together to be chosen. Whatever is so for all of them is so
/// for some of them.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Together {
    /// "With different names". What has none doesn't share it. [CR 201.2b]
    DifferentNames,
    /// "With the same name". [CR 201.2a]
    SameName,
    /// "Controlled by different players", or owned if they aren't permanents.
    DifferentPlayers,
    /// "Controlled by the same player", or "from a single graveyard".
    SamePlayer,
    /// "With different powers".
    Different(Stat),
    /// "With the same mana value".
    Same(Stat),
    /// "With total power 10 or less". Only `Le` and `Lt`: more must not make it right again.
    Total(Stat, Cmp, Value),
    /// "That share a creature type": one that all of them have.
    ShareCreatureType,
    /// "That share a land type".
    ShareLandType,
    /// "That share a card type". [CR 205.2a]
    ShareCardType,
    /// "That share a color".
    ShareColor,
    /// "A creature card and/or a land card", "one of each basic land type": each of them can stand
    /// for another one of these.
    OneEach(Vec<Vec<Filter>>),
}

fn library() -> Vec<Zone> {
    vec![Zone::Library]
}
fn is_forever(u: &Until) -> bool {
    *u == Until::Forever
}
fn forever() -> Until {
    Until::Forever
}
fn value_one() -> Value {
    Value::N(1)
}
fn only_this() -> Vec<Filter> {
    vec![Filter::This]
}

impl Target {
    /// "Target [what]".
    pub fn one(what: Vec<Filter>) -> Self {
        Target {
            what,
            min: value_one(),
            max: value_one(),
            divide: None,
            up_to: false,
            by: None,
            each: None,
            together: vec![],
            as_chosen: vec![],
            random: false,
        }
    }
}

/// A special action that an ability allows. [CR 116.2, 405.6d]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Special {
    #[serde(default)]
    pub cost: Vec<Cost>,
    pub when: SpecialTime,
    /// Where the card has to be.
    #[serde(default = "hand")]
    pub zone: Zone,
    #[serde(default)]
    pub effects: Effects,
}
fn exile() -> Zone {
    Zone::Exile
}
fn is_exile(z: &Zone) -> bool {
    *z == Zone::Exile
}
fn hand() -> Zone {
    Zone::Hand
}

/// When a player who has priority can take a special action.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum SpecialTime {
    /// [CR 116.2e]
    AnyTime,
    /// During their turn. [CR 116.2h]
    YourTurn,
    /// In a main phase of theirs while the stack is empty. [CR 116.2g, 116.2k]
    Sorcery,
    /// If they could begin to cast this card. [CR 116.2f]
    ToCast,
}

/// "[Until ...,] you may play [these exiled cards]". [CR 601.3]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct MayPlay {
    pub what: Ref,
    /// Where they are: in exile, if nothing else is said. "From among the milled cards" is
    /// `Graveyard`, whoever's it is.
    #[serde(default = "exile", skip_serializing_if = "is_exile")]
    pub from: Zone,
    /// "From among those cards", which were milled: wherever that has put them, as long as everybody
    /// can see them there, whatever `from` says. [CR 701.17c]
    #[serde(default, skip_serializing_if = "is_false")]
    pub milled: bool,
    /// "Its owner may", whoever says so.
    #[serde(default, skip_serializing_if = "is_false")]
    pub by_owner: bool,
    /// "You may cast *a* spell from among those cards", or "play a card": one, and then this lets
    /// them play no other. For lasting effects.
    #[serde(default, skip_serializing_if = "is_false")]
    pub once: bool,
    /// "You may play up to [n] of those cards", lands among them.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub most: Option<u32>,
    /// Only after the turn in which this effect began. [CR 702.143a, 702.170d, 702.185a]
    #[serde(default, skip_serializing_if = "is_false")]
    pub later: bool,
    /// With the player who would play it as `You`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub only_if: Option<Condition>,
    /// "By paying [cost] rather than its mana cost": only this way. [CR 118.9]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub paying: Option<Vec<Cost>>,
    /// "For any [foretell] cost it has". [CR 702.143d]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub word: Option<Keyword>,
    /// "And mana of any type can be spent to cast it." [CR 609.4b]
    #[serde(default, skip_serializing_if = "is_false")]
    pub any_mana: bool,
    /// "And you may spend colorless mana as though it were mana of any color to cast it."
    /// [CR 609.4b]
    #[serde(default, skip_serializing_if = "is_false")]
    pub colorless_as_any: bool,
    /// Whether it was cast like this is asked with `Condition::Paid(name)`, also in the
    /// `paid` of `Affected::Spells`: "a spell cast this way costs {2} more".
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub name: Option<Slot>,
}

impl MayPlay {
    /// Whether cards can be played from there because of this.
    pub(crate) fn lets_from(&self, z: Zone) -> bool {
        if self.milled { matches!(z, Zone::Graveyard | Zone::Exile) } else { z == self.from }
    }
}

/// "[Cost]: [Effect.]" [CR 113.3b, 602.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Activated {
    pub cost: Vec<Cost>,
    pub body: Arc<Body>,
    /// "Activate only as a sorcery." [CR 602.1b, 602.5d]
    #[serde(default)]
    pub sorcery_speed: bool,
    /// "Activate only as an instant." This matters for mana abilities, which could
    /// otherwise be activated without priority. [CR 602.5e]
    #[serde(default)]
    pub as_instant: bool,
    /// "Any player may activate this ability." [CR 602.2]
    #[serde(default, skip_serializing_if = "is_false")]
    pub anybody: bool,
    /// "Activate only once each turn" and the like. [CR 602.5b]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub per_turn: Option<u32>,
    /// "Activate only once." [CR 602.5b, 702.177a]
    #[serde(default, skip_serializing_if = "is_false")]
    pub once: bool,
    /// "Activate only [if ...]." [CR 602.1b, 602.5]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub only_if: Option<Condition>,
    /// Where it can be activated from. [CR 113.6, 113.6b, 113.6j]
    #[serde(default = "battlefield")]
    pub zone: Zone,
    /// "X is ...", which its controller then doesn't choose. It can depend on the first
    /// targets. [CR 107.3c]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub x: Option<Value>,
    /// X stays what it was before the cost was paid: "for each counter removed this way", if all
    /// of them are removed. [CR 602.2b]
    #[serde(default, skip_serializing_if = "is_false")]
    pub x_as_paid: bool,
    /// "An opponent", chosen as it is activated, and referred to as this slot.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub opponent: Option<Slot>,
    /// "This ability costs {1} less to activate for each [thing]", in whatever zone it works. They
    /// can ask about its targets. [CR 601.2f, 602.2b]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub costs: Vec<Arc<CostChange>>,
    /// "Spend only mana of the chosen color to activate this ability": the color with this name.
    /// Without one it can't be paid for. [CR 602.1b, 607.2d]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub only_mana: Option<Slot>,
    /// "For each mana in this ability's activation cost, you may tap [one of these] rather than pay
    /// that mana." [CR 118.9]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub instead: Vec<Filter>,
}

fn is_battlefield(z: &Zone) -> bool {
    *z == Zone::Battlefield
}
fn battlefield() -> Zone {
    Zone::Battlefield
}

/// "When/Whenever/At [event], if [condition], [effect]." [CR 113.3c, 603.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Triggered {
    pub when: When,
    /// The intervening "if". [CR 603.4]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub only_if: Option<Condition>,
    /// What is so as the event happens, without an "if": "attacks while saddled", "your second
    /// card each turn". It isn't asked again as the ability resolves. [CR 603.2, 603.4]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub provided: Option<Condition>,
    pub body: Arc<Body>,
    #[serde(default = "battlefield")]
    pub zone: Zone,
    /// "One or more": simultaneous events make it trigger once. [CR 603.2c]
    #[serde(default)]
    pub together: bool,
    /// "One or more [creatures] a player controls": once for each of these players.
    #[serde(default, skip_serializing_if = "is_false")]
    pub by_controller: bool,
    /// "Whenever a player mills one or more": once for each player.
    #[serde(default, skip_serializing_if = "is_false")]
    pub by_player: bool,
    /// Together with `together`, "whenever one or more creatures deal damage to one or more
    /// players": once for all of whom they deal it to. [CR 603.2c]
    #[serde(default, skip_serializing_if = "is_false")]
    pub to_all: bool,
    /// Together with `together`, "is dealt 3 or more damage": only if the amounts of all that
    /// happens at once are at least this together. [CR 603.2c]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub least: Option<u32>,
    /// "This ability triggers only once each turn."
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub per_turn: Option<u32>,
    /// "This ability triggers only once", as long as this is where it is.
    #[serde(default, skip_serializing_if = "is_false")]
    pub once: bool,
    /// "Do this only once each turn", of something its controller may do. [CR 603.2h]
    #[serde(default)]
    pub do_once: bool,
}

/// A trigger event. Filters are matched with the ability's controller as "you". What happens
/// can be one event for one ability and several for another. [CR 700.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum When {
    /// "Whenever [this] or [that]": a single ability that any of these triggers. Not for
    /// state triggers, mana abilities, and those that trigger on other abilities.
    AnyOf(Vec<When>),
    /// An object changes zones: enters, dies, leaves. [CR 603.6, 700.4, 700.15]
    Moves {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        from: Option<Zone>,
        #[serde(default)]
        to: Option<Zone>,
        /// "During its resolution", of an instant or sorcery. [CR 702.55a]
        #[serde(default, skip_serializing_if = "is_false")]
        resolving: bool,
        /// "Without being played", of a land. [CR 305.4]
        #[serde(default, skip_serializing_if = "is_false")]
        unplayed: bool,
        /// "[Whose] spell or ability" does it, rather than the rules or somebody who pays a cost.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<Ref>,
        /// "Whenever [a player] puts [what] onto the battlefield": by playing a land, with a
        /// permanent spell, or because an effect says so. Under whose control it is doesn't
        /// matter. "That player" is `TriggeringPlayer`. [CR 110.2a, 305.1]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        put_by: Option<Ref>,
    },
    /// "At the beginning of [whose] [step]". [CR 603.2b, 703.1a]
    Step {
        step: Step,
        whose: Ref,
        /// "The first [step] each turn".
        #[serde(default)]
        first: bool,
    },
    /// "At the beginning of [whose] [second] main phase", counting those of this turn, whatever
    /// kind they are. [CR 505.1b]
    MainPhase { whose: Ref, nth: usize },
    /// "Whenever [who] casts [what]". [CR 601.2i]
    Casts {
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// "Whenever [who] copies [what]", a spell: once for each copy, which is what this is about.
    /// "Cast or copy" is `AnyOf`. [CR 707.10]
    Copies {
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// "Whenever [what] is put onto the stack", a spell or ability that has targets: once they are
    /// chosen. It isn't about targets that change. Not of the past. [CR 601.2c, 602.2b, 603.3d]
    TargetsChosen {
        #[serde(default)]
        what: Vec<Filter>,
        /// "Whenever a player chooses one or more targets" for [what]: also other ones for
        /// something that had some, or for a copy, unless the source of what changes them is
        /// like this. A copy that keeps those it has isn't meant then. [CR 115.7, 707.10c]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        new_but_by: Option<Vec<Filter>>,
    },
    /// "Whenever a player loses the game." [CR 603.9]
    Loses {
        #[serde(default = "a_player")]
        who: Vec<Filter>,
    },
    /// "Whenever [who] discards [what]", which is where it was put by then. Cycling one is
    /// discarding it. [CR 701.9, 702.29d]
    Discards {
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
        /// "A spell or ability [they] control causes [who] to discard".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        caused_by: Option<Ref>,
    },
    /// "Whenever [who] mills [what]", which is where it was put by then. [CR 701.17]
    Mills {
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// "Whenever [who] sacrifices [what]". [CR 603.10a, 701.21]
    Sacrifices { who: Ref, what: Vec<Filter> },
    /// "Whenever [what] is countered". [CR 603.10e, 701.6]
    Countered {
        what: Vec<Filter>,
        /// By a spell or ability that one of these controls.
        #[serde(default)]
        by: Option<Ref>,
    },
    /// "Whenever a spell or ability [by] control destroys [what]", whatever happens to that instead
    /// of going to a graveyard. The player is who controls that spell or ability. [CR 701.8b]
    Destroyed {
        what: Vec<Filter>,
        #[serde(default)]
        by: Option<Ref>,
    },
    /// "Whenever [what] becomes unattached from a permanent", also because one of them leaves
    /// the battlefield. The other party is what it was attached to. [CR 603.10c, 701.3d]
    Unattached { what: Vec<Filter> },
    /// "Whenever [what] becomes attached to [to]", also as it enters. The other party is what it is
    /// attached to now. [CR 303.4f, 701.3a, 701.3b]
    Attached {
        what: Vec<Filter>,
        #[serde(default)]
        to: Vec<Filter>,
    },
    /// "Whenever [what] attacks". [CR 508.3a]
    ///
    /// The player this is about is the defending player, the other party what is attacked.
    Attacks {
        what: Vec<Filter>,
        /// "Attacks [whom]": players, planeswalkers, or battles.
        #[serde(default)]
        whom: Vec<Filter>,
        /// "Attacks alone", or if it says whom, "attacks [a player] alone".
        /// [CR 506.5, 506.6]
        #[serde(default)]
        alone: bool,
        /// "For the first time each turn".
        #[serde(default)]
        first: bool,
        /// "[It] and at least one other [with] attack".
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        with: Vec<Filter>,
    },
    /// "Whenever [who] attacks [with n or more [what]]", or with `whom`, "[who] attacks
    /// [whom]" and "[whom] is attacked", once for each of those. The player this is about
    /// is the attacking one, the other party what is attacked, the amount the number of
    /// creatures. [CR 508.3b, 508.3d, 508.3e]
    AttacksWith {
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        whom: Vec<Filter>,
        #[serde(default = "one")]
        least: u32,
        /// "With creatures with total power 6 or greater".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        power: Option<i32>,
    },
    /// "Whenever [what] blocks [n or more creatures]", or if `each`, "blocks a [whom]",
    /// once for each of those, which are the other party. [CR 509.3a, 509.3b, 509.3e]
    Blocks {
        what: Vec<Filter>,
        #[serde(default)]
        whom: Vec<Filter>,
        #[serde(default)]
        each: bool,
        #[serde(default = "one")]
        least: u32,
        /// "Blocks exactly [n] creatures", instead of `least`. That can also come about because
        /// one is removed. [CR 509.3e]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        exactly: Option<u32>,
        /// "Blocks alone": no other creature was declared as a blocker. [CR 506.5]
        #[serde(default)]
        alone: bool,
    },
    /// "Whenever [what] becomes blocked [by n or more creatures]", or if `each`, "becomes
    /// blocked by a [by]". [CR 509.3c, 509.3d, 509.3e]
    BecomesBlocked {
        what: Vec<Filter>,
        #[serde(default)]
        by: Vec<Filter>,
        #[serde(default)]
        each: bool,
        #[serde(default = "one")]
        least: u32,
        /// "By exactly [n] creatures", instead of `least`. That can also come about because one
        /// is removed. [CR 509.3e]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        exactly: Option<u32>,
    },
    /// "Whenever [what] attacks and isn't blocked". [CR 508.3f, 509.3g]
    Unblocked { what: Vec<Filter> },
    /// "Whenever [what] becomes the target of [by]". [CR 601.2c]
    Targeted {
        what: Vec<Filter>,
        #[serde(default)]
        by: Vec<Filter>,
    },
    /// "When [who] loses control of [what]", also because it leaves the battlefield. The
    /// player this is about is the one who lost it. [CR 603.10d]
    LosesControl { who: Ref, what: Vec<Filter> },
    /// "When [who] gains control of [what] from another player". The player this is about is the
    /// one who has it now. [CR 603.2]
    GainsControl { who: Ref, what: Vec<Filter> },
    /// "Whenever [what] is turned face up", or "whenever [who] turns [what] face up", as a special
    /// action or with an effect of theirs. The latter not of the past. [CR 708.8]
    TurnedFaceUp {
        what: Vec<Filter>,
        /// "You turned it face up": who did, by a special action or an effect of theirs.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<Ref>,
    },
    /// "Whenever [what] mutates". [CR 702.140d]
    Mutates { what: Vec<Filter> },
    /// "Whenever [what] transforms", or "transforms into [what]": what it is afterwards.
    /// [CR 701.27f]
    Transforms { what: Vec<Filter> },
    /// "Whenever [what] is tapped for mana". [CR 106.12a]
    TappedForMana {
        what: Vec<Filter>,
        /// "For {U}", if it says so.
        #[serde(default)]
        kind: Option<ManaType>,
        /// "For mana of the chosen color".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        chosen: Option<Slot>,
    },
    /// "Whenever a spell or ability of [what] causes [who] to add mana", whether or not anything
    /// was tapped for it. [CR 605.1b]
    AddsMana {
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
        /// "One or more {U}", if it says so.
        #[serde(default)]
        kind: Option<ManaType>,
        /// "Of the chosen color".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        chosen: Option<Slot>,
        /// "Whenever a mana ability of [what] resolves", and not another spell or ability.
        #[serde(default, skip_serializing_if = "is_false")]
        ability: bool,
    },
    /// "Whenever [source] deals [combat] damage to [to]", or to anything if it is empty.
    /// The amount is `Value::TriggeringAmount`. [CR 120.9]
    Damage {
        source: Vec<Filter>,
        #[serde(default)]
        to: Vec<Filter>,
        #[serde(default)]
        combat_only: bool,
        /// "Noncombat damage" if it is false.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        combat: Option<bool>,
    },
    /// "Whenever [what] is dealt excess [combat] damage". The amount is the excess.
    /// [CR 120.10]
    Excess {
        what: Vec<Filter>,
        #[serde(default)]
        combat: Option<bool>,
    },
    /// "Whenever damage that would be dealt to [to] is prevented". [CR 615.13]
    Prevented { to: Vec<Filter> },
    GainsLife {
        who: Ref,
        /// "Whenever [a white instant spell] causes [who] to gain life", with its costs or its
        /// instructions. Not of the past.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<Vec<Filter>>,
    },
    LosesLife {
        who: Ref,
        /// "Whenever [who] pays life". [CR 119.4]
        #[serde(default, skip_serializing_if = "is_false")]
        paid: bool,
    },
    Draws {
        who: Ref,
        /// "Draws [a card with the chosen name]". Not of the past, and not with the other two.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        what: Vec<Filter>,
        /// "Except the first one they draw in each of their draw steps". Not of the past.
        #[serde(default, skip_serializing_if = "is_false")]
        but_first: bool,
        /// "The first card they draw during each of their draw steps". Not of the past.
        #[serde(default, skip_serializing_if = "is_false")]
        only_first: bool,
    },
    /// "Whenever [who] searches their library".
    Searches { who: Ref },
    /// "Whenever [who] flips a coin", or wins or loses a flip. [CR 705.2]
    Flips {
        who: Ref,
        #[serde(default)]
        won: Option<bool>,
    },
    /// "Whenever [who] rolls a die", or with `together`, one or more dice; or whenever the result
    /// is this. The result is `TriggeringAmount`, all together if there are several. [CR 706.2]
    Rolls {
        who: Ref,
        #[serde(default)]
        result: Option<i32>,
        /// "A die's highest natural result": what the die shows, whatever is added to it. [CR 706.2]
        #[serde(default, skip_serializing_if = "is_false")]
        highest: bool,
        /// "A natural 20": what the die shows. [CR 706.2]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        natural: Option<u32>,
    },
    /// "Whenever [who] rolls [face] on the planar die". [CR 901.8]
    RollsPlanarDie {
        who: Ref,
        #[serde(default)]
        face: Option<crate::planes::PlanarFace>,
    },
    /// "Whenever [who] expends [n]". [CR 700.14]
    Expends { who: Ref, n: u32 },
    /// "Whenever [who] puts a sticker on [that]", of this kind if it says so. [CR 123.3]
    PutsSticker {
        who: Ref,
        #[serde(default)]
        kind: Option<StickerKind>,
        #[serde(default)]
        on: Vec<Filter>,
    },
    /// "Whenever [who] shuffles their library". [CR 701.24e]
    Shuffles {
        who: Ref,
        /// "Whenever a spell or ability causes its controller to shuffle".
        #[serde(default, skip_serializing_if = "is_false")]
        own: bool,
    },
    /// "Whenever [what] phases out". [CR 603.10b]
    PhasesOut { what: Vec<Filter> },
    /// "Whenever [what] phases in".
    PhasesIn { what: Vec<Filter> },
    /// "Whenever [what] becomes tapped". [CR 603.2e]
    Tapped {
        what: Vec<Filter>,
        /// "Whenever you tap [what]", also to pay for something or to attack.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<Ref>,
    },
    /// "Whenever [what] becomes untapped", which is what inspired abilities are about.
    /// [CR 207.2c, 603.2e]
    Untapped { what: Vec<Filter> },
    /// "Whenever one or more [kind] counters are put on [what]", or on a player.
    /// [CR 122.6]
    CountersPut {
        #[serde(default)]
        kind: Option<CounterKind>,
        what: Vec<Filter>,
        /// Who puts them there, if that matters.
        #[serde(default)]
        by: Option<Ref>,
        /// "When the nth counter is put". [CR 122.7]
        #[serde(default)]
        nth: Option<u32>,
        /// "Whenever a counter is put": once for each of them, and not for "one or more".
        /// [CR 603.2c]
        #[serde(default, skip_serializing_if = "is_false")]
        each: bool,
    },
    /// "Whenever [what] regenerates": it would have been destroyed. [CR 701.19a]
    Regenerates { what: Vec<Filter> },
    /// "Whenever players finish voting." See `VotedLike`. Not of the past. [CR 701.38d]
    Voted,
    /// "Whenever [what] resolves", of an ability: its instructions have been followed, and it has
    /// left the stack. Not of the past. [CR 608.2p]
    Resolves { what: Vec<Filter> },
    /// "Whenever the final chapter ability of [of] triggers." [CR 603.3b, 715.2d]
    FinalChapterTriggers { of: Vec<Filter> },
    /// "When you unlock this door": the half that this ability is on. [CR 709.5h]
    UnlocksThis {
        /// Which half that is, from 0. Filled in when the card is read.
        #[serde(default)]
        half: u8,
    },
    /// "Whenever [who] unlocks a door". [CR 709.5h]
    UnlocksDoor {
        #[serde(default = "you")]
        who: Ref,
    },
    /// "Whenever [who] fully unlocks [what]". [CR 709.5i]
    FullyUnlocks {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// "Whenever day becomes night or night becomes day". [CR 732.1a]
    TimeChanges,
    /// "Whenever [who] becomes the monarch", "whenever [who] takes the initiative".
    Takes { who: Ref, title: Title },
    /// What a room of a dungeon has: "when you move your venture marker into this room". The
    /// first one is the topmost room. [CR 309.4, 309.4c]
    Room {
        name: Arc<str>,
        #[serde(default)]
        leads_to: Vec<Arc<str>>,
    },
    /// "Whenever [who] completes a dungeon". [CR 309.7]
    CompletesDungeon { who: Ref },
    /// "When [what] becomes level N". [CR 717.2a]
    BecomesLevel { what: Vec<Filter>, n: u32 },
    /// "Whenever one or more [kind] counters are removed from [what]", also by damage and to pay
    /// costs. The amount is how many. [CR 120.3c, 606.4]
    CountersRemoved {
        #[serde(default, skip_serializing_if = "Option::is_none")]
        kind: Option<CounterKind>,
        what: Vec<Filter>,
        /// "Whenever a counter is removed": once for each of them. [CR 603.2c]
        #[serde(default, skip_serializing_if = "is_false")]
        each: bool,
        /// Who removes them, if that matters.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<Ref>,
    },
    /// "When [by] removes the last [kind] counter from [what]".
    LastCounterRemoved {
        kind: CounterKind,
        what: Vec<Filter>,
        #[serde(default)]
        by: Option<Ref>,
    },
    /// "Whenever [this]'s cumulative upkeep is paid", or isn't. `TriggeringMana` counts what mana
    /// was spent. [CR 702.24a]
    UpkeepPaid { what: Vec<Filter>, paid: bool },
    /// "Whenever [who] [does a keyword action]", or "whenever [what] explores". The amount is
    /// the number. (CR 701)
    Does {
        act: Act,
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
        /// What it was done to, or, for championing, by.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        to: Vec<Filter>,
        /// "For the first time each turn", of crewing and saddling.
        #[serde(default, skip_serializing_if = "is_false")]
        first: bool,
    },
    /// "Whenever [who] activates a [boast] ability", or "whenever [what] boasts". The object is
    /// its source, the other party the ability on the stack, so that it can be copied. Without a
    /// `word`, "an ability that isn't a mana ability".
    /// [CR 602.1c, 602.2b, 702.142b]
    Activates {
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        word: Option<Keyword>,
        /// "A loyalty ability". [CR 606.1]
        #[serde(default)]
        loyalty: bool,
        /// "An ability", so mana abilities too. Only permanents can wait for those.
        /// [CR 602.2, 605.3]
        #[serde(default, skip_serializing_if = "is_false")]
        mana: bool,
        /// "Without {T} in its activation cost", or if this is true, with it. [CR 602.1a]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        tap: Option<bool>,
    },
    /// "Whenever [who] plays [a land that is what]". Together with `Casts` that is "plays a
    /// card". [CR 305.1, 601.1a]
    PlaysLand {
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
        /// From one of these zones, or from any if it is left out.
        #[serde(default)]
        from: Vec<Zone>,
    },
    /// "When you do", after "you may play [these cards]" of a `MayPlayFrom` of this source: that
    /// player, or whoever its `who` is, plays a card because of it. [CR 603.12a]
    PlaysThisWay {
        #[serde(default = "you", skip_serializing_if = "is_you")]
        who: Ref,
    },
    /// A state trigger. [CR 603.8, 704.1a]
    State(Condition),
    /// "Whenever [a creature] has [four or more fuse counters on it]": for each of them by itself,
    /// which is `Triggering`. [CR 603.8]
    StateOf(Vec<Filter>),
    /// "Whenever [event] causes a triggered ability to trigger". [CR 603.3b]
    Triggers(Box<When>),
    /// "Whenever a creature [entering] causes a triggered ability of that creature to trigger".
    /// `Triggering` is that ability. [CR 603.3b]
    TriggersOwn(Box<When>),
}

/// One component of a cost. [CR 118.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Cost {
    Mana(ManaCost),
    /// "Its mana cost", reduced by this much generic mana. {X} counts as 0. Only for
    /// `Effect::MayPay`. [CR 107.3h]
    ManaCostOf {
        of: Ref,
        #[serde(default)]
        less: u32,
        /// "You may spend mana as though it were mana of any type to pay that spell's mana cost", in
        /// the cost of a `MayPayFor`. Other costs are paid as always. [CR 609.4b]
        #[serde(default, skip_serializing_if = "is_false")]
        any_type: bool,
    },
    /// "{X}, where X is" this. Only for `Effect::MayPay`. [CR 702.1b]
    Generic(Value),
    /// `{T}` [CR 107.5]
    Tap,
    /// `{Q}` [CR 107.6]
    Untap,
    /// `[+N]`, or `[-N]` if negative. [CR 107.7]
    Loyalty(Value),
    /// `{E}`, this many times. [CR 107.14]
    Energy(Value),
    /// "You get a ticket counter and you may put a sticker on this spell." [CR 702.33h]
    StickerOnThis,
    /// "X can't be 0" is `XIs(Ge, N(1))`: nothing to pay, but X can only be chosen like this.
    /// [CR 107.3a]
    XIs(Cmp, Value),
    /// "Put a -1/-1 counter on this creature", or on one of `on`, which is chosen while paying.
    PutCounters {
        kind: CounterKind,
        #[serde(default = "value_one")]
        count: Value,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        on: Option<Pick>,
    },
    /// "Blight N": put N -1/-1 counters on a creature they control, which can be referred to as
    /// `slot`. [CR 701.68a, 701.68b]
    Blight {
        #[serde(default = "value_one")]
        count: Value,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        slot: Option<Slot>,
    },
    /// "Exert this creature". [CR 701.43a]
    Exert,
    /// "Waterbend [cost]": artifacts and creatures can be tapped for its generic mana.
    /// [CR 701.67a, 701.67b]
    Waterbend(ManaCost),
    /// "Waterbend {X}, where X is [that]". [CR 701.67a]
    WaterbendX(Value),
    /// "Collect evidence N". [CR 701.59a, 701.59b]
    CollectEvidence(Value),
    /// "Forage". [CR 701.61a]
    Forage,
    /// "[This] or [that]". Which one is announced along with how hybrid mana is paid for.
    /// [CR 601.2b]
    OneOf(Vec<Vec<Cost>>),
    /// Remove counters of one of these kinds, or of any one kind if there are none
    /// here, from one permanent: this one, if nothing else is said.
    RemoveCounters {
        #[serde(default)]
        kinds: Vec<CounterKind>,
        #[serde(default = "value_one")]
        count: Value,
        #[serde(default = "only_this")]
        from: Vec<Filter>,
        /// "From among" several permanents, and of several of these kinds.
        #[serde(default, skip_serializing_if = "is_false")]
        among: bool,
        /// With `among`, of several kinds, but all from one: "remove X counters from an artifact".
        #[serde(default, skip_serializing_if = "is_false")]
        single: bool,
    },
    /// "Mill a card". [CR 701.17b]
    Mill(Value),
    /// Pay life. [CR 118.3b]
    Life(Value),
    /// "Have each other player gain 6 life". [CR 119.7]
    GainLife {
        who: Ref,
        amount: Value,
    },
    Sacrifice(Pick),
    Discard(Pick),
    Exile(Pick),
    /// "Put a card exiled with this into its owner's graveyard".
    PutInGraveyard(Pick),
    TapUntapped(Pick),
    /// "Untap a tapped creature you control".
    UntapTapped(Pick),
    /// "Put a card from your hand on top of your library". [CR 401.4]
    OnTop(Pick),
    /// The same on the bottom.
    OnBottom(Pick),
    /// "Unattach [this Equipment]", which can be paid only while it is attached to something.
    /// [CR 701.3d]
    Unattach(Ref),
    /// "Return [what] to its owner's hand".
    Return(Pick),
    /// "Reveal this card from your hand". [CR 701.20a]
    Reveal(Pick),
    /// "Behold a [quality]": choose a permanent they control or reveal a card from their hand.
    /// [CR 701.4a]
    /// It is only asked whether it was paid, not what the card or permanent is later.
    /// [CR 701.4b]
    Behold(Pick),
    /// "Choose a creature you control or a creature card you own in exile". Nothing is revealed.
    Choose(Pick),
    /// Only in `keywords.ron`: the cost that a card gives.
    Given,
    /// "Draw a card" as a cost.
    Draw(Value),
    /// "Add {R}" as a cost.
    AddMana(Vec<ManaType>),
    /// "Choose an opponent". [CR 702.174a]
    ChooseOpponent(Slot),
    /// "Choose a creature type and behold two creatures of that type": a type that everything in the
    /// slot `of` has, which a cost before this one put there. It is `Filter::Chosen` for the spell.
    /// [CR 601.2b]
    ChooseSharedType {
        of: Slot,
        slot: Slot,
    },
    /// "[cost] for each ...": all of it that many times. [CR 702.24a]
    Repeat(Value, Vec<Cost>),
    /// "Flip a coin", "gain control of a land you don't control", "roll a d8": what the player who
    /// pays does, who is `You` in it. It can be paid while there is something like `needs`, or with
    /// `uses_up`, something else for each such part. What it stores as numbers is known to what is
    /// paid for. [CR 118.1, 118.3]
    Do {
        does: Effects,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        needs: Vec<Filter>,
        #[serde(default, skip_serializing_if = "is_false")]
        uses_up: bool,
    },
    /// Only in `keywords.ron`: an echo cost, which `Ability::MayPayEcho` can offer another one for.
    /// [CR 702.30a]
    Echo(Vec<Cost>),
}

impl Cost {
    /// Whether it involves cards with a stated quality in a hidden zone. [CR 118.8c]
    pub(crate) fn asks_for_hidden_quality(&self) -> bool {
        let states = |p: &Pick| {
            let quality =
                |f: &Filter| !matches!(f, Filter::In(_) | Filter::OwnedBy(_) | Filter::Other);
            p.what.iter().any(quality)
        };
        let hidden = |p: &Pick| p.what.iter().any(|f| matches!(f, Filter::In(z) if z.is_hidden()));
        match self {
            Cost::Discard(p) | Cost::Reveal(p) => states(p),
            Cost::Exile(p) => hidden(p) && states(p),
            Cost::OneOf(ways) => ways.iter().all(|w| w.iter().any(Cost::asks_for_hidden_quality)),
            Cost::Repeat(_, all) => all.iter().any(Cost::asks_for_hidden_quality),
            _ => false,
        }
    }
    /// What objects it is paid with.
    pub(crate) fn pick(&self) -> Option<&Pick> {
        match self {
            Cost::Sacrifice(p)
            | Cost::Discard(p)
            | Cost::Exile(p)
            | Cost::PutInGraveyard(p)
            | Cost::TapUntapped(p)
            | Cost::UntapTapped(p)
            | Cost::OnTop(p)
            | Cost::OnBottom(p)
            | Cost::Return(p)
            | Cost::Reveal(p)
            | Cost::Behold(p)
            | Cost::Choose(p) => Some(p),
            _ => None,
        }
    }
    pub(crate) fn pick_mut(&mut self) -> Option<&mut Pick> {
        match self {
            Cost::Sacrifice(p)
            | Cost::Discard(p)
            | Cost::Exile(p)
            | Cost::PutInGraveyard(p)
            | Cost::TapUntapped(p)
            | Cost::UntapTapped(p)
            | Cost::OnTop(p)
            | Cost::OnBottom(p)
            | Cost::Return(p)
            | Cost::Reveal(p)
            | Cost::Behold(p)
            | Cost::Choose(p) => Some(p),
            _ => None,
        }
    }
    /// What a cost that is a keyword action consists of. [CR 701.59a, 701.61a]
    pub(crate) fn meaning(&self) -> Option<Cost> {
        let graveyard = || vec![Filter::In(Zone::Graveyard), Filter::OwnedBy(Ref::You)];
        let pick =
            |what, count, total, act| Pick { what, count, total, act: Some(act), ..Pick::any() };
        match self {
            Cost::CollectEvidence(n) => {
                let total = Some((Stat::ManaValue, n.clone()));
                Some(Cost::Exile(pick(graveyard(), Value::N(0), total, Act::CollectEvidence)))
            }
            Cost::Forage => {
                let food = vec![Filter::Subtype("Food".parse().expect("the CR lists it"))];
                let three = pick(graveyard(), Value::N(3), None, Act::Forage);
                let one = pick(food, Value::N(1), None, Act::Forage);
                Some(Cost::OneOf(vec![vec![Cost::Exile(three)], vec![Cost::Sacrifice(one)]]))
            }
            _ => None,
        }
    }
    /// Whether it is paid after the others: it involves chance, or cards from a library.
    /// [CR 601.2h]
    pub(crate) fn comes_last(&self) -> bool {
        let random = match self {
            Cost::OneOf(v) => v.iter().flatten().any(Cost::comes_last),
            Cost::Repeat(_, all) => all.iter().any(Cost::comes_last),
            c => c.pick().is_some_and(|p| p.random),
        };
        random || self.moves_library_cards()
    }
    /// Whether paying it moves cards from a library. [CR 601.2h, 605.1a]
    pub(crate) fn moves_library_cards(&self) -> bool {
        match self {
            Cost::Exile(pick) => pick.what.contains(&Filter::In(Zone::Library)),
            Cost::Mill(_) | Cost::Draw(_) | Cost::Do { .. } => true,
            Cost::OneOf(v) => v.iter().flatten().any(Cost::moves_library_cards),
            Cost::Repeat(_, all) => all.iter().any(Cost::moves_library_cards),
            _ => false,
        }
    }
}

/// Part of a results table: for "10", "10-19", or "10+". [CR 706.3a]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Row {
    #[serde(default = "lowest", skip_serializing_if = "is_lowest")]
    pub from: i32,
    #[serde(default = "highest", skip_serializing_if = "is_highest")]
    pub to: i32,
    pub does: Effects,
}
fn lowest() -> i32 {
    i32::MIN
}
fn highest() -> i32 {
    i32::MAX
}
fn is_lowest(n: &i32) -> bool {
    *n == lowest()
}
fn is_highest(n: &i32) -> bool {
    *n == highest()
}

/// What players vote for. [CR 701.38b]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Ballot {
    /// `Value::Stored("death")` is the number of death votes, and `Slot("death")` who cast them.
    Words(Vec<Slot>),
    /// "Votes for a [what]": those with the most votes, or tied for most, are in `slot`.
    Objects {
        what: Vec<Filter>,
        slot: Slot,
        /// "Votes for up to one [what]".
        #[serde(default, skip_serializing_if = "is_false")]
        up_to: bool,
    },
    /// "For another player", "for a creature you don't control": players or objects that can be
    /// others for each voter, who is `Slot("voter")`. Whatever has got a vote is in `slot`, and
    /// `Value::AmountFor` says how many. `up_to`: "votes for up to one".
    Each {
        what: Vec<Filter>,
        slot: Slot,
        #[serde(default, skip_serializing_if = "is_false")]
        up_to: bool,
    },
    /// "Each player secretly votes for": the votes are revealed together, so there is no order to
    /// speak of. [CR 101.4]
    Secret(Box<Ballot>),
}

/// "[count] [what]", chosen while paying. They can be referred to as `slot`.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pick {
    pub what: Vec<Filter>,
    /// "Any number of [what] with total [power] N or greater", instead of `count`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub total: Option<(Stat, Value)>,
    /// "Any number of [what] with N or more card types among them", instead of `count`.
    /// [CR 205.2a]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub types: Option<Value>,
    /// What they have to be like together: `[SamePlayer]` is "from a single graveyard".
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub together: Vec<Together>,
    /// The keyword action that this is. [CR 701.59a, 701.61a]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub act: Option<Act>,
    #[serde(default = "value_one")]
    pub count: Value,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub slot: Option<Slot>,
    /// Which one is chosen as the spell is announced, though it is paid with later, or which ones
    /// if the count is `OrMore`. What the spell costs can depend on it: it is `PaidWith(slot)`.
    /// [CR 702.48b, 702.119c]
    #[serde(default, skip_serializing_if = "is_false")]
    pub early: bool,
    /// "Up to" that many.
    #[serde(default, skip_serializing_if = "is_false")]
    pub optional: bool,
    /// "At random". Such a cost is paid after the others. [CR 601.2h]
    #[serde(default, skip_serializing_if = "is_false")]
    pub random: bool,
}

impl Pick {
    /// The permanent itself.
    pub fn this() -> Self {
        Pick { what: only_this(), ..Self::any() }
    }
    /// One, no matter which.
    pub fn any() -> Self {
        Pick {
            what: vec![],
            count: value_one(),
            total: None,
            types: None,
            together: vec![],
            act: None,
            slot: None,
            early: false,
            optional: false,
            random: false,
        }
    }
}

/// What there is to choose among.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Words {
    /// "Choose a color", "choose a creature type".
    Any(WordKind),
    /// "Choose Island or Swamp".
    These(Vec<Word>),
    /// The colors of the mana spent on this: one that "shares a color with the mana spent on this
    /// activation cost". [CR 105.2, 602.2b]
    ColorsSpent,
    /// Words without a meaning of their own, such as anchor words.
    /// [CR 607.2f, 607.2m, 614.12c]
    Named(Vec<Arc<str>>),
    /// "That hasn't been chosen" by this ability before. [CR 607.2d]
    Fresh(Vec<Arc<str>>),
    /// One of the three sectors. [CR 702.158d]
    AnySector,
    /// "Choose a [nonland] card name": of a card like this. [CR 201.4, 201.4a]
    CardNames(Vec<Filter>),
    /// "One of its creature types". [CR 205.3m]
    CreatureTypesOf(Ref),
    /// "Choose a counter on [these]": one of their kinds. What puts or removes counters of the kind
    /// `"=slot"` is about the chosen one. [CR 122.1]
    CountersOn(Ref),
    /// "Choose a card type shared among [these]": one that at least two of them have. [CR 205.2a]
    SharedCardTypes(Ref),
    /// "The type of mana spent to pay this activation cost", one of them if there are several. Mana
    /// of it is `Palette::Chosen`. [CR 106.1b, 602.2b]
    ManaSpent,
}

/// What a creature's power is used for.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum PowerUse {
    AssignDamage,
    Station,
    /// Crewing a Vehicle. [CR 702.122a]
    Crew,
    /// [CR 702.171a]
    Saddle,
}
/// What is counted from the beginning of the game.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum SoFar {
    /// "The first spell you've cast this game". [CR 601.2i]
    Casts,
    /// "You've cast another spell named [name] this game", which counts this one too.
    CastsOf(Arc<str>),
    /// "You've cycled a card named [name] four or more times this game". [CR 702.29a]
    Cycled(Arc<str>),
    /// "You haven't begun an extra turn this game". [CR 500.7]
    ExtraTurns,
}

/// What haste is good for.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum HasteUse {
    Attack,
    /// Activating abilities with {T} or {Q} in the cost.
    Activate,
}

/// What somebody has chosen. [CR 607.2d]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Chosen {
    Word(Word),
    Named(Arc<str>),
    /// What copies of an object had at that time. [CR 707.2c]
    Copy(Arc<crate::view::Chars>),
    Sector(crate::types::Sector),
}

/// Names something an effect stores for later instructions.
pub type Slot = Arc<str>;

pub type Effects = Arc<[Effect]>;

/// One instruction of a spell or ability. `who` is a set of players, `what` a set
/// of objects; each instruction affects all of them at once.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Effect {
    /// "Add ..." [CR 106.4]
    AddMana(Vec<ManaType>),
    /// "[who] adds ..."
    AddManaTo {
        who: Ref,
        mana: Vec<ManaType>,
    },
    /// "Note the type and amount of mana spent to pay this activation cost", for a linked
    /// ability, instead of what was noted before. [CR 607.2]
    NoteManaSpent(Slot),
    /// "Add [this]'s last noted type and amount of mana." [CR 106.4, 607.2]
    AddNotedMana {
        slot: Slot,
        #[serde(default)]
        only: Vec<Spending>,
    },
    /// "Add mana equal to [of]'s mana cost". [CR 106.8, 106.9, 106.10, 106.11]
    AddManaCost {
        of: Ref,
        /// "For each colored mana symbol in its mana cost, one mana of that color".
        #[serde(default, skip_serializing_if = "is_false")]
        colored: bool,
    },
    /// "Add [count] mana" of types to choose among, in any combination, or all of one
    /// type if `same`.
    AddManaOf {
        #[serde(default = "you")]
        who: Ref,
        choices: Palette,
        #[serde(default = "value_one")]
        count: Value,
        #[serde(default)]
        same: bool,
        /// "Two mana of different colors".
        #[serde(default, skip_serializing_if = "is_false")]
        different: bool,
        /// "Spend this mana only to". Anything goes if there is nothing here.
        /// [CR 106.6]
        #[serde(default)]
        only: Vec<Spending>,
        /// "When that mana is spent to". [CR 106.6]
        #[serde(default)]
        when_spent: Option<Arc<WhenSpent>>,
        /// "Until [then], you don't lose this mana as steps and phases end."
        #[serde(default, skip_serializing_if = "Option::is_none")]
        keep: Option<Keep>,
    },
    /// [by] separates these into two piles, and [chooser] chooses one of them, which goes into
    /// `slot`. The other goes into `other`. [CR 700.3, 700.3a, 700.3b, 700.3c, 700.3d]
    Piles {
        what: Ref,
        #[serde(default = "you")]
        by: Ref,
        #[serde(default = "you")]
        chooser: Ref,
        /// "Into a face-down pile and a face-up pile": the first one is shown to everybody, and what
        /// is in the other is known to those who know it already. [CR 700.3]
        #[serde(default, skip_serializing_if = "is_false")]
        face_down: bool,
        slot: Slot,
        other: Slot,
    },
    /// Only the first half of it: "Each opponent separates the creatures they control into two
    /// piles", one player after another in a `ForEach`, before any pile is chosen.
    /// [CR 101.4, 608.2c, 700.3]
    Separate {
        what: Ref,
        #[serde(default = "you")]
        by: Ref,
        slot: Slot,
        other: Slot,
    },
    /// Only the second half: one of these two piles, which are shown to the player who chooses.
    ChoosePile {
        of: (Ref, Ref),
        #[serde(default = "you")]
        chooser: Ref,
        slot: Slot,
        other: Slot,
    },
    /// "Put a sticker on" one of these that you own, which you choose, and "you may". `slot` is then
    /// what it was put on, and for `UniqueVowels` the sticker. [CR 123.3, 123.3b, 123.3c]
    PutSticker {
        on: Ref,
        /// All kinds if there are none here.
        #[serde(default)]
        kinds: Vec<StickerKind>,
        #[serde(default)]
        optional: bool,
        /// "With ticket cost N or less, without paying that sticker's ticket cost."
        #[serde(default)]
        free: Option<Value>,
        #[serde(default)]
        slot: Option<Slot>,
        /// "Move a sticker from [that] onto [on]". Nothing is paid for it. [CR 123.3d]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        from: Option<Ref>,
    },
    /// "[who] gets the city's blessing", if they don't have it. [CR 702.131a]
    Get {
        #[serde(default = "you")]
        who: Ref,
        what: Designation,
    },
    /// Only for the Ring: it has tempted them once more. [CR 701.54c]
    CountTempting {
        who: Ref,
    },
    /// "[who] becomes the monarch", "[who] takes the initiative". [CR 726.1, 727.1]
    Take {
        #[serde(default = "you")]
        who: Ref,
        title: Title,
    },
    /// "Restart the game, leaving in exile" these. The instructions after it are followed just
    /// before the first turn. [CR 104.6, 728.1, 728.4, 728.5]
    Restart {
        leaving: Ref,
    },
    /// "Players play a Magic subgame, using their libraries as their decks." Who wins it is
    /// put in the slot. [CR 730.1]
    Subgame {
        winners: Slot,
    },
    /// "End the turn", or "end the combat phase". [CR 725.1, 725.2]
    EndTurn,
    EndCombatPhase,
    /// "You control [who] during that player's next turn", or [by] does. [CR 724.1]
    ControlNextTurn {
        who: Ref,
        #[serde(default = "you")]
        by: Ref,
        /// "After that turn, that player takes an extra turn." [CR 500.7]
        #[serde(default, skip_serializing_if = "is_false")]
        extra: bool,
    },
    /// "Venture into the dungeon", or "into [type]". [CR 701.49]
    Venture {
        #[serde(default, skip_serializing_if = "Option::is_none")]
        into: Option<Subtype>,
    },
    /// "It becomes night." [CR 732.1]
    BecomeTime(TimeOfDay),
    /// "Flip [this]." [CR 710.4]
    Flip(Ref),
    /// This spell merges with [what], on top of it or under it. [CR 702.140c, 731.2]
    Merge(Ref),
    /// "Meld them", and perhaps "it enters tapped and attacking". [CR 701.42a, 508.4]
    Meld {
        what: Ref,
        #[serde(default, skip_serializing_if = "is_false")]
        tapped: bool,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        combat: Option<InCombat>,
    },
    /// "[What] becomes prepared." [CR 723.3a]
    Prepare(Ref),
    /// "[What] becomes unprepared." [CR 723.3b]
    Unprepare(Ref),
    /// "Unlock" or "lock a door of [what]", or whichever they like: half of a Room.
    /// [CR 709.5f, 709.5g, 709.5j]
    Door {
        what: Ref,
        #[serde(default, skip_serializing_if = "is_false")]
        unlock: bool,
        #[serde(default, skip_serializing_if = "is_false")]
        lock: bool,
    },
    /// "[This]'s level becomes N." It isn't what level counters count.
    /// [CR 702.87c, 717.2a, 717.2b]
    BecomeLevel {
        #[serde(default = "this")]
        what: Ref,
        to: Value,
    },
    /// "Increase [who]'s speed by [by]". With less than 0, "reduce it", which "can't reduce their
    /// speed below 1". [CR 702.179c]
    IncreaseSpeed {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default = "value_one")]
        by: Value,
    },
    /// Only in the definition of a keyword: what the card says the effect is. It takes its place
    /// among the others.
    Given,
    /// "[who] activates a mana ability of each [what] they control."
    ActivateMana {
        who: Ref,
        what: Vec<Filter>,
    },
    /// "[from] loses all unspent mana and [to] adds the mana lost this way."
    /// [CR 106.13]
    TakeMana {
        from: Ref,
        #[serde(default = "you")]
        to: Ref,
    },
    /// The source deals damage. If "each of them deals damage equal to its power", `amount` is
    /// `Power(Slot("source"))`. [CR 120.2b]
    Damage {
        #[serde(default = "this")]
        source: Ref,
        to: Ref,
        amount: Value,
        /// "And 1 damage to [that]": more that it deals at the same time.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        and: Vec<(Ref, Value)>,
        /// "Excess damage is dealt to [that] instead." [CR 120.4a]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        excess_to: Option<Ref>,
        /// Remember "the excess damage dealt this way" as a number. [CR 120.10]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        excess: Option<Slot>,
        /// Remember what was "dealt damage this way".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        dealt: Option<Slot>,
        /// Remember "the damage dealt this way", all of it, as a number.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        total: Option<Slot>,
    },
    GainLife {
        who: Ref,
        amount: Value,
    },
    LoseLife {
        who: Ref,
        amount: Value,
        /// "From radiation": because of the ability that comes with rad counters. [CR 729.1a]
        #[serde(default, skip_serializing_if = "is_false")]
        radiation: bool,
        /// How much life is lost this way in all.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        slot: Option<Slot>,
    },
    /// "[who]'s life total becomes [to]." [CR 119.5]
    SetLife {
        who: Ref,
        to: Value,
    },
    /// "[who] owns [what]" from now on, as cards for ante say. [CR 407.3]
    Own {
        #[serde(default = "you")]
        who: Ref,
        what: Ref,
    },
    /// "Those creatures fight each other". [CR 701.14]
    Fight(Ref, Ref),
    /// "Exchange your life total with this creature's power". [CR 701.12g]
    ExchangeNumbers(Number, Number),
    /// Exchange cards in one zone with cards in another, which works even if there are none in
    /// one of them, unless it is a permanent that is exchanged. If that is attached to
    /// something, the other card will be. [CR 701.12d, 701.12e, 701.12f]
    ExchangeCards {
        what: Ref,
        from: Zone,
        with: Ref,
        in_zone: Zone,
    },
    /// "Double the number of each kind of counter on [that]", or of one kind. [CR 701.10e]
    DoubleCounters {
        on: Ref,
        #[serde(default)]
        kind: Option<CounterKind>,
    },
    /// Two players exchange life totals. [CR 119.7, 119.8]
    ExchangeLife(Ref),
    /// "Redistribute any number of [these] players' life totals": each of them gets one of those.
    /// [CR 119.7, 119.8]
    RedistributeLife(Ref),
    Draw {
        who: Ref,
        #[serde(default = "value_one")]
        count: Value,
        /// The cards drawn by this, not those drawn instead. [CR 121.6c]
        #[serde(default)]
        slot: Option<Slot>,
    },
    /// Each player chooses that many cards of theirs. [CR 701.9b]
    Discard {
        who: Ref,
        #[serde(default = "value_one")]
        count: Value,
        /// Only cards like this. Anything if there is nothing here.
        #[serde(default)]
        what: Vec<Filter>,
        /// "At random".
        #[serde(default)]
        random: bool,
        /// "That player discards that card": these, which somebody else has chosen.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        these: Option<Ref>,
        /// The cards discarded, where they are now. Not those nobody can see there: what they
        /// are is undefined. [CR 701.9c]
        #[serde(default)]
        slot: Option<Slot>,
    },
    /// They flip so many coins. How many they win is `Stored(slot)`, and `Slot(slot)` is those who
    /// won any. [CR 705.1, 705.2]
    FlipCoin {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default = "value_one")]
        count: Value,
        /// "Until you lose a flip".
        #[serde(default, skip_serializing_if = "is_false")]
        until_lost: bool,
        /// Only about heads and tails: nobody wins or loses, and heads are counted.
        #[serde(default, skip_serializing_if = "is_false")]
        uncalled: bool,
        slot: Slot,
    },
    /// They roll so many dice at once. The result is `Stored("[slot]")`; of several, that is their
    /// sum, and they are `Stored("[slot] 1")` and so on, which can be compared: "doubles".
    /// [CR 706.1, 706.1a, 706.2, 706.4, 706.5]
    RollDice {
        #[serde(default = "you")]
        who: Ref,
        sides: u32,
        #[serde(default = "value_one")]
        count: Value,
        /// "And add [this]", to each of them.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        plus: Option<Value>,
        /// "And store those results on it". [CR 706.8, 706.8a]
        #[serde(default, skip_serializing_if = "is_false")]
        store: bool,
        slot: Slot,
    },
    /// "Roll the planar die." As the special action, the next one costs more. [CR 901.9]
    RollPlanarDie {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default, skip_serializing_if = "is_false")]
        special: bool,
    },
    /// "Reroll any number of this creature's stored results". [CR 706.8b]
    RerollStored,
    /// A results table: do what is said for this result. "Roll again" is `Process`, around all of
    /// it. [CR 706.3, 706.3a, 706.3b, 706.3c]
    Table {
        of: Value,
        rows: Vec<Row>,
    },
    /// Put that many cards from the top of their library into their graveyard.
    /// [CR 701.17]
    Mill {
        who: Ref,
        #[serde(default = "value_one")]
        count: Value,
        /// "The milled cards", if everybody can see where they went. [CR 701.17c]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        slot: Option<Slot>,
    },
    /// Show cards to everybody, or to `to`: "look at". [CR 701.20]
    Reveal {
        what: Ref,
        #[serde(default = "everybody")]
        to: Ref,
    },
    /// "[who] searches [of]'s [zones] for [up to max] [what]". The cards found are
    /// stored in `slot`. Without a quality in `what`, as many as possible have to be
    /// found; otherwise those in hidden zones need not be. "Outside the game" can be
    /// among the zones. [CR 701.23, 701.23j]
    Search {
        #[serde(default = "you")]
        who: Ref,
        /// Their own, unless it says otherwise.
        #[serde(default)]
        of: Option<Ref>,
        /// "May search". Those who do are stored in this slot.
        #[serde(default)]
        optional: Option<Slot>,
        #[serde(default = "library")]
        zones: Vec<Zone>,
        #[serde(default)]
        what: Vec<Filter>,
        /// `Slot("them")` in it is each of those who search. [CR 608.2e, 701.23i]
        #[serde(default = "value_one")]
        max: Value,
        /// "Reveal it". [CR 701.23e]
        #[serde(default)]
        reveal: bool,
        /// Another part of the same search: "for a Forest card and a Plains card". The card
        /// found first can't be found again. [CR 701.23h]
        #[serde(default)]
        again: bool,
        /// "With different names", for example.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        together: Vec<Together>,
        /// "Up to [max]": they may find fewer in a zone that everybody can see as well.
        #[serde(default, skip_serializing_if = "is_false")]
        up_to: bool,
        slot: Slot,
    },
    /// "[who] exiles cards from the top of their library until they exile a [until]": one after
    /// another. The last one is in `slot` if it is like that, and all of them are in `all`.
    ExileUntil {
        #[serde(default = "you")]
        who: Ref,
        until: Vec<Filter>,
        /// "Until they exile two of them", which are then all in `slot`.
        #[serde(default = "value_one", skip_serializing_if = "is_value_one")]
        count: Value,
        slot: Slot,
        all: Slot,
    },
    /// "Unattach [this]." [CR 701.3d]
    Unattach(Ref),
    /// "All damage already dealt to it is healed." [CR 701.69a]
    Heal(Ref),
    /// "Starting with you, each player votes for". No other choice is a vote.
    /// [CR 701.38a, 701.38b, 701.38c]
    Vote(Ballot),
    /// "[who] faces a villainous choice — [this], or [that]". That player is in `slot` then.
    /// [CR 701.55a]
    VillainousChoice {
        who: Ref,
        slot: Slot,
        options: Vec<Effects>,
        /// This one player has begun to face it, and chooses now.
        #[serde(default, skip_serializing_if = "is_false")]
        now: bool,
    },
    /// "[who] shuffles", all of their library but `except`. [CR 701.24a, 701.24b]
    Shuffle {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default)]
        except: Option<Ref>,
    },
    /// "Put them back in any order": these cards, first to last, go on top of the
    /// library they are in, the first on top. [CR 401.4]
    Arrange(Ref),
    Destroy(Ref),
    /// Directly after another instruction: those that it really destroyed, tapped, untapped, or
    /// moved, or put counters on or removed them from, are in this slot, as they were before.
    /// "Destroyed this way". [CR 608.2h]
    ThisWay(Slot),
    /// "Destroy [that]. It can't be regenerated." [CR 701.19c]
    DestroyForGood(Ref),
    /// [CR 701.19a]
    Regenerate(Ref),
    /// "[A source like this] of your choice". [CR 609.7a, 120.7]
    ChooseSource {
        #[serde(default)]
        what: Vec<Filter>,
        slot: Slot,
    },
    /// What was sacrificed is stored in `slot`, as it was on the battlefield.
    /// [CR 701.21]
    Sacrifice {
        who: Ref,
        what: Vec<Filter>,
        #[serde(default = "value_one")]
        count: Value,
        #[serde(default)]
        slot: Option<Slot>,
        /// "Exploits": what this is, done by the source of the ability.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        act: Option<Act>,
    },
    /// Move objects. New objects are stored in `slot`.
    Move {
        what: Ref,
        to: Zone,
        /// Effects that refer to what moves find it where this puts it, unless that is a hidden
        /// zone. [CR 400.7k]
        #[serde(default, skip_serializing_if = "is_false")]
        still: bool,
        #[serde(default)]
        bottom: bool,
        /// "Third from the top" is 3. [CR 401.7]
        #[serde(default, skip_serializing_if = "is_zero")]
        nth: u32,
        /// "Just beneath the top X cards". [CR 401.7]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        beneath: Option<Value>,
        /// In a random order.
        #[serde(default)]
        random: bool,
        /// Whose control they enter the battlefield under.
        #[serde(default)]
        under: Under,
        /// Who puts them onto the battlefield, if it isn't you: "that player puts it onto the
        /// battlefield". `Slot("it")` is the card. [CR 110.2a]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        put_by: Option<Box<Ref>>,
        /// "Exile it haunting [that]", or "encoded on [that]". [CR 702.55a, 702.99a]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        tied_to: Option<Ref>,
        /// They enter the battlefield tapped.
        #[serde(default)]
        tapped: bool,
        /// They enter the battlefield with these counters. [CR 122.6]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        counters: Vec<(CounterKind, Value)>,
        /// "With the noted number and kind of counters on it": what this has, or had as it left.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        counters_of: Option<Ref>,
        /// They enter the battlefield attacking or blocking.
        #[serde(default)]
        combat: Option<InCombat>,
        /// "It's a black Zombie in addition to its other colors and types": it enters the
        /// battlefield that way. Not for "becomes" or "gains", which is another effect
        /// after this one. [CR 611.2e]
        #[serde(default)]
        being: Vec<Modify>,
        /// They enter the battlefield face down, or are exiled face down.
        /// [CR 406.3, 708.3]
        #[serde(default)]
        face_down: Option<PutFaceDown>,
        /// They enter the battlefield transformed, or converted. [CR 712.11a]
        #[serde(default, skip_serializing_if = "is_false")]
        transformed: bool,
        /// They enter the battlefield flipped. [CR 110.5b, 710.2]
        #[serde(default, skip_serializing_if = "is_false")]
        flipped: bool,
        /// What is stored in these slots is `Linked` to the permanent, before it enters:
        /// a copy of it is made from what it was in the graveyard. [CR 607.2, 707.14]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        remembers: Vec<Slot>,
        /// What an Aura enters the battlefield attached to. If that is missing or
        /// can't be enchanted, the Aura stays where it is. [CR 303.4i]
        #[serde(default)]
        attached: Option<Ref>,
        /// "Only [creatures] can be enchanted this way": what else an Aura can enter attached to.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        onto: Option<Arc<[Filter]>>,
        /// "Puts it onto the stack as a copy of the original spell": with all that was announced
        /// for that, though it isn't cast. [CR 707.2, 707.10]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        as_spell: Option<Ref>,
        #[serde(default)]
        slot: Option<Slot>,
    },
    /// These get a continuous effect. What it applies to and all numbers are settled now.
    /// [CR 611.2, 611.2c, 611.2d]
    Lasting {
        #[serde(default = "this")]
        what: Ref,
        does: Vec<Modify>,
        #[serde(default)]
        until: Until,
        /// What is stored in these slots is `Linked` to the abilities that they get.
        /// [CR 607.2a]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        remembers: Vec<Slot>,
        /// "You may pay [cost] to end this effect", any time you have priority.
        /// [CR 116.2c]
        #[serde(default)]
        end: Option<Vec<Cost>>,
    },
    /// Turn permanents face down, or face up. [CR 708.2a, 708.8]
    TurnFaceDown(Ref),
    /// "Turn [that] face down. It's a 2/2 Cyberman artifact creature": with only these
    /// characteristics. [CR 708.2, 708.2a]
    TurnFaceDownAs {
        what: Ref,
        being: Vec<Modify>,
    },
    TurnFaceUp(Ref),
    /// "Transform [that]", or "convert [that]". [CR 701.27a, 701.28a]
    Transform(Ref),
    /// "Creatures can't block this turn", "your opponents can't cast spells this turn",
    /// "you may play an additional land this turn": for that time, it is as though an
    /// ability of yours said so, about anything it applies to by then. [CR 611.2c, 613.11]
    Rules {
        /// Whose abilities they are like, if not yours: "that player may play that card this turn".
        /// For several players, each of them has one. `You` in `until` is still you.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        who: Option<Ref>,
        rules: Vec<Ability>,
        #[serde(default)]
        until: Until,
        /// A separate effect for each of these, which is `Slot("it")` in the rules: "to each of
        /// any number of creatures". [CR 615.11]
        #[serde(default)]
        each: Option<Ref>,
    },
    /// "The next [what] spell you cast this turn": when you put one on the stack, it gets
    /// a continuous effect. In `rules`, it is `Affected::Next` or `Slot("it")`.
    /// [CR 611.2f]
    NextSpell {
        /// Whose spell: "the next spell they cast".
        #[serde(default = "you")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        does: Vec<Modify>,
        #[serde(default)]
        rules: Vec<Ability>,
        #[serde(default)]
        until: Until,
    },
    /// "Change the text of [what] by replacing all instances of one [kind] with another."
    /// `You` choose both words now, unless it says which the new one is. [CR 612.1, 612.2]
    ChangeText {
        what: Ref,
        kinds: Vec<WordKind>,
        #[serde(default)]
        to: Option<Word>,
        /// The new word can't be one of these.
        #[serde(default)]
        not: Vec<Word>,
        #[serde(default)]
        until: Until,
    },
    /// "Exchange the text boxes of" two objects. [CR 612.5, 701.12h]
    ExchangeText {
        what: Ref,
        #[serde(default)]
        until: Until,
    },
    /// "[what] becomes a copy of [of]", except for some things. What is copied is settled
    /// now. [CR 707.2, 707.2a, 707.2b, 707.4]
    BecomeCopy {
        #[serde(default = "this")]
        what: Ref,
        of: Ref,
        #[serde(default)]
        except: Vec<Except>,
        #[serde(default = "forever")]
        until: Until,
    },
    /// "Exchange control of" two permanents or spells: all of it, or nothing. Those
    /// exchanged are in `slot`. [CR 701.12a, 701.12b]
    ExchangeControl {
        what: Ref,
        #[serde(default)]
        slot: Option<Slot>,
    },
    /// "Copy [cards]", to cast the copies while this resolves. They are where the cards
    /// are, and in `slot`. [CR 707.12]
    CopyCard {
        what: Ref,
        /// "In exile": where the object is if it doesn't say.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        to: Option<Zone>,
        /// "Copy that card [n] times".
        #[serde(default = "value_one", skip_serializing_if = "is_value_one")]
        times: Value,
        slot: Slot,
    },
    /// "Create a copy of the card with the chosen name", which the card reference knows. The copy is
    /// outside the game. [CR 707.13]
    CopyNamedCard {
        name: Slot,
        slot: Slot,
    },
    /// "Attach [what] to [to]". [CR 701.3a]
    Attach {
        #[serde(default = "this")]
        what: Ref,
        to: Ref,
        /// "As though that were a creature". [CR 702.6e]
        #[serde(default)]
        as_creature: bool,
    },
    /// [CR 701.6]
    Counter(Ref),
    /// "Counter [what]. If that spell is countered this way, put it [to] instead of into its
    /// owner's graveyard." [CR 614.15, 701.6a]
    CounterTo {
        what: Ref,
        to: Zone,
        #[serde(default)]
        bottom: bool,
        #[serde(default)]
        under: Under,
    },
    Tap(Ref),
    Untap(Ref),
    /// "Put [count] [kind] counters on", or "[on] gets" for players. [CR 122.1]
    /// "Support N" is this for up to N targets. [CR 701.41a]
    PutCounters {
        kind: CounterKind,
        #[serde(default = "value_one")]
        count: Value,
        /// With `who`, `Slot("them")` in it is each of these players.
        on: Ref,
        /// Who puts them, if it isn't you: "each player puts a counter on it". [CR 122.6]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        who: Option<Ref>,
        /// How many are put this way in all.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        slot: Option<Slot>,
    },
    /// All of them if there is no count, and of every kind if none is named. With a count but no
    /// kind it is that many counters in all, which its controller chooses.
    RemoveCounters {
        #[serde(default)]
        kind: Option<CounterKind>,
        #[serde(default)]
        count: Option<Value>,
        from: Ref,
        /// "Up to that many".
        #[serde(default, skip_serializing_if = "is_false")]
        up_to: bool,
    },
    /// The same, putting them somewhere else at the same time. [CR 122.5]
    MoveCounters {
        #[serde(default)]
        kind: Option<CounterKind>,
        #[serde(default)]
        count: Option<Value>,
        from: Ref,
        onto: Ref,
        #[serde(default, skip_serializing_if = "is_false")]
        up_to: bool,
        /// "Of each kind not on [onto]": the count is for each of those.
        #[serde(default, skip_serializing_if = "is_false")]
        lacking: bool,
    },
    /// "[who] puts the same number and kind of counters on [on]": as those that this triggered on.
    /// [CR 122.6]
    TheseCounters {
        on: Ref,
        /// Who puts them, if it isn't you.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        who: Option<Ref>,
        /// "One of each of those kinds".
        #[serde(default, skip_serializing_if = "is_false")]
        one_each: bool,
    },
    /// "Put its counters on": as many as something has, or had when it left.
    /// [CR 122.8, 122.9]
    SameCounters {
        #[serde(default)]
        kind: Option<CounterKind>,
        of: Ref,
        on: Ref,
    },
    /// "[who] creates [count] [token] tokens". They are stored in `slot`. [CR 111.1]
    Create {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default = "value_one")]
        count: Value,
        token: Token,
        #[serde(default)]
        tapped: bool,
        /// "Attached to [this]". For each of several, a token of its own. [CR 303.4i]
        #[serde(default)]
        attached: Option<Ref>,
        #[serde(default)]
        combat: Option<InCombat>,
        /// "For each [opponent]": that many for each of these players. `Filter::MadeFor` tells
        /// them apart. [CR 702.141a]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        for_each: Option<Ref>,
        /// "With [N] [kind] counters on it." [CR 122.6, 701.53a]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        counters: Vec<(CounterKind, Value)>,
        #[serde(default)]
        slot: Option<Slot>,
    },
    /// "[who] gets an emblem with [abilities]." [CR 114.2]
    Emblem {
        #[serde(default = "you")]
        who: Ref,
        /// Few have one. [CR 701.54c]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        name: Option<Arc<str>>,
        abilities: Vec<Ability>,
        /// Not an emblem: "until end of turn, any time you could activate a mana ability, you may
        /// [cost]. If you do, add {C}." It is there like one with that ability until the end of the
        /// turn. [CR 118.12, 605.3a, 514.2]
        #[serde(default, skip_serializing_if = "is_false")]
        this_turn: bool,
    },
    /// "Each player ...", "for each of them ...": all of this for the first, then for the next.
    /// Players come in turn order. Of several objects, the first player in turn order who
    /// controls any chooses the next. [CR 101.4, 701.44d]
    ForEach {
        what: Ref,
        slot: Slot,
        #[serde(rename = "do")]
        does: Effects,
        /// "Starting with the next opponent in turn order": you, if you are one of them, are the
        /// last. [CR 101.4]
        #[serde(default, skip_serializing_if = "is_false")]
        after_you: bool,
    },
    /// "For each kind of counter on [of]": all of this for one kind, then for the next. A
    /// `CounterKind` of "=" and `slot` in it is that kind, as after `Words::CountersOn`. Which kinds
    /// there are is settled before the first. [CR 122.1]
    ForEachKind {
        of: Ref,
        slot: Slot,
        #[serde(rename = "do")]
        does: Effects,
    },
    /// A keyword action: "scry 2" is `Act(act: Scry, count: N(2))`. If something does it or if
    /// it is done to something, as in "this creature explores", that is `what`. (CR 701)
    Act {
        act: Act,
        #[serde(default = "you")]
        who: Ref,
        #[serde(default = "this")]
        what: Ref,
        #[serde(default = "value_one")]
        count: Value,
        /// "Amass [subtype] N".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        kind: Option<Subtype>,
        /// Who won a clash, the creature chosen, or the like.
        #[serde(default)]
        slot: Option<Slot>,
    },
    /// "[what] is no longer goaded". [CR 701.15a]
    NoLongerGoaded(Ref),
    /// "It's no longer suspected". [CR 701.60a]
    NoLonger {
        #[serde(default = "this")]
        what: Ref,
        is: Designation,
    },
    /// Only in `Cost::Do`, at its end: what was stored as numbers is known to what is paid for.
    KeepPaid,
    /// Only in `keywords.ron`: the cumulative upkeep of this has been paid, or not.
    /// [CR 702.24a]
    UpkeepPaid(bool),
    /// The keyword action has been done, for `When::Does`. [CR 701.22d]
    Did {
        act: Act,
        who: Ref,
        #[serde(default)]
        what: Option<Ref>,
        #[serde(default = "value_one")]
        count: Value,
        /// The other object it is about: what it was done to by `what`.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        to: Option<Ref>,
    },
    /// "Give each one additional counter of each kind already there." [CR 701.34a]
    OneMoreOfEach(Ref),
    /// Refer to what `what` is now as `Ref::Slot(slot)` later: "those cards".
    Note {
        what: Ref,
        slot: Slot,
        /// As what this player has chosen, for `Ref::ChosenBy`. [CR 608.2e]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<Ref>,
    },
    /// Remember what a copy of this would be, for `Ability::IsCopy`. [CR 707.2c]
    RememberCopy {
        of: Ref,
        slot: Slot,
    },
    /// Work out a number and remember it as `Value::Stored(slot)`: "that much".
    Remember {
        slot: Slot,
        value: Value,
        /// A number of this player's own, which is `Value::NumberOf`: "the life they paid".
        #[serde(default)]
        by: Option<Ref>,
    },
    /// Choose a number and remember it. [CR 107.1c]
    ChooseNumber {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default)]
        min: u32,
        max: Value,
        /// "At random": nobody chooses.
        #[serde(default, skip_serializing_if = "is_false")]
        random: bool,
        /// "Each player secretly chooses a number. Then those numbers are revealed": all of `who`
        /// do, in turn order, each with a number of their own: `Value::NumberOf`,
        /// `Filter::ChoseNumber`.
        #[serde(default, skip_serializing_if = "is_false")]
        secret: bool,
        slot: Slot,
    },
    /// "Copy [spell or ability]. You may choose new targets." [CR 707.10, 700.2g]
    Copy {
        /// Who copies it, and controls the copy.
        #[serde(default = "you")]
        who: Ref,
        what: Ref,
        #[serde(default = "value_one")]
        count: Value,
        #[serde(default)]
        new_targets: bool,
        /// "For each [of these] it could target": each of its targets is that one, or there is
        /// no such copy. [CR 707.10d]
        #[serde(default)]
        each: Option<Ref>,
        /// "The copy targets [this]". If there are several, one of them is chosen. [CR 707.10e]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        at: Option<Ref>,
        #[serde(default)]
        except: Vec<Except>,
        /// The copies: "that copy gains haste".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        slot: Option<Slot>,
    },
    /// "Double the value of X" of a spell on the stack. [CR 107.3a, 701.10a]
    DoubleX(Ref),
    /// "Change the target(s) of" or "choose new targets for". [CR 115.7, 700.2f]
    ChangeTargets {
        what: Ref,
        how: Change,
        /// What the new target has to be, if the effect says so.
        #[serde(default)]
        to: Option<Ref>,
        /// "The spell's controller may choose new targets for it": who chooses, if not you.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        by: Option<Ref>,
    },
    If {
        cond: Condition,
        then: Effects,
        #[serde(default)]
        or_else: Effects,
    },
    /// "[Do this] X times", one after the other: how often is settled first. [CR 608.2c]
    Times {
        times: Value,
        #[serde(rename = "do")]
        does: Effects,
    },
    /// "[does]. If [again], repeat this process."
    Process {
        does: Effects,
        again: Condition,
    },
    /// "[who] may [then]. If they don't, [or_else]." [CR 603.5]
    May {
        #[serde(default = "you")]
        who: Ref,
        then: Effects,
        #[serde(default)]
        or_else: Effects,
    },
    /// "[who] may pay [cost]. If they do, [then]. If they don't, [or_else]."
    /// "Counter it unless its controller pays" is `or_else: [Counter(...)]`.
    /// With `must`, "[pay]. If they do, [then]": they pay if they can. [CR 118.12]
    MayPay {
        #[serde(default)]
        must: bool,
        #[serde(default = "you")]
        who: Ref,
        cost: Vec<Cost>,
        /// "You may pay {X}", without saying what X is: they choose it now.
        /// [CR 107.3f]
        #[serde(default)]
        choose_x: bool,
        /// "Any number of times": how often is X, and it isn't paid at all if that is 0. So
        /// "when you pay this cost one or more times" is `then`, with X. [CR 603.12a]
        #[serde(default, skip_serializing_if = "is_false")]
        any_number: bool,
        /// "where X is less than or equal to", or "up to [three] times".
        #[serde(default)]
        max_x: Option<Value>,
        #[serde(default)]
        then: Effects,
        #[serde(default)]
        or_else: Effects,
    },
    /// Choose objects without targeting; store them in `slot`. [CR 608.2d, 700.8d]
    Choose {
        #[serde(default = "you")]
        who: Ref,
        from: Vec<Filter>,
        #[serde(default = "value_one")]
        min: Value,
        #[serde(default = "value_one")]
        max: Value,
        /// The order of the choices matters, first to last.
        #[serde(default)]
        ordered: bool,
        /// "At random": nobody chooses.
        #[serde(default, skip_serializing_if = "is_false")]
        random: bool,
        /// "With different names", for example.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        together: Vec<Together>,
        slot: Slot,
    },
    /// Choose a color, a creature type, or one of some words, and remember it for
    /// `Filter::Chosen` and the like. [CR 607.2d, 607.2f]
    ChooseWord {
        #[serde(default = "you")]
        who: Ref,
        from: Words,
        /// "Another color": not what was chosen as one of these.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        other_than: Vec<Slot>,
        /// "A creature type other than Wall".
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        except: Vec<Word>,
        /// "Each player secretly chooses [A] or [B]": all of `who` do: `Filter::ChoseWord`. Only
        /// for `Named` words.
        #[serde(default, skip_serializing_if = "is_false")]
        secret: bool,
        slot: Slot,
    },
    /// Remember what is in a slot, be it objects, players, a number, or a word, for the
    /// source's linked abilities: "assimilated with [this]" too. [CR 701.72c]
    /// They find it with `Ref::Linked`, `Value::Stored`,
    /// `Filter::Chosen`, and so on. [CR 607.1, 607.2e]
    Link(Slot),
    /// The same, and what was remembered under this name before is forgotten: "the last chosen
    /// player".
    LinkAnew(Slot),
    /// The same for a word, with those remembered under this name before: "a name chosen for
    /// this" is any of them. [CR 607.2d]
    LinkAlso(Slot),
    /// The same as `Link`, for the abilities of another object, those that it was given as it was
    /// created: "create a token that's a copy of it, except it has 'When this token leaves the
    /// battlefield, return the exiled card'". [CR 607.2]
    LinkTo(Slot, Ref),
    /// Change the event that an `Instead::First` is about.
    Change(Vec<Instead>),
    /// "Exile [what] until [host] leaves the battlefield." If it already has, nothing
    /// happens. No ability triggers to return them. [CR 610.3]
    ExileUntilLeaves {
        what: Ref,
        #[serde(default = "this")]
        host: Ref,
    },
    /// "Exile [what] until [an opponent] becomes the monarch". [CR 610.3]
    ExileUntilMonarch {
        what: Ref,
        who: Ref,
    },
    /// Create a delayed triggered ability. [CR 603.7]
    Delayed {
        ability: Arc<Triggered>,
        /// "This turn": it can trigger more than once until then. [CR 603.7b]
        #[serde(default)]
        this_turn: bool,
        /// "When you next": only once even so.
        #[serde(default)]
        next: bool,
        /// "For the rest of the game", every time.
        #[serde(default, skip_serializing_if = "is_false")]
        always: bool,
        /// "Until your next turn, whenever ...": every time until then. [CR 603.7b, 611.2a]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        until: Option<Until>,
        /// "Unless [they] pay [cost] before that step": once, any time they have priority until it
        /// triggers. [CR 116.2c]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        unless: Option<(Ref, Vec<Cost>)>,
    },
    /// "Distribute [total] among [these]", "divided as [who] chooses": each of them gets at least
    /// one, and how much that is, is `Value::AmountFor(slot, ..)`. Which they are has been chosen
    /// before, and no more of them than there is to divide. Nothing here is a target.
    Divide {
        #[serde(default = "you")]
        who: Ref,
        total: Value,
        among: Ref,
        slot: Slot,
    },
    /// "[who] may cast one of [what]" (or `any_number`) "without paying its mana cost" while this
    /// resolves. [CR 608.2g]
    CastFree {
        #[serde(default = "you")]
        who: Ref,
        what: Ref,
        /// "They cast it if able", so they don't choose whether to, unless the spell costs
        /// something that they don't have to pay or show. [CR 118.8c]
        #[serde(default, skip_serializing_if = "is_false")]
        must: bool,
        /// "Any number of" them, one after the other in the order they choose. [CR 707.12a]
        #[serde(default)]
        any_number: bool,
        /// "Play" rather than "cast", so it can be a land if they could play one now, whatever
        /// the time. [CR 305.2a, 305.2b, 305.3]
        #[serde(default, skip_serializing_if = "is_false")]
        play: bool,
        /// "If the resulting spell is [like this]", for cards that can be cast as several things.
        /// [CR 701.57a, 702.85a]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        only: Vec<Filter>,
        /// "Cast it transformed". [CR 310.12b, 712.8a]
        #[serde(default, skip_serializing_if = "is_false")]
        transformed: bool,
        /// "Cast it face down as a 2/2 creature spell", whatever it is. [CR 708.2, 708.4]
        #[serde(default, skip_serializing_if = "is_false")]
        masked: bool,
        /// The spells that were cast, or the lands played, for "if you do" and "if you don't".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        slot: Option<Slot>,
    },
    /// "You may cast [what] by paying [cost] rather than paying its mana cost" while this
    /// resolves. Whether it was cast like this is asked with `Paid(name)`. [CR 608.2g, 118.9]
    CastFor {
        #[serde(default = "you")]
        who: Ref,
        what: Ref,
        cost: Vec<Cost>,
        #[serde(default)]
        name: Option<Slot>,
        /// "Play" rather than "cast", as for `CastFree`.
        #[serde(default, skip_serializing_if = "is_false")]
        play: bool,
        /// These two are as for `CastFree`.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        only: Vec<Filter>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        slot: Option<Slot>,
    },
    /// "[who] may cast [what]" now, for what it costs. [CR 608.2g]
    CastPaying {
        #[serde(default = "you")]
        who: Ref,
        what: Ref,
        /// "Play" rather than "cast", as for `CastFree`.
        #[serde(default, skip_serializing_if = "is_false")]
        play: bool,
        /// "If able", they have to. If it proves illegal, they need not try again.
        #[serde(default, skip_serializing_if = "is_false")]
        must: bool,
        /// They can activate mana abilities "only if mana they produce is spent" on it, or on
        /// others of those. [CR 724.7]
        #[serde(default, skip_serializing_if = "is_false")]
        spend_all: bool,
        /// "Pay its [suspend] cost rather than its mana cost": the cost of this keyword ability of
        /// it, whichever if it has several. [CR 118.9]
        #[serde(default, skip_serializing_if = "Option::is_none")]
        word: Option<Keyword>,
        /// "By paying [cost] in addition to its other costs." [CR 118.8]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        plus: Vec<Cost>,
        /// These two are as for `CastFree`.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        only: Vec<Filter>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        slot: Option<Slot>,
    },
    /// "After this phase, there is an additional ...". With `who`, "[who] gets", which
    /// does nothing in the turn of another player. [CR 500.8, 500.9, 500.10a]
    Extra {
        what: Vec<Extra>,
        #[serde(default)]
        after: After,
        #[serde(default = "value_one")]
        count: Value,
        #[serde(default)]
        who: Option<Ref>,
        /// "At the beginning of that combat, ...": triggers of each phase that this adds, once
        /// each. Not with steps.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        with: Vec<Arc<Triggered>>,
    },
    /// "[who] takes an extra turn after this one." [CR 500.7]
    ExtraTurn {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default = "value_one")]
        count: Value,
        /// "Skip the untap step of that turn." [CR 614.10]
        #[serde(default)]
        skips: Vec<Step>,
        /// "At the beginning of that turn's end step, ...", once.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        with: Vec<Arc<Triggered>>,
        /// "During that turn, ...". [CR 611.2c]
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        rules: Vec<Ability>,
    },
    /// "[what] is attacking" or "blocks [that creature]". [CR 508.4, 509.1g]
    Join {
        what: Ref,
        combat: InCombat,
    },
    /// "Target creature becomes blocked." [CR 509.1h]
    BecomeBlocked(Ref),
    /// [CR 506.4]
    RemoveFromCombat(Ref),
    /// "Remove [it] from combat. Creatures it was blocking that had become blocked by only that
    /// creature this combat become unblocked." [CR 506.4, 509.1h]
    Unblock(Ref),
    /// Of two blocking creatures: "if each of those creatures could block all creatures that the
    /// other is blocking, remove both of them from combat. Each one then blocks all creatures the
    /// other was blocking". Of two attacking ones: "if each could be blocked by all creatures that
    /// the other is blocked by, each creature that's blocking exactly one of them stops blocking it
    /// and is blocking the other". [CR 506.4, 509.1b]
    SwapBlocks(Ref),
    /// "[out] phase out", and at the same time all phased-out permanents like `back` phase in.
    /// [CR 702.26]
    Phase {
        #[serde(default)]
        out: Option<Ref>,
        #[serde(default)]
        back: Option<Vec<Filter>>,
    },
    /// "[what] phases out until [host] leaves the battlefield". [CR 610.4]
    PhaseOutUntilLeaves {
        what: Ref,
        #[serde(default = "this")]
        host: Ref,
        /// "Tap it as it phases in this way".
        #[serde(default)]
        tapped: bool,
    },
    /// "[who] reselects which player or permanent [what] is attacking." [CR 508.7]
    Reselect {
        #[serde(default = "you")]
        who: Ref,
        what: Ref,
        /// "Which player": it can't be a permanent.
        #[serde(default)]
        players: bool,
        /// "[They] are now attacking [that player]", without a choice.
        #[serde(default)]
        to: Option<Ref>,
    },
    /// "The game is a draw." [CR 104.4c]
    DrawGame,
    /// "Reverse the game's turn order." Who sits to whose left doesn't change. [CR 103.8, 500.1]
    ReverseTurnOrder,
    /// [CR 104.2b]
    WinGame(Ref),
    /// [CR 104.3e]
    LoseGame(Ref),
    /// Pair these two creatures, as long as both are creatures that you control. Nothing
    /// happens if that isn't so now, or if one is paired. [CR 702.95a, 702.95c, 702.95d]
    Pair(Ref, Ref),
    /// "When you do, ..." [CR 603.12]
    Reflexive {
        body: Arc<Body>,
        /// "Where X is [value]", as it is now.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        x: Option<Value>,
    },
}

/// Types of mana to choose among. If there are none, no mana is made. [CR 106.5]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Palette {
    These(Vec<ManaType>),
    /// One of the five. [CR 105.4]
    AnyColor,
    /// "The chosen color". Nothing if none was chosen. [CR 607.5a]
    Chosen(Slot),
    /// "Either of the circled colors": those on this card, or whatever it copies. [CR 207.5]
    Circled,
    /// "Any type that land produced", in an ability that triggers on that.
    Triggering,
    /// "A color of a permanent you control".
    ColorsOf(Ref),
    /// "Any color in your commander's color identity". Nothing without one. [CR 903.4f]
    CommanderIdentity,
    /// "Any type that a land you control could produce", or only "any color".
    /// [CR 106.7]
    CouldProduce {
        what: Ref,
        #[serde(default)]
        colors_only: bool,
    },
    /// "Any color chosen as you drafted cards named [this]". [CR 905.2b]
    Noted(Arc<str>),
    /// "{U} or one mana of the chosen color": any of these.
    AnyOf(Vec<Palette>),
}

/// What mana is spent on. [CR 106.6]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Spending {
    /// "To cast [filters] spells".
    Cast(Vec<Filter>),
    /// "To activate abilities of [filters]".
    Activate(Vec<Filter>),
    /// "On equip abilities": those of a keyword, whatever they are of.
    Word(Keyword),
    /// "On costs that contain {X}".
    ForX,
    /// "To pay a cost that contains {C}".
    ForColorless,
    /// "To pay cumulative upkeep costs". [CR 702.24a]
    Upkeep,
    /// "To turn creatures face up", "to unlock doors", "to foretell cards", of what is like this.
    Special {
        of: SpecialCost,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// "This mana can't be spent to pay generic mana costs": on anything else. [CR 107.4b]
    NotGeneric,
    /// "To cast a spell or activate an ability": one of these.
    AnyOf(Vec<Spending>),
    /// All of these at once, if two things say what it can be spent on.
    AllOf(Vec<Spending>),
    /// Anything else: "this mana can't be spent to ...".
    Except(Box<Spending>),
}

/// A special action with a cost. [CR 116.2b, 116.2h, 116.2m]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum SpecialCost {
    /// For whatever cost that is done, also the two that follow.
    TurnFaceUp,
    /// Only for a morph or megamorph cost. [CR 702.37b, 702.37e]
    Morph,
    /// Only for the mana cost of a creature that was manifested. [CR 701.40b]
    Manifested,
    Foretell,
    Unlock,
    Plot,
}
impl SpecialCost {
    /// Whether what is said about this one is about that one.
    pub(crate) fn covers(self, that: Self) -> bool {
        self == that || self == Self::TurnFaceUp && matches!(that, Self::Morph | Self::Manifested)
    }
}
/// Something other than mana that was used to activate an ability or cast a spell.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Payment {
    /// How much life was paid. [CR 118.3b]
    Life,
    /// How many loyalty counters were removed. [CR 606.4]
    Loyalty,
    /// How many permanents were sacrificed. [CR 701.21a]
    Sacrificed,
}
impl Payment {
    /// Where the number is kept.
    pub(crate) fn slot(self) -> Slot {
        match self {
            Payment::Life => "#life paid",
            Payment::Loyalty => "#loyalty paid",
            Payment::Sacrificed => "#sacrificed",
        }
        .into()
    }
}

/// How long mana isn't lost. [CR 106.4, 500.5]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Keep {
    EndOfCombat,
    EndOfTurn,
}

/// "When that mana is spent to [on], [body]." The spell, or the source of the
/// ability, is `Ref::Triggering`, and an ability on the stack `TriggeringOther`. [CR 106.6]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WhenSpent {
    pub on: Spending,
    pub body: Arc<Body>,
    /// "If that mana is spent on": at once, without a trigger.
    #[serde(default)]
    pub at_once: bool,
}

/// Whose control permanents enter under. [CR 110.2, 110.2a]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Under {
    #[default]
    You,
    Owner,
    /// "Under target player's control". `Slot("it")` is the card.
    Player(Ref),
}

/// How the targets of something are changed. [CR 115.7]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Change {
    /// "Change the target(s)": all of them to others, or none. [CR 115.7a]
    All,
    /// "Change a target". [CR 115.7b]
    One,
    /// "Change any targets" or "choose new targets". [CR 115.7c, 115.7d]
    New,
    /// "Reselect the targets at random": each among all that are legal, the present one too. One
    /// for which there is none stays.
    Random,
}

fn this() -> Ref {
    Ref::This
}
fn one_boxed() -> Box<Value> {
    Box::new(Value::N(1))
}
fn you_boxed() -> Box<Ref> {
    Box::new(Ref::You)
}
pub(crate) fn is_unmodified(n: &i32) -> bool {
    *n == 0
}
pub(crate) fn is_zero(n: &u32) -> bool {
    *n == 0
}
fn is_value_one(v: &Value) -> bool {
    *v == Value::N(1)
}
pub(crate) fn is_false(b: &bool) -> bool {
    !b
}
fn you() -> Ref {
    Ref::You
}

/// A set of objects and players. An object found earlier is meant whatever it has become.
/// [CR 700.7]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Ref {
    /// The spell, or the source of the ability, which can be a scheme.
    /// [CR 109.2d, 113.7, 201.5, 201.5b, 314.7, 707.11]
    This,
    #[default]
    You,
    Opponents,
    /// "Your team": you and your teammates. [CR 102.4]
    Team,
    /// "That player's opponents".
    OpponentsOf(Box<Ref>),
    /// "The player to your left": the next one in turn order of those who are still playing.
    /// [CR 103.1]
    LeftOf(Box<Ref>),
    /// "The player to your right".
    RightOf(Box<Ref>),
    /// "The next player in the chosen direction": the word chosen for this slot is "left" or
    /// "right". Nobody if there is none.
    Toward(Slot, Box<Ref>),
    Players,
    /// "Your commander", wherever it is and as it is there. [CR 702.124e, 903.3e]
    Commanders,
    /// "The exiled cards used to craft" this. [CR 702.167c]
    CraftedWith,
    /// Those that are still legal. [CR 608.2b]
    Target(usize),
    Controller(Box<Ref>),
    Owner(Box<Ref>),
    /// Everything matching. "Your hand" and "your graveyard" are all cards in it. [CR 400.12]
    All(Vec<Filter>),
    /// The top cards of their libraries, highest first.
    Top {
        #[serde(default)]
        of: Box<Ref>,
        #[serde(default)]
        count: Box<Value>,
    },
    /// The bottom cards of their libraries, lowest first.
    Bottom {
        #[serde(default)]
        of: Box<Ref>,
        #[serde(default)]
        count: Box<Value>,
    },
    /// The cards from the top of their library down to the first one like this, or all of them:
    /// "until you reveal a creature card".
    TopUntil {
        #[serde(default = "you_boxed")]
        of: Box<Ref>,
        what: Vec<Filter>,
        /// "Until you reveal two of them".
        #[serde(default = "one_boxed", skip_serializing_if = "is_value_one")]
        count: Box<Value>,
    },
    /// All of these together, each once.
    Each(Vec<Ref>),
    /// Those of them that are like this, wherever they are.
    Those(Box<Ref>, Vec<Filter>),
    /// The object the trigger event was about, as it was then.
    Triggering,
    /// What this happened to last: "the last red instant or sorcery spell that dealt damage to you
    /// this turn". [CR 608.2i]
    Latest {
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
        #[serde(default)]
        during: During,
        #[serde(default)]
        to: Party,
    },
    /// What these are now, if they have changed zones since. "Return that card" is
    /// about `Now(Triggering)`. [CR 400.7e, 603.6e]
    Now(Box<Ref>),
    /// What these are attached to: "enchanted creature" is `Host(This)`. For an Aura
    /// that has left, what it was attached to. [CR 303.4b]
    Host(Box<Ref>),
    /// What `Effect::Note` has kept as chosen by these players, in this ability or, if it was
    /// linked, in one linked to it: "cards they exiled with this". [CR 607.2a]
    ChosenBy(Slot, Box<Ref>),
    /// What this spell was paid for with, or the spell that this permanent was, as far as it is
    /// there still: "each creature that convoked it" is `PaidWith("Convoke")`. [CR 702.51c]
    PaidWith(Slot),
    /// The top card of their supplementary deck in this part of the command zone.
    /// [CR 701.32b, 701.51b]
    TopOf(Zone, Box<Ref>),
    /// So many from the top of such a deck, or if it says so, from there down to the last of so many
    /// that are like this: "until you reveal five plane cards".
    TopCards {
        deck: Zone,
        #[serde(default = "you_boxed")]
        of: Box<Ref>,
        #[serde(default = "one_boxed")]
        count: Box<Value>,
        #[serde(default)]
        until: Vec<Filter>,
    },
    /// The player the trigger event was about.
    TriggeringPlayer,
    /// All of those that several events at once were about: "each of those opponents".
    TriggeringPlayers,
    /// The defending player: whom the attacking creature that this is about attacks, or
    /// whose planeswalker, or who protects the battle. [CR 508.5, 508.5a]
    Defender,
    /// The same for each of these attacking creatures: "+1/+0 for each land defending player
    /// controls" is about whom that one attacks. [CR 508.5a]
    DefenderFor(Box<Ref>),
    /// The attacking player, for abilities about who can block: whoever controls the creature that
    /// would be blocked. [CR 805.10c]
    AttackingPlayer,
    /// The other party to the trigger event: what was dealt damage, or the spell
    /// or ability doing the targeting.
    TriggeringOther,
    /// What this attacks, or attacked last this turn. [CR 702.49c]
    WhomAttacked(Box<Ref>),
    /// The last one of these, in the order in which they came: "the last card exiled with" it.
    Last(Box<Ref>),
    /// The sources of these abilities. [CR 113.7]
    SourceOf(Box<Ref>),
    /// What this happened to, each once, as it was then: "one of those sorcery spells" that a
    /// player has cast this turn. [CR 608.2h, 608.2i]
    Past {
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
        #[serde(default)]
        during: During,
    },
    /// "The player who controlled that creature the last time it became blocked by" that: whoever
    /// controlled these when this last happened to them this turn. [CR 608.2i]
    ControllerThen {
        of: Box<Ref>,
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
    },
    /// What is attached to these, or was as they left the battlefield. [CR 603.10a, 608.2h]
    AttachedTo(Box<Ref>),
    /// The creatures paired with these. [CR 702.95b]
    PairedWith(Box<Ref>),
    /// What this spell or ability on the stack targets. [CR 115.1]
    TargetsOf(Box<Ref>),
    /// What these cards haunt or are encoded on: "the creature it haunts".
    /// [CR 702.55b, 702.99b]
    TiedTo(Box<Ref>),
    /// What gave its source this ability: "enchanted creature has "... [this Aura]"".
    /// [CR 201.5a]
    Giver,
    /// What created the token, which is what `Giver` is in the abilities of a token. Only the
    /// engine writes this. [CR 607.1d]
    Maker(crate::types::ObjId),
    /// This player, whom an effect knew when it gave an ability to something. Only the engine writes
    /// this. [CR 702.16k]
    Known(crate::types::PlayerId),
    /// What the source's other ability put aside. [CR 607.2a, 607.2c, 607.2k]
    Linked(Slot),
    Slot(Slot),
}

/// How far something looks back. [CR 608.2i]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub enum During {
    #[default]
    Turn,
    /// This turn before what is happening now: "for the first time each turn" is
    /// `Compare(HowOften(when: .., during: Earlier), Eq, N(0))`, however much happens at once.
    Earlier,
    /// The turn before this one, whoever's it was.
    LastTurn,
    /// "This combat", or the last one of this turn.
    Combat,
    /// "During your last turn": the one before this one, or if this is yours, before it.
    YourLastTurn,
    /// "Since your last turn": after that one, or since the game began.
    SinceYourLastTurn,
    /// "During their last turn", of this player: the same as `YourLastTurn` for somebody else.
    LastTurnOf(Box<Ref>),
}

/// What a die shows.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Rolls {
    Even,
    Odd,
    Is(Cmp, i32),
}

/// Who or what has a part in an event.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub enum Party {
    /// What an ability that triggers on it would call `Ref::Triggering`: what died, or what dealt
    /// damage.
    #[default]
    It,
    /// `Ref::TriggeringPlayer`: who gained life, or was dealt damage.
    Player,
    /// `Ref::TriggeringOther`: what was dealt damage, or was attacked.
    Other,
}

/// What is remembered of each player as a turn begins. [CR 608.2i]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Total {
    Life,
    Hand,
    UntappedLands,
}

/// A number computed from the game. [CR 608.2h]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Value {
    N(i32),
    /// "The highest number you noted for cards named [this]" as you drafted them. [CR 905.2b]
    Noted(Arc<str>),
    /// The announced value of X. An X or Y that the text defines isn't this but what it
    /// is defined as. [CR 107.3a, 107.3p]
    X,
    /// The value of X of another spell or ability. [CR 107.3e]
    XOf(Ref),
    /// Half of it, rounded down unless `up`. [CR 107.1a]
    Half {
        of: Box<Value>,
        #[serde(default)]
        up: bool,
    },
    /// "A third of [it], rounded up". [CR 107.1a]
    Share {
        of: Box<Value>,
        parts: u32,
        #[serde(default, skip_serializing_if = "is_false")]
        up: bool,
    },
    /// "Divided evenly, rounded down, among [as many as that]": the first by the second.
    /// [CR 107.1a]
    Quotient(Box<Value>, Box<Value>),
    /// How much unspent mana of this type they have.
    Unspent(ManaType, Ref),
    /// How many objects or players there are.
    Count(Ref),
    /// How many unlocked doors there are among these Rooms, and how many different names they
    /// have. [CR 709.5c]
    UnlockedDoors(Ref),
    DoorNames(Ref),
    /// How many of them can be picked so that all have different names. [CR 201.2b]
    DifferentNames(Ref),
    /// Added up, if there are several objects.
    Power(Ref),
    Toughness(Ref),
    /// What `Ability::NotesNumber` has noted under this name.
    AsCast(Slot),
    /// Without what counters and other effects add. [CR 208.4b]
    BasePower(Ref),
    BaseToughness(Ref),
    ManaValue(Ref),
    Life(Ref),
    HandSize(Ref),
    /// "At the beginning of this turn", "as the turn began": the same for all in the game.
    AsTurnBegan(Total, Ref),
    /// How many counters of this kind they have, together.
    Counters(CounterKind, Ref),
    /// How many counters of all kinds.
    AllCounters(Ref),
    /// A number remembered earlier while resolving.
    Stored(Slot),
    /// The number of stickers on them, of this kind if it says so. [CR 123.1]
    Stickers {
        #[serde(default)]
        kind: Option<StickerKind>,
        /// "Each name sticker with [n] or fewer letters". The others don't count then.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        letters: Option<u32>,
        on: Ref,
        /// "Name stickers with eight or more letters".
        #[serde(default, skip_serializing_if = "is_zero")]
        at_least: u32,
        /// "Name stickers that begin with the chosen letter".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        begins: Option<Slot>,
    },
    /// "The number of o's in name stickers on [that]". Give the letters in lower case.
    /// [CR 123.6d]
    StickerLetters {
        letters: String,
        on: Ref,
    },
    /// "The number of unique vowels on that sticker": the one that the instruction with this slot
    /// put on something. [CR 123.6e]
    UniqueVowels(Slot),
    /// The total power, or toughness, of the stickers on them. [CR 123.8a]
    StickerPower(Ref),
    StickerToughness(Ref),
    /// "The number of Attractions [they] have visited this turn". [CR 701.52a]
    Visited(Ref),
    /// "The greatest number of stored results on it of the same value". [CR 706.8a, 706.8c]
    MostStoredAlike,
    /// "For each even result", "if you rolled 6 exactly seven times": how many of the dice whose
    /// results are in this slot show that.
    Rolled(Slot, Rolls),
    /// Only in `keywords.ron`: the number that a card gives.
    Given,
    /// How many times an optional cost was paid for this. [CR 118.8b]
    TimesPaid(Slot),
    /// How many modes were chosen for this.
    ModesChosen,
    /// "One or more", as the count of a cost: that many or any greater number. [CR 702.167a]
    OrMore(Box<Value>),
    /// "Your starting life total". [CR 103.4]
    StartingLife,
    /// "The number of colors in your commander's color identity". What refers to it can't be
    /// paid without one. [CR 903.4f]
    CommanderColors,
    /// "The number of times you've cast your commander from the command zone this game".
    CommanderCasts,
    /// The same for these players: "each time they've cast a commander from the command zone".
    CommanderCastsOf(Ref),
    /// "Each player who has lost the game", however and whenever that was. [CR 104.3]
    PlayersLost,
    /// "For each point of bushido it has": the numbers of all these abilities, together.
    /// [CR 702.45b]
    KeywordNumber(Keyword, Ref),
    /// How many times an optional cost was paid for another spell: "the number of times that spell
    /// was kicked". A multikicker cost counts each time. [CR 702.33c]
    TimesPaidFor(Slot, Ref),
    /// How many words were noted for it under this name with `LinkAlso`: "for each creature type
    /// noted for [that permanent]". [CR 607.2d]
    WordsNoted(Slot, Ref),
    /// How many modes were chosen for a spell, and the same one each time that it was chosen.
    /// [CR 700.2, 700.2d]
    ModesOf(Ref),
    /// How many times this ability has been activated this turn, this time too. Mana abilities
    /// count as well. [CR 602.5b, 605.3]
    TimesActivated,

    /// The same for this commander only, whatever it is now. [CR 903.8]
    TimesLed(Ref),
    /// Their total power, or toughness for those that station with it. [CR 702.184a, 702.184c]
    StationPower(Ref),
    /// Their devotion to these colors, or to the color chosen as `chosen`. [CR 700.5]
    Devotion {
        #[serde(default)]
        to: Vec<Color>,
        #[serde(default)]
        chosen: Option<Slot>,
        #[serde(default = "you")]
        who: Ref,
    },
    /// "The number of creatures in [their] party"; four is a full party. [CR 700.8, 700.8c]
    Party(Ref),
    /// "The number of times [they] descended this turn". [CR 700.11]
    Descended(Ref),
    /// "The number of dilemmas [they've] faced this turn". [CR 700.17]
    Dilemmas(Ref),
    /// How many cards are in their graveyards, libraries, and so on.
    CardsIn(Zone, Ref),
    /// How many targets this spell has, as chosen.
    Targets,
    /// "The greatest number noted for it this turn" by `Ability::NotesExiled`, or 0.
    GreatestNoted,
    /// How many colors it is, added up. [CR 105.2]
    ColorCount(Ref),
    /// How many different colors there are among them.
    ColorsAmong(Ref),
    /// How many different card types there are among them.
    TypesAmong(Ref),
    /// The same for permanent types. [CR 110.4]
    PermanentTypesAmong(Ref),
    /// How much of the mana spent on [of] came from sources like this: "for each mana from a Treasure
    /// spent to cast it". [CR 106.3]
    SpentFrom {
        of: Ref,
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        from: Vec<Filter>,
        /// "Of {S}": only mana from snow sources. [CR 107.4h]
        #[serde(default, skip_serializing_if = "is_false")]
        snow: bool,
        /// "Of any of that spell's colors".
        #[serde(default, skip_serializing_if = "Option::is_none")]
        colors_of: Option<Ref>,
    },
    /// "That much life", "if one or more permanents were sacrificed to activate it": how much of
    /// this went into casting or activating it. [CR 602.2b]
    PaidOn(Ref, Payment),
    /// "For each {B} or {R} spent this way", in an ability that triggers on that, or how much mana
    /// of these types that land produced.
    TriggeringMana(Vec<ManaType>),
    /// "For each black mana symbol in their activation costs": only as `times` of a `CostChange`
    /// for abilities. [CR 107.4]
    ActivationSymbols(Vec<Color>),
    /// "Domain", "the number of basic land types among lands you control". [CR 305.6]
    BasicLandTypes(Ref),
    /// "The number of creature types among [them]". [CR 205.3m]
    CreatureTypesAmong(Ref),
    /// "The number of planeswalker types among [them]". [CR 205.3j]
    PlaneswalkerTypesAmong(Ref),
    /// "The number of different kinds of counters among [them]". [CR 122.1]
    CounterKinds(Ref),
    /// "For each vote [it] received", or its share of what has been divided: see `Ballot::Each`
    /// and `Effect::Divide`, whose `slot` this is.
    AmountFor(Slot, Ref),
    /// "The number of different mana costs among [them]". What has none isn't counted.
    /// [CR 202.1, 202.1b]
    DifferentCosts(Ref),
    /// "Its total toxic value". [CR 702.164b]
    TotalToxic(Ref),
    /// How much of this mana was spent to cast this. [CR 601.2h]
    ManaSpent(ManaType),
    /// How much of this mana was spent on X, if the spell says what can be: see `XOnly`. None for a
    /// copy. [CR 601.2h, 707.10]
    SpentOnX(ManaType),
    /// "The amount of mana spent to cast [that]", or activate it.
    SpentOn(Ref),
    /// How many Phyrexian mana symbols in the cost of the source were paid for with life.
    /// [CR 702.150a]
    PaidWithLife,
    /// How many times this ability has resolved this turn, including now. [CR 603.7h]
    TimesResolved,
    /// 0 without any. [CR 702.179f]
    /// Of a Class. Whatever has none is level 1. [CR 717.2b, 717.2d]
    Level(Ref),
    /// Of a Saga: the greatest number among its chapter abilities, or 0. [CR 715.2d]
    FinalChapter(Ref),
    Speed(Ref),
    /// "[N] times" of "the Ring has tempted you [N] times this game". [CR 701.54c]
    TimesTempted(Ref),
    /// How many differently named dungeons they have completed. [CR 309.7]
    DungeonsCompleted(Ref),
    /// How many spells anybody cast before this one this turn. [CR 702.40a]
    CastBefore(Ref),
    /// "For each other instant and sorcery spell you've cast before it this turn": how many of
    /// those that [who] cast before this one are like that.
    EarlierCasts {
        of: Ref,
        #[serde(default = "players")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// How many permanents were put into graveyards this turn. [CR 702.69a]
    Buried,
    /// How many colors of mana were spent to cast the source. [CR 702.44a, 702.44c]
    ColorsSpent,
    /// The same for another spell, or the permanent that it became. [CR 702.44a]
    ColorsSpentOn(Ref),
    /// How much damage these players have been dealt this turn, all together. [CR 702.54b]
    DamageTaken(Ref),
    /// How much life they have lost this turn, all together. [CR 702.137a]
    LifeLost(Ref),
    /// "The greatest power among them", or the least. 0 if there are none.
    Highest(Stat, Ref),
    Lowest(Stat, Ref),
    /// How many different numbers they have: "the number of different powers among creatures you
    /// control". [CR 208.1, 202.3]
    Different(Stat, Ref),
    /// "The greatest number of [cards in hand] among [those]": the greatest of these numbers, each
    /// for one of them, which is `Slot("it")`. 0 if there are none.
    Most {
        of: Ref,
        each: Box<Value>,
    },
    /// "The greatest number of creatures you control that have a creature type in common".
    /// [CR 205.3m]
    MostOfOneType(Ref),
    /// "The number of {R} symbols in the mana costs of [those]", or of any of these colors. A
    /// hybrid symbol counts once. [CR 107.4e, 202.1]
    ManaSymbols(Vec<Color>, Ref),
    /// "The number of times this creature has mutated". [CR 702.140b, 731.2]
    TimesMutated(Ref),
    /// How many turns have begun in this game.
    TurnNumber,
    /// How many turns [who] have taken in this game, this one among them: "your first, second, or
    /// third turn of the game" is `Le, N(3)`.
    TurnsTaken(Ref),
    /// How often [who] have done something in this whole game.
    SoFar(Ref, SoFar),
    /// The greatest number of these that have the same name as one another. [CR 201.2a]
    MostOfOneName(Ref),
    /// The amount of the trigger event: damage dealt, life gained.
    TriggeringAmount,
    /// The greatest of these amounts, if there are several at once: "if any of those results was 10
    /// or higher".
    TriggeringMost,
    /// In a replacement effect about losing life: what that player's life total would be after
    /// everything else that happens at the same time. [CR 120.4d]
    LifeOtherwise,
    /// How many creatures they attacked with this turn. [CR 608.2i]
    AttackedWith(Ref),
    /// How many activated abilities of [what] [who] have activated this turn, mana abilities
    /// among them. "The first activated ability of an artifact you activate each turn" is
    /// `Compare(Activations(..), Eq, N(0))`. [CR 602.2, 605.3]
    Activations {
        #[serde(default = "you")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// How many times something has happened: "the number of [creatures that died] this turn", as
    /// they were then and wherever they are now. Whatever a triggered ability can wait for can be
    /// asked, except for what counts by itself (`first`, `exactly`) and for steps. [CR 608.2i]
    HowOften {
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
        #[serde(default)]
        during: During,
    },
    /// How many different ones have done it, each counted once: "three or more sources you
    /// controlled dealt damage this turn". [CR 608.2i]
    HowMany {
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
        #[serde(default)]
        during: During,
    },
    /// The number that this player chose secretly. See `Effect::ChooseNumber`.
    NumberOf(Slot, Ref),
    /// The same, but all the amounts together: "the amount of [life you gained] this turn".
    /// [CR 608.2i]
    HowMuch {
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
        #[serde(default)]
        during: During,
        /// Only those of the one with the most: "a source you controlled dealt 5 or more damage
        /// this turn".
        #[serde(default, skip_serializing_if = "is_false")]
        of_one: bool,
        /// Only what one of them did to one other: "the greatest amount of damage dealt by a source
        /// to a permanent or player".
        #[serde(default, skip_serializing_if = "is_false")]
        to_one: bool,
    },
    /// A number of what it happened to, as it was then, all together: "the total power of
    /// [creatures that died] this turn". [CR 608.2i]
    TotalOf {
        stat: Stat,
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
        #[serde(default)]
        during: During,
    },
    /// This recipient's share of the amount divided on announcement. [CR 601.2d]
    Divided,
    Sum(Vec<Value>),
    /// The greatest of these: "minus N, but not less than 0" is `Max([.., N(0)])`.
    Max(Vec<Value>),
    /// The least of these.
    Min(Vec<Value>),
    /// The first number if that is so, otherwise the second. [CR 601.2c]
    If(Box<Condition>, Box<Value>, Box<Value>),
    Times(i32, Box<Value>),
    Product(Vec<Value>),
}

/// A number that can be exchanged with another. [CR 701.12g]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Number {
    Life(Ref),
    Power(Ref),
    Toughness(Ref),
}

/// A number that something has.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Stat {
    Power,
    Toughness,
    ManaValue,
    Life,
    /// Of players. Without a speed it is 0. [CR 702.179a]
    Speed,
    /// "Black mana symbols in their mana costs". [CR 107.4]
    Symbols(Color),
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Cmp {
    Eq,
    Le,
    Ge,
    /// Less than.
    Lt,
    /// More than.
    Gt,
}

impl Cmp {
    pub fn holds(self, a: i32, b: i32) -> bool {
        match self {
            Cmp::Eq => a == b,
            Cmp::Le => a <= b,
            Cmp::Lt => a < b,
            Cmp::Gt => a > b,
            Cmp::Ge => a >= b,
        }
    }
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Condition {
    Compare(Value, Cmp, Value),
    /// Something matches.
    Exists(Vec<Filter>),
    /// The object matches; with last-known information if it has left.
    Is(Ref, Vec<Filter>),
    /// An optional cost was paid for this, such as collecting evidence. [CR 118.8b, 701.59c]
    Paid(Slot),
    /// What `Ability::NotesAsCast` has noted under this name.
    SoAsCast(Slot),
    /// They noted this word as they drafted cards with this name. [CR 905.2b]
    NotedWord(Arc<str>, Arc<str>),
    /// "Every card in your card pool started the game in your library or in the command zone."
    /// [CR 905.1d]
    WholePool,
    /// No effect stops you from searching your library. [CR 101.2, 608.2d]
    CanSearchLibrary,
    /// The same for this player and their library, when you have them search.
    CanSearchTheirs(Ref),
    /// "If [spell] would destroy [a land you control]": if it did so by itself when it resolved right
    /// now, whatever anybody chose and however lucky they were.
    WouldDestroy {
        spell: Ref,
        which: Vec<Filter>,
    },
    /// "If you cast it", of this object or the spell it was: it was cast, by them. [CR 400.7d]
    WasCast(Ref),
    /// "If [you gained life] this turn": something has happened, whatever has become of what it
    /// happened to. See `Value::HowOften`. [CR 608.2i]
    Happened {
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
        #[serde(default)]
        during: During,
    },
    /// "If a player was dealt combat damage this turn by a source that, at the time it dealt
    /// that damage, was under your control and" like this. [CR 702.76a, 702.173a]
    HasHit(Vec<Filter>),
    /// This was cast from this zone.
    WasCastFrom(Zone),
    /// This word was chosen. [CR 607.2m, 614.12c]
    Chose(Slot, Arc<str>),
    /// It is this player's turn.
    TurnOf(Ref),
    /// "You've completed [name]", a dungeon. [CR 309.7]
    Completed(Ref, Arc<str>),
    /// They have discarded a card this turn.
    Discarded(Ref),
    /// It was cast "any time a sorcery couldn't have been cast", as its own ability allowed.
    /// [CR 603.7g]
    CastAtOwnTime,
    /// This spell or ability is resolving now.
    IsResolving(Ref),
    /// "While [you] are casting a [what] spell", or with a `word`, "while [you] are activating a
    /// [cycling] ability" of something like this. [CR 601.2, 602.2]
    Announcing {
        #[serde(default = "you", skip_serializing_if = "is_you")]
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        word: Option<Keyword>,
    },
    /// They could cast a sorcery now if they had priority. [CR 307.5]
    SorceryTime(Ref),
    /// The card that this spell was, or that became this permanent, was "foretold" and the
    /// like before it was cast. A copy never was. [CR 702.143c]
    Was(Designation),
    /// "If this is the first time a spell you control with this spell's name has resolved this
    /// game", while it does. [CR 702.192a]
    FirstOfItsName,
    /// They have done all of this this turn: "if you've done all four this turn".
    /// [CR 603.1b]
    HasDone(Ref, Vec<Act>),
    /// "If a permanent left the battlefield this turn" that was none of these types:
    /// "nonland".
    LeftNow {
        #[serde(default)]
        except: CardTypes,
    },
    /// "If a spell was [warped] this turn": it was cast for the cost of an ability like this.
    /// [CR 702.185c]
    CastNow(Keyword),
    /// They have begun to activate an ability like this this turn. [CR 702.177b]
    HasActivated(Ref, Keyword),
    /// It is this step.
    During(Step),
    /// "[During combat] [before] [after]" the beginning of these steps: "before attackers
    /// are declared" is `before: Some(DeclareAttackers)`, "after combat" is
    /// `after: Some(PostcombatMain)`. [CR 506.8]
    Combat {
        #[serde(default)]
        during: bool,
        #[serde(default)]
        before: Option<Step>,
        #[serde(default)]
        after: Option<Step>,
    },
    /// The first such step of the turn has ended: "after [a player's] upkeep step".
    /// [CR 503.2]
    After(Step),
    /// "It's night." [CR 732.1]
    Time(TimeOfDay),
    /// It is the first combat phase of the turn.
    FirstCombat,
    /// "[who] ignores this effect this turn", as they have paid for that: for what one effect says
    /// in several abilities, only one of which has `unless_paid`. [CR 116.2d]
    Ignores(Ref),
    /// It is an extra turn, whoever's. [CR 500.7]
    ExtraTurn,
    /// "If [who] was the monarch as the turn began". [CR 726.1]
    Held(Ref, Title),
    Not(Box<Condition>),
    AnyOf(Vec<Condition>),
    AllOf(Vec<Condition>),
}

/// How something is put somewhere face down.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PutFaceDown {
    /// All characteristics it has on the battlefield, such as "it's a Forest land". A 2/2
    /// creature if there are none. [CR 708.2, 708.2a]
    #[serde(default)]
    pub being: Vec<Modify>,
    /// "Manifest": it can be turned face up for its mana cost if it is a creature card.
    /// [CR 701.40a]
    #[serde(default)]
    pub manifest: bool,
    /// "Cloak": the same, but it has ward {2}. [CR 701.58a]
    #[serde(default, skip_serializing_if = "is_false")]
    pub cloak: bool,
}

/// A quality an object or player may have. A list means all of them.
///
/// Objects are looked for on the battlefield unless `In` names another zone.
/// [CR 109.2, 115.2]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Filter {
    /// Players match only filters that mention them.
    Player,
    Opponent,
    /// [CR 102.3]
    Teammate,
    /// "The active player": if several players share a turn, `Choose` one of them first.
    /// [CR 805.9]
    ActivePlayer,
    /// "Defending player", where it could be any of several: `Choose` one of them first, or name
    /// what they control with `ControlledBy(All([Defending]))`. `Ref::Defender` is the one that a
    /// creature attacks. [CR 508.5a, 802.2a]
    Defending,
    /// "Any target": a creature, player, planeswalker, or battle. [CR 115.4]
    AnyTarget,
    /// A player with that much life.
    Life(Cmp, Value),
    /// A player who controls so many permanents like that: "an opponent who controls more lands
    /// than you" is `Controls([Type(Land)], Gt, Count(..))`.
    Controls(Vec<Filter>, Cmp, Value),
    /// A player with so many cards there: "an opponent who has eight or more cards in their
    /// graveyard", "a player with no cards in hand".
    HasCards(Zone, Cmp, Value),
    /// "With three or more [kind] counters on it", or a player who has so many.
    CounterCount(CounterKind, Cmp, Value),
    /// A player who has cast that many spells this turn.
    SpellsCast(Cmp, i32),
    /// The same for the turn before this one.
    SpellsCastLastTurn(Cmp, i32),
    /// "[Something] card in [zone]". Without this, it is a permanent. [CR 109.2, 109.2a]
    In(Zone),
    /// A spell that was cast from there.
    CastFrom(Zone),
    Type(CardType),
    Supertype(Supertype),
    Subtype(Subtype),
    Color(Color),
    Colorless,
    /// "That shares a color with [it]".
    SharesColor(Ref),
    /// "That shares a color with the spell most recently cast this turn", as that was when it was
    /// cast. [CR 601.2i, 105.2]
    SharesColorWithLastSpell,
    /// "With {H} in its mana cost": with a Phyrexian mana symbol. [CR 107.4f, 107.4g]
    PhyrexianCost,
    /// "That shares a card type with [it]", or with one of these. [CR 205.2a]
    SharesCardType(Ref),
    /// "That shares a permanent type with [it]". [CR 110.4]
    SharesPermanentType(Ref),
    /// "Activated ability from an artifact source": an ability on the stack whose source is like
    /// this. [CR 113.7]
    SourceIs(Vec<Filter>),
    /// "Drawn this turn", and still in that hand. [CR 121.1]
    DrawnNow,
    /// "The last card [they] drew this turn", if it is still in that hand. [CR 121.1]
    LastDrawn,
    /// "If it was cast", by them. Of a permanent, the spell that it was. [CR 601.2i]
    WasCast(Ref),
    /// The same, from this zone.
    WasCastFrom(Zone),
    /// "That has dealt damage", since it came to where it is. [CR 120.2]
    HasDealtDamage,
    /// The same, but only combat damage.
    HasDealtCombatDamage,
    /// "[This] has dealt damage to [it] this game", of a player or a planeswalker. What has left
    /// and come back is something else. [CR 120.1, 400.7]
    HurtBy(Ref),
    /// "Dealt combat damage this game by a creature named [this]", of a player. [CR 510.2]
    HurtByNamed(Arc<str>),
    /// "That's the second spell cast this turn", whoever cast them. [CR 601.2i]
    NthSpell(usize),
    /// The final chapter ability of a Saga, on the stack. Of which Saga is asked with `SourceIs`.
    /// [CR 715.2d]
    FinalChapter,
    /// "Voted for a choice [they] voted for", or "didn't vote for", of a player. Only where
    /// `When::Voted` has triggered. [CR 701.38d]
    VotedLike(Ref),
    VotedUnlike(Ref),
    /// Of a player: how much life they lost this turn. [CR 119.3]
    LostLife(Cmp, Value),
    /// "That can target only [those]", of a spell or ability: every target that it could have, in
    /// each of its modes, has to be like this by its own words.
    CanTargetOnly(Vec<Filter>),
    /// "With mana cost {0} or {1}": exactly one of these. [CR 202.1]
    CostIs(Vec<ManaCost>),
    /// Of a color that isn't in your commander's color identity. Nothing is without a commander.
    /// [CR 903.4f]
    OutsideIdentity,
    /// "With power greater than its base power". [CR 208.4b]
    Pumped,
    /// It has a creature type that one of these has as well.
    SharesCreatureType(Ref),
    /// "That shares a land type with [it]", or with one of these. [CR 205.3i]
    SharesLandType(Ref),
    /// Counters can be put on it.
    CanGetCounters,
    /// [CR 105.2b]
    Multicolored,
    /// "That's exactly two colors" is `ColorCount(Eq, N(2))`. [CR 105.2]
    ColorCount(Cmp, Value),
    /// It is represented by a double-faced card. [CR 712.1]
    DoubleFaced,
    /// "With islandwalk", which isn't any landwalk, or "with [ability]": exactly this one.
    /// [CR 702.14a]
    HasExactly(Arc<Ability>),
    /// "With [keyword]".
    Has(Keyword),
    /// A spell, as opposed to an ability on the stack. [CR 109.2b, 113.9]
    Spell,
    /// An ability on the stack.
    TriggeredAbility,
    ActivatedAbility,
    /// [CR 606.1]
    LoyaltyAbility,
    ControlledBy(Ref),
    /// A battle that one of these players protects. [CR 310.9e]
    ProtectedBy(Ref),
    OwnedBy(Ref),
    /// The top one of its zone that is like this, such as "the top creature card of your
    /// graveyard".
    Topmost(Vec<Filter>),
    /// Above one of these in the same graveyard or library, or with `next`, "directly above".
    /// [CR 404.2, 401.1]
    Above {
        of: Ref,
        #[serde(default, skip_serializing_if = "is_false")]
        next: bool,
    },
    /// It has no abilities.
    NoAbilities,
    Tapped,
    Untapped,
    /// [CR 701.15b]
    Goaded,
    /// "Monstrous", "suspected".
    /// "Is your Ring-bearer" is this and under your control. [CR 701.54e]
    Designated(Designation),
    FaceDown,
    /// It is a bestowed Aura or Aura spell. [CR 702.103b]
    Bestowed,
    /// "With a morph ability".
    HasMorph,
    /// The card itself is like this, whatever effects say and even if it is face down.
    /// [CR 708.12]
    Printed(Vec<Filter>),
    /// It is like this with only copy effects, "ignoring any type-changing effects".
    /// [CR 613.2c, 702.44a]
    Copiable(Vec<Filter>),
    Attacking,
    /// "Attacking alone": the only attacking creature. Of what has left the battlefield, as it last
    /// was. [CR 506.5, 608.2h]
    AttackingAlone,
    /// The same for blocking.
    BlockingAlone,
    /// "[It] attacked or blocked since your last upkeep": any of these that say so. What was put
    /// onto the battlefield attacking or blocking hasn't. Asked in your upkeep. [CR 508.4, 509.4]
    SinceUpkeep {
        #[serde(default, skip_serializing_if = "is_false")]
        attacked: bool,
        #[serde(default, skip_serializing_if = "is_false")]
        blocked: bool,
        #[serde(default, skip_serializing_if = "is_false")]
        was_blocked: bool,
    },
    /// Of a player: one of these creatures attacked them, and not a planeswalker of theirs, "during
    /// your last combat", which is the combat phase of yours before this one. [CR 506.1, 608.2i]
    AttackedLastCombat(Ref),
    /// It has no name. [CR 201.2a]
    Nameless,
    /// Nothing says that it can't become this: "can't become suspected". [CR 101.2]
    CanBecome(Designation),
    /// This optional cost was paid for it: `PaidFor("Kicker")` is a kicked spell, whichever its
    /// kicker costs are, or the permanent that it became. [CR 702.33c, 702.33d]
    PaidFor(Slot),
    /// A player who secretly chose a number like this. See `Effect::ChooseNumber`.
    ChoseNumber(Slot, Cmp, Value),
    /// A player who secretly chose this word. See `Effect::ChooseWord`.
    ChoseWord(Slot, Arc<str>),
    /// In an attacking band with this, which isn't one of them itself. [CR 702.22c]
    BandedWith(Ref),
    /// "That entered this turn".
    EnteredNow,
    /// "That [was dealt damage] this turn", "who [lost life] this turn". See `Value::HowOften`.
    /// [CR 608.2i]
    Happened {
        #[serde(deserialize_with = "crate::past::read")]
        when: Box<When>,
        #[serde(default)]
        during: During,
        /// Which part this had in it.
        #[serde(default)]
        to: Party,
    },
    /// "Whose mana cost could be paid by some amount of, or all of, the mana you spent on {X}" for
    /// the ability that is resolving. [CR 202.1a, 601.2h]
    PaidByX,
    /// A player has just chosen to attack with it, and pays what that costs. [CR 508.1g]
    ChosenToAttack,
    /// The same for blocking. [CR 509.1d]
    ChosenToBlock,
    /// It can't attack because its controller hasn't controlled it since their turn began.
    /// [CR 302.6]
    SummoningSick,
    /// Its controller hasn't controlled it continuously since their most recent turn began,
    /// whether or not it has haste.
    NewlyControlled,
    /// "With a mana ability". [CR 605.1]
    HasManaAbility,
    /// "With an activated ability", or one "that isn't a mana ability". [CR 602.1, 605.1a]
    HasActivatedAbility {
        #[serde(default, skip_serializing_if = "is_false")]
        but_mana: bool,
        /// "With {T} in its cost". [CR 107.5]
        #[serde(default, skip_serializing_if = "is_false")]
        tap: bool,
        /// "With another activated ability", besides the one that asks: with two or more.
        #[serde(default, skip_serializing_if = "is_false")]
        another: bool,
    },
    /// "That that spell could target": it could be the target each time the spell says "target".
    /// [CR 707.10d]
    CouldTarget(Ref),
    /// [CR 702.95b]
    Paired,
    /// Attacking one of these: "attacking you".
    AttackingWhom(Ref),
    /// "It blocks an attacking creature of your choice": one that this creature, or a player, can
    /// block, since it attacks its controller, a planeswalker they control, or a battle they protect.
    /// [CR 506.3e, 509.1a, 608.2d]
    AttackingSideOf(Ref),
    /// An attacking creature that is, or isn't, blocked. [CR 509.1h]
    Blocked,
    Unblocked,
    /// Blocking one of these.
    BlockingWhat(Ref),
    /// "Blocked by [these]". [CR 509.1g]
    BlockedByWhat(Ref),
    /// It was declared as an attacker this turn.
    Attacked,
    /// It could have been declared as an attacker at some time this turn. [CR 508.1a, 508.1c]
    CouldAttack,
    /// "It started the turn untapped."
    BeganTurnUntapped,
    /// The same, as attacking one of these, whatever it attacks now. [CR 508.6, 508.7a]
    AttackedWhom(Ref),
    /// A card in exile that one of these players exiled: they controlled the spell or ability that
    /// did it. [CR 109.5, 406.2]
    ExiledBy(Ref),
    /// The player who has this. [CR 726.1, 727.1]
    Holds(Title),
    /// It is a commander: "your commander" is that and `OwnedBy(You)`. [CR 903.3d]
    Commander,
    /// A player whom this player attacked with a creature this combat.
    AttackedBy(Ref),
    /// A player who attacked one of these during their own last turn. [CR 508.6]
    AttackedLastTurn(Ref),
    /// The same in this combat phase, and it had to. [CR 506.7]
    HadToAttack,
    /// It came under its controller's control since the beginning of their last upkeep, asked in
    /// their upkeep. [CR 702.30a]
    NewSinceUpkeep,
    /// It crewed this, or saddled it, this turn. [CR 702.122c, 702.171c]
    TappedFor(Act, Ref),
    /// A card that its owner discarded this turn. [CR 702.187b]
    DiscardedNow,
    /// "[with mana value 2 or less]": all of these, unless the text in square brackets has been
    /// removed. Not for the zone something is in. [CR 702.148a]
    Bracketed(Vec<Filter>),
    /// Only in `keywords.ron`: the filters that a card gives.
    Given,
    /// Only in `keywords.ron`: what the card says the ability doesn't remove. [CR 702.16n]
    Spared,
    /// One of these players controls it, or owns it and nobody controls it. [CR 702.16k]
    BelongsTo(Ref),
    /// It has been where it is, or attached to what it is, for as long as this or longer.
    /// [CR 613.7, 702.16p]
    OlderThan(Ref),
    Blocking,
    Power(Cmp, Value),
    Toughness(Cmp, Value),
    /// "With total power and toughness 5 or less".
    PowerAndToughness(Cmp, Value),
    /// "With base power": without counters and effects that add to it. [CR 208.4b]
    BasePower(Cmp, Value),
    BaseToughness(Cmp, Value),
    ManaValue(Cmp, Value),
    /// "With an even mana value". Zero is even.
    EvenManaValue,
    /// "Has more than one of the same mana symbol in its mana cost". [CR 107.4]
    RepeatedSymbol,
    /// A spell that this much mana was spent to cast.
    ManaSpent(Cmp, i32),
    /// "Named [name]".
    Named(Arc<str>),
    /// "With a name originally printed in the [name] expansion". [CR 206.3]
    FirstPrintedIn(crate::expansions::Expansion),
    /// What this could be attached to. [CR 303.4k]
    HostFor(Ref),
    /// What all of these could be attached to: "attach them to another creature". [CR 303.4j, 608.2d]
    HostForAll(Ref),
    /// An Aura that could enchant one of these, wherever it is: "an Aura card that could enchant
    /// that creature". [CR 303.4f]
    CouldEnchant(Ref),
    /// "With toughness greater than its power".
    TougherThanStrong,
    /// It is in the sector chosen as this. [CR 702.158d, 702.158e]
    InSector(Slot),
    /// An ability on the stack that is one of this keyword: "a modular triggered ability".
    /// [CR 702.1a]
    OfWord(Keyword),
    /// It is legendary, an artifact, or a Saga. [CR 700.6]
    Historic,
    /// It has counters, is equipped, or is enchanted by an Aura of its controller's. [CR 700.9]
    Modified,
    /// "That was activated this turn". [CR 700.10]
    ActivatedNow,
    /// It is an Assassin, Mercenary, Pirate, Rogue, or Warlock. [CR 700.12, 700.12a]
    Outlaw,
    /// "Exiled with cards named [this]" by you, before the game began. [CR 607.2n]
    SetAsideFor(Arc<str>),
    /// Of a color, with a name, or of a creature type that you noted as you drafted cards named
    /// [this]. [CR 905.2b]
    NotedColor(Arc<str>),
    NotedName(Arc<str>),
    NotedType(Arc<str>),
    /// "A player you noted for cards named [this]."
    NotedPlayer(Arc<str>),
    /// A creature that is legendary, isn't a Villain, and is red or white. [CR 700.16]
    Worthy,
    /// It is "stickered", or has a sticker of this kind on it. [CR 123.4]
    Stickered(Option<StickerKind>),
    /// "With three or more words in its name". [CR 123.6a]
    WordsInName(Cmp, Value),
    /// This number is lit up on it. [CR 718.1, 702.159a]
    LitUp(Value),
    /// With the same name as this. [CR 201.2]
    NameOf(Ref),
    /// "With the same name as a card spliced onto [that spell]". [CR 702.47c]
    NamedAsSplicedOnto(Ref),
    /// With a different name than each of these. Something without a name has none that is
    /// different. [CR 201.2c]
    OtherNameThan(Ref),
    /// It is the chosen color, has the chosen subtype, or has the chosen name.
    /// [CR 607.2d]
    Chosen(Slot),
    /// "That could produce {C}": mana of this type. [CR 106.7]
    CouldProduce(ManaType),
    /// "With {X} in its mana cost", or for an ability on the stack, in its activation cost.
    HasX,
    /// "With a [kind] counter on it", or with any counter.
    HasCounter(Option<CounterKind>),
    Token,
    /// "That has an Adventure". [CR 716.2a]
    HasAdventure,
    /// "That has an Omen". [CR 721.2a]
    HasOmen,
    /// "That has a prepare spell". [CR 723.2a]
    HasPrepareSpell,
    /// A spell cast as a prepare spell, or a copy of one. [CR 723.3d]
    PrepareSpell,
    /// "Prepared creature". [CR 723.3a]
    Prepared,
    /// "Transformed permanent": its back face is up. [CR 701.27h]
    Transformed,
    /// A copy of a spell, which nobody cast.
    SpellCopy,
    /// Something on the stack with this many targets, as chosen. [CR 115.9a]
    TargetCount(Cmp, i32),
    /// Something on the stack that targets one of these. [CR 115.9b]
    Targets(Vec<Filter>),
    /// Targets only one object or player, which is this. [CR 115.9c]
    TargetsOnly(Vec<Filter>),
    /// The source itself.
    This,
    /// "Another": anything but the source.
    Other,
    /// A token that was created "for each" of these players this turn: the one that is for them.
    /// [CR 702.141a]
    MadeFor(Ref),
    /// Attached to something like this. [CR 303.4b]
    AttachedTo(Vec<Filter>),
    /// "An emblem". [CR 114.1]
    Emblem,
    /// One of these. "Any other target" is `Not(Among(Target(0)))`.
    Among(Ref),
    Not(Box<Filter>),
    /// Something for which this holds, where it is `Slot("candidate")` itself: whatever nothing else
    /// here can say. "That doesn't have the same name as another permanent."
    Where(Box<Condition>),
    OneOf(Vec<Filter>),
    /// Within `OneOf` or `Not`: all of these.
    AllOf(Vec<Filter>),
}

impl Default for Value {
    fn default() -> Self {
        Value::N(1)
    }
}

impl Ref {
    /// Whether it depends on what the targets are.
    pub(crate) fn about_targets(&self) -> bool {
        match self {
            Ref::Target(_) => true,
            Ref::Controller(r)
            | Ref::Owner(r)
            | Ref::OpponentsOf(r)
            | Ref::LeftOf(r)
            | Ref::RightOf(r)
            | Ref::Toward(_, r)
            | Ref::ChosenBy(_, r)
            | Ref::DefenderFor(r)
            | Ref::Now(r)
            | Ref::AttachedTo(r)
            | Ref::Last(r)
            | Ref::SourceOf(r)
            | Ref::PairedWith(r)
            | Ref::TargetsOf(r)
            | Ref::TiedTo(r)
            | Ref::TopOf(_, r)
            | Ref::WhomAttacked(r)
            | Ref::Host(r) => r.about_targets(),
            Ref::TopUntil { of, what, count } | Ref::TopCards { of, count, until: what, .. } => {
                of.about_targets()
                    || count.about_targets()
                    || what.iter().any(Filter::about_targets)
            }
            Ref::All(f) => f.iter().any(Filter::about_targets),
            Ref::Top { of, count } | Ref::Bottom { of, count } => {
                of.about_targets() || count.about_targets()
            }
            Ref::Those(r, f) => r.about_targets() || f.iter().any(Filter::about_targets),
            Ref::Each(v) => v.iter().any(Ref::about_targets),
            _ => false,
        }
    }
}

impl Value {
    pub(crate) fn about_targets(&self) -> bool {
        match self {
            Value::Count(r)
            | Value::DifferentNames(r)
            | Value::UnlockedDoors(r)
            | Value::DoorNames(r)
            | Value::Power(r)
            | Value::Toughness(r)
            | Value::BasePower(r)
            | Value::BaseToughness(r)
            | Value::ManaValue(r)
            | Value::Life(r)
            | Value::HandSize(r)
            | Value::AsTurnBegan(_, r)
            | Value::CardsIn(_, r)
            | Value::Counters(_, r)
            | Value::AllCounters(r)
            | Value::XOf(r)
            | Value::Unspent(_, r)
            | Value::ColorCount(r)
            | Value::Highest(_, r)
            | Value::Lowest(_, r)
            | Value::Different(_, r)
            | Value::MostOfOneType(r)
            | Value::MostOfOneName(r)
            | Value::TurnsTaken(r)
            | Value::SoFar(r, _)
            | Value::ManaSymbols(_, r)
            | Value::TimesMutated(r)
            | Value::BasicLandTypes(r)
            | Value::CreatureTypesAmong(r)
            | Value::PlaneswalkerTypesAmong(r)
            | Value::CounterKinds(r)
            | Value::AmountFor(_, r)
            | Value::DifferentCosts(r)
            | Value::TotalToxic(r)
            | Value::Stickers { on: r, .. }
            | Value::StickerLetters { on: r, .. }
            | Value::StickerPower(r)
            | Value::StickerToughness(r)
            | Value::Visited(r)
            | Value::CommanderCastsOf(r)
            | Value::KeywordNumber(_, r)
            | Value::TimesPaidFor(_, r)
            | Value::WordsNoted(_, r)
            | Value::ModesOf(r)
            | Value::TimesLed(r)
            | Value::StationPower(r)
            | Value::Devotion { who: r, .. }
            | Value::Party(r)
            | Value::Descended(r)
            | Value::Dilemmas(r)
            | Value::TypesAmong(r)
            | Value::PermanentTypesAmong(r)
            | Value::PaidOn(r, _)
            | Value::SpentOn(r)
            | Value::Level(r)
            | Value::FinalChapter(r)
            | Value::Speed(r)
            | Value::TimesTempted(r)
            | Value::DungeonsCompleted(r)
            | Value::CastBefore(r)
            | Value::ColorsSpentOn(r)
            | Value::DamageTaken(r)
            | Value::LifeLost(r)
            | Value::AttackedWith(r)
            | Value::Activations { who: r, .. }
            | Value::NumberOf(_, r)
            | Value::ColorsAmong(r) => r.about_targets(),
            Value::OrMore(v) => v.about_targets(),
            Value::SpentFrom { of, .. } | Value::EarlierCasts { of, .. } => of.about_targets(),
            Value::Most { of, each } => of.about_targets() || each.about_targets(),
            Value::Sum(v) | Value::Max(v) | Value::Min(v) => v.iter().any(Value::about_targets),
            Value::If(c, a, b) => c.about_targets() || a.about_targets() || b.about_targets(),
            Value::Times(_, v) | Value::Half { of: v, .. } | Value::Share { of: v, .. } => {
                v.about_targets()
            }
            Value::Product(all) => all.iter().any(Value::about_targets),
            Value::Quotient(a, b) => a.about_targets() || b.about_targets(),
            _ => false,
        }
    }
}

impl Filter {
    pub(crate) fn about_targets(&self) -> bool {
        match self {
            Filter::ControlledBy(r)
            | Filter::OwnedBy(r)
            | Filter::NameOf(r)
            | Filter::NamedAsSplicedOnto(r)
            | Filter::OtherNameThan(r)
            | Filter::Among(r)
            | Filter::CouldTarget(r)
            | Filter::CouldEnchant(r)
            | Filter::Above { of: r, .. }
            | Filter::BelongsTo(r)
            | Filter::SharesColor(r)
            | Filter::SharesCardType(r)
            | Filter::SharesPermanentType(r)
            | Filter::SharesCreatureType(r)
            | Filter::SharesLandType(r)
            | Filter::WasCast(r)
            | Filter::HurtBy(r)
            | Filter::VotedLike(r)
            | Filter::VotedUnlike(r)
            | Filter::ProtectedBy(r)
            | Filter::AttackedLastCombat(r)
            | Filter::BandedWith(r)
            | Filter::AttackingWhom(r)
            | Filter::AttackingSideOf(r)
            | Filter::BlockingWhat(r)
            | Filter::BlockedByWhat(r)
            | Filter::AttackedWhom(r)
            | Filter::ExiledBy(r)
            | Filter::AttackedBy(r)
            | Filter::AttackedLastTurn(r)
            | Filter::TappedFor(_, r)
            | Filter::HostFor(r)
            | Filter::HostForAll(r)
            | Filter::MadeFor(r)
            | Filter::OlderThan(r) => r.about_targets(),
            Filter::Power(_, v)
            | Filter::Toughness(_, v)
            | Filter::PowerAndToughness(_, v)
            | Filter::BasePower(_, v)
            | Filter::BaseToughness(_, v)
            | Filter::Life(_, v)
            | Filter::LostLife(_, v)
            | Filter::HasCards(_, _, v)
            | Filter::CounterCount(_, _, v)
            | Filter::ColorCount(_, v)
            | Filter::ChoseNumber(_, _, v)
            | Filter::WordsInName(_, v)
            | Filter::LitUp(v)
            | Filter::ManaValue(_, v) => v.about_targets(),
            Filter::Controls(f, _, v) => f.iter().any(Filter::about_targets) || v.about_targets(),
            Filter::Where(c) => c.about_targets(),
            Filter::Not(f) => f.about_targets(),
            Filter::OneOf(v)
            | Filter::AllOf(v)
            | Filter::Targets(v)
            | Filter::TargetsOnly(v)
            | Filter::SourceIs(v)
            | Filter::Topmost(v)
            | Filter::Printed(v)
            | Filter::Copiable(v)
            | Filter::Bracketed(v)
            | Filter::AttachedTo(v) => v.iter().any(Filter::about_targets),
            _ => false,
        }
    }
}

impl Condition {
    pub(crate) fn about_targets(&self) -> bool {
        match self {
            Condition::Compare(a, _, b) => a.about_targets() || b.about_targets(),
            Condition::Is(r, f) => r.about_targets() || f.iter().any(Filter::about_targets),
            Condition::Exists(f) | Condition::HasHit(f) => f.iter().any(Filter::about_targets),
            Condition::Not(c) => c.about_targets(),
            Condition::CanSearchTheirs(r)
            | Condition::WasCast(r)
            | Condition::TurnOf(r)
            | Condition::Completed(r, _)
            | Condition::Discarded(r)
            | Condition::IsResolving(r)
            | Condition::SorceryTime(r)
            | Condition::HasDone(r, _)
            | Condition::HasActivated(r, _)
            | Condition::Ignores(r)
            | Condition::Held(r, _) => r.about_targets(),
            Condition::AllOf(v) | Condition::AnyOf(v) => v.iter().any(Condition::about_targets),
            _ => false,
        }
    }
}

impl Target {
    /// Whether what is legal depends on the targets chosen before.
    pub(crate) fn depends(&self) -> bool {
        self.what.iter().chain(&self.as_chosen).any(Filter::about_targets)
            || self.min.about_targets()
            || self.max.about_targets()
            || self.together.iter().any(|t| match t {
                Together::Total(_, _, v) => v.about_targets(),
                _ => false,
            })
    }
}

impl Body {
    pub fn all_effects(&self) -> impl Iterator<Item = &Effect> {
        let modes = self.modes.iter().flat_map(|m| &m.options);
        self.effects.iter().chain(modes.flat_map(|b| b.effects.iter()))
    }
    /// Whether it uses the word "target". [CR 115.6]
    pub fn requires_target(&self) -> bool {
        let modes = self.modes.iter().flat_map(|m| &m.options);
        !self.targets.is_empty() || modes.into_iter().any(|b| !b.targets.is_empty())
    }
    /// How much mana it adds, if that is always the same.
    pub fn mana_added(&self) -> Option<usize> {
        let mut n = 0;
        for e in &*self.effects {
            n += match e {
                Effect::AddMana(v) | Effect::AddManaTo { mana: v, .. } => v.len(),
                Effect::AddManaOf { count: Value::N(n), .. } => *n as usize,
                Effect::AddManaOf { .. } => return None,
                _ if e.any(&Effect::is_mana) => return None,
                _ => 0,
            };
        }
        self.modes.is_none().then_some(n)
    }
    /// [CR 113.4, 605.1, 605.1a, 605.2, 605.5, 605.5a, 605.5b]
    pub(crate) fn adds_mana(&self) -> bool {
        self.all_effects().any(|e| e.any(&Effect::is_mana))
    }
    /// Whether an instruction could move a card to or from a library. [CR 605.1a]
    fn moves_library_cards(&self) -> bool {
        let moves = |e: &Effect| match e {
            Effect::Draw { .. }
            | Effect::Mill { .. }
            | Effect::Search { .. }
            | Effect::Shuffle { .. }
            | Effect::Arrange(_)
            | Effect::ExileUntil { .. }
            | Effect::CounterTo { to: Zone::Library, .. }
            | Effect::Move { to: Zone::Library, .. } => true,
            Effect::Move { what, .. }
            | Effect::ExileUntilLeaves { what, .. }
            | Effect::ExileUntilMonarch { what, .. } => what.is_in_library(),
            Effect::Choose { from, .. } => from.contains(&Filter::In(Zone::Library)),
            _ => false,
        };
        self.all_effects().any(|e| e.any(&moves))
    }
}

impl Ref {
    /// Whether it can be about cards in a library.
    fn is_in_library(&self) -> bool {
        match self {
            Ref::Top { .. } | Ref::Bottom { .. } | Ref::TopUntil { .. } | Ref::TopCards { .. } => {
                true
            }
            Ref::All(what) => what.contains(&Filter::In(Zone::Library)),
            Ref::Each(v) => v.iter().any(Ref::is_in_library),
            Ref::Now(r) | Ref::Those(r, _) => r.is_in_library(),
            _ => false,
        }
    }
}

impl Effect {
    /// The numbers this instruction itself needs, before anything nested in it.
    pub(crate) fn numbers(&self) -> Vec<&Value> {
        match self {
            Effect::Damage { amount, and, .. } => {
                std::iter::once(amount).chain(and.iter().map(|a| &a.1)).collect()
            }
            Effect::GainLife { amount, .. }
            | Effect::LoseLife { amount, .. }
            | Effect::SetLife { to: amount, .. } => vec![amount],
            Effect::Draw { count, .. }
            | Effect::Mill { count, .. }
            | Effect::FlipCoin { count, .. }
            | Effect::RollDice { count, .. }
            | Effect::Discard { count, .. }
            | Effect::Sacrifice { count, .. }
            | Effect::PutCounters { count, .. }
            | Effect::RemoveCounters { count: Some(count), .. }
            | Effect::MoveCounters { count: Some(count), .. }
            | Effect::Create { count, .. }
            | Effect::Copy { count, .. }
            | Effect::AddManaOf { count, .. }
            | Effect::Act { count, .. }
            | Effect::Remember { value: count, .. }
            | Effect::ChooseNumber { max: count, .. }
            | Effect::PutSticker { free: Some(count), .. }
            | Effect::Search { max: count, .. } => vec![count],
            Effect::Choose { min, max, .. } => vec![min, max],
            Effect::If { cond: Condition::Compare(a, _, b), .. } => vec![a, b],
            Effect::Table { of, .. } => vec![of],
            _ => vec![],
        }
    }
    /// Whether `f` holds for this instruction or one nested in it.
    pub(crate) fn any(&self, f: &impl Fn(&Effect) -> bool) -> bool {
        f(self) || self.nested().any(|e| e.any(f))
    }
    /// Whether a player may have to choose something as this is carried out.
    pub(crate) fn asks(&self) -> bool {
        self.any(&|e| {
            matches!(
                e,
                Effect::May { .. }
                    | Effect::MayPay { .. }
                    | Effect::Choose { .. }
                    | Effect::ChooseWord { .. }
                    | Effect::ChooseNumber { .. }
                    | Effect::Search { .. }
                    | Effect::Discard { .. }
                    | Effect::Sacrifice { .. }
                    | Effect::Piles { .. }
                    | Effect::Separate { .. }
                    | Effect::ChoosePile { .. }
                    | Effect::CastFree { .. }
                    | Effect::CastFor { .. }
                    | Effect::CastPaying { .. }
                    | Effect::VillainousChoice { .. }
            )
        })
    }
    /// Instructions that may be carried out as part of this one.
    pub(crate) fn nested(&self) -> impl Iterator<Item = &Effect> {
        let rows = if let Effect::Table { rows, .. } = self { &rows[..] } else { &[] };
        let (a, b): (&[Effect], &[Effect]) = match self {
            Effect::If { then, or_else, .. }
            | Effect::May { then, or_else, .. }
            | Effect::MayPay { then, or_else, .. } => (then, or_else),
            Effect::ForEach { does, .. }
            | Effect::ForEachKind { does, .. }
            | Effect::Times { does, .. }
            | Effect::Process { does, .. } => (does, &[]),
            Effect::Act { act, .. } => (act.meaning(), &[]),
            _ => (&[], &[]),
        };
        a.iter().chain(b).chain(rows.iter().flat_map(|r| &*r.does))
    }
    fn is_mana(&self) -> bool {
        matches!(
            self,
            Effect::AddMana(_)
                | Effect::AddManaTo { .. }
                | Effect::AddManaOf { .. }
                | Effect::AddManaCost { .. }
                | Effect::AddNotedMana { .. }
        )
    }
}

impl Activated {
    pub fn new(cost: Vec<Cost>, body: Arc<Body>) -> Self {
        let zone = battlefield();
        Activated {
            anybody: false,
            cost,
            body,
            sorcery_speed: false,
            as_instant: false,
            per_turn: None,
            once: false,
            only_if: None,
            zone,
            x: None,
            x_as_paid: false,
            costs: vec![],
            opponent: None,
            only_mana: None,
            instead: vec![],
        }
    }
    /// [CR 606.2]
    pub fn is_loyalty(&self) -> bool {
        self.cost.iter().any(|c| matches!(c, Cost::Loyalty(_)))
    }
    /// [CR 605.1, 605.1a, 605.2, 605.5, 605.5a, 605.5b]
    pub fn is_mana_ability(&self) -> bool {
        !self.body.requires_target()
            && self.body.adds_mana()
            && !self.is_loyalty()
            && !self.body.moves_library_cards()
            && !self.cost.iter().any(Cost::moves_library_cards)
    }
}

impl Triggered {
    /// [CR 605.1b, 605.5a]
    pub fn is_mana_ability(&self) -> bool {
        matches!(self.when, When::TappedForMana { .. } | When::AddsMana { .. })
            && !self.body.requires_target()
            && self.body.adds_mana()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // [CR 601.2c, 601.5]
    #[test]
    fn targets_that_depend_on_other_targets() {
        let target = || Ref::Target(0);
        let of = |v: Value| Filter::Power(Cmp::Le, v);
        let depends = |f: Filter| Target::one(vec![f]).depends();
        let refs = [
            target(),
            Ref::Controller(Box::new(target())),
            Ref::All(vec![Filter::Among(target())]),
            Ref::Top { of: Box::new(target()), count: Box::new(Value::N(1)) },
            Ref::Top { of: Box::new(Ref::You), count: Box::new(Value::Power(target())) },
            Ref::Each(vec![Ref::You, target()]),
        ];
        for r in refs {
            assert!(depends(Filter::ControlledBy(r.clone())), "{r:?}");
        }
        let power = || Value::Power(target());
        for v in [
            power(),
            Value::Sum(vec![Value::X, power()]),
            Value::Times(2, Box::new(power())),
            Value::Half { of: Box::new(power()), up: true },
        ] {
            assert!(depends(of(v.clone())), "{v:?}");
        }
        let same = Condition::Compare(power(), Cmp::Eq, Value::N(1));
        assert!(depends(Filter::Where(Box::new(same.clone()))));
        let one = || Box::new(Value::N(1));
        assert!(depends(of(Value::If(Box::new(same), one(), one()))));
        assert!(depends(Filter::SharesColor(target())));
        assert!(depends(Filter::Not(Box::new(Filter::Among(target())))));
        assert!(depends(Filter::OneOf(vec![Filter::Player, Filter::Among(target())])));
        for f in [Filter::Player, Filter::ControlledBy(Ref::You), of(Value::X), Filter::This] {
            assert!(!depends(f.clone()), "{f:?}");
        }
        let count = Target { max: power(), ..Target::one(vec![]) };
        assert!(count.depends());
    }

    // [CR 118.8c]
    #[test]
    fn costs_that_ask_for_a_hidden_quality() {
        let creature: Cost = ron::from_str("Discard((what: [In(Hand), Type(Creature)]))").unwrap();
        let any: Cost = ron::from_str("Discard((what: [In(Hand)]))").unwrap();
        let twice = |c: &Cost| Cost::Repeat(Value::N(2), vec![Cost::Tap, c.clone()]);
        for (cost, asks) in [(creature, true), (any, false)] {
            assert_eq!(cost.asks_for_hidden_quality(), asks);
            assert_eq!(twice(&cost).asks_for_hidden_quality(), asks);
        }
    }
}
