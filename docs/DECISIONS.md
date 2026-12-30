# Decisions

Interpretations of the CR and significant engineering choices, newest last.

- **CR version.** Pinned to the text effective November 6, 2026 (`rules/PINNED.toml`),
  the version linked from the rules page on 2026-12-22. The text is copyrighted,
  so it is downloaded, not committed; the ledger holds hashes only.
- **RNG in-tree.** Reproducibility must survive dependency upgrades.
- **Card files are RON, with JSON accepted.** RON writes Rust enums without the
  noise of tagged JSON, which matters for hand-written fixtures. Both go through
  the same serde types, so tools can emit JSON.
- **Examples get their own ids** (`601.2c#1`), so coverage of CR examples is
  counted separately from coverage of rules.
- **Graveyard order is asked** (404.3), unless `ask_graveyard_order` is off. It
  matters only to old cards, but it is a choice the rules give.
- **Unknown cards in a hand are counted, not listed.** Their ids would show how
  long each has been held. A human could track that too; the CR does not say
  players may, so observations leave it out.
- **A spell can be announced without enough mana for it** and is then reversed
  (734.1). Agents that build answers with `Decision::next` are offered that only
  when nothing else is possible.
- **Casting is offered only if the player's mana could pay.** The estimate errs
  towards offering: after 2,000 arrangements of the sources it is taken to be possible, and of a cost paid with several
  permanents at once (Heritage Druid) it only counts them. In some 700 random games with odd lands and artifacts that never
  happened. On 570 boards full of abilities that turn mana into mana, 300 arrangements weren't enough 52 times in
  208,000, nearly always for something impossible, and 2,000 would have been but for twice. What can't be paid after all is
  undone (734.1), and the page says so.
- **A draw by 104.4b** is declared when the same state comes back three times
  after 50 checks for priority in which nobody could do anything but pass. Choices
  that have to be made, such as targets, count as a way out only if they are one:
  a copy of the game tries them all, up to 300 states (more when the loop goes on,
  up to 2,400), and if that isn't enough the game goes on. A
  mandatory loop in which something grows never repeats a state, so it ends at
  the decision limit, as `aborted`.
- **Undoing an action** (734.1): a player decides for each mana ability whether to
  undo it. One stays if the mana it made was spent on another that stays, or if
  it moved cards to or from a library.
- **A payment begun and not completed** while something resolves counts as not paid,
  and the game goes back to before it, including mana abilities activated for it
  (118.3, 118.12). It is offered only if all its parts can be paid together.
- **Payment order isn't asked** unless `ask_payment_order` is on. It hardly ever
  matters, and would add a question to many spells.
- **Counters are chosen by position**: the kinds on a permanent are in alphabetical
  order, so a choice is a small number instead of a string.
- **Mana remembers what comes with it**, not the ability that made it. Who controls
  a "when that mana is spent" trigger is whoever controlled that ability, even if
  the mana has moved to another player (106.13, 603.7d).
- **Choices still open while proposing a spell are taken to go whichever way makes it
  legal**, so an action can be offered that then proves illegal and is reversed
  (601.2e, 734.1). An X nobody has announced yet is treated the same way.
- **An arranged library** ("put them back in any order") is new objects, known only to
  the player who arranged them.
- **Invented cards in tests** are allowed only where no real card was found that shows
  what a rule says (`Scenario::define`); the test says so.
- **Several attackers with trample assign their damage one after the other**, although only the
  total has to be right (510.1e). A division is accepted if those that come later can still
  do what is left of the lethal damage (`lethal.rs`). One that may assign its damage as though it
  weren't blocked isn't relied on for that, since its controller has yet to decide.
- **"The next time" covers all the damage dealt at once** that the effect applies to, by one
  source or several, to one recipient or several (615.8). What else the effect does counts all
  of it. A shield for an amount is divided by the affected player in one decision (615.7).
- **Self-replacement effects** (614.15) are part of how the spell's instruction is worked out,
  before an event is proposed. They come first, and can act on what can't happen, by themselves.
- **A shield for "the next time" isn't used up by damage that can't be prevented** (615.12
  says so of shields in general).
- **What enters is worked out in advance** (614.12): its future characteristics come from a
  scratch copy of the game in which only that event has happened. The result is kept under the
  ID it will have, as an object that is not there yet, so nothing counts or targets it.
- **Costs paid "as this enters" are paid before it enters**, one permanent after another, so what
  was paid for one can't be used for the next (614.12b).
- **Whoever would control a permanent chooses among the effects on how it enters**, also once an
  effect has changed that (616.1, ruling for Gather Specimens).
- **Loyalty and defense counters are counters it enters with** (306.5b, 310.4b), so effects that
  add to the counters put on something apply to them.
- **If several permanents enter and a player has choices for them**, that player chooses which one
  comes next only while more than one of them has a choice left (101.4c).
- **A static ability that makes something a copy** ("enchanted creature is a copy of the chosen
  creature") uses what was copied when the creature was chosen (707.2c, ruling for Metamorphic
  Alteration), with the timestamp of its source. If one makes the source of another a copy,
  they apply in timestamp order.
- **Life gained for prevented damage is part of the damage event** (120.4d, second example: Awe
  Strike and Worship), although 615.5 puts the rest of such an effect directly afterward.
  Anything else a prevention effect does, such as drawing cards (121.7), happens afterward.
- **"Damage that would reduce your life total to less than 1"** looks at the player's life after
  everything in the same event, so two attackers together can't take the last life.
- **A card drawn while a spell is being cast** (121.8) can't be seen by anybody, its owner
  included, until the spell has been cast.
- **"You may look at an additional two cards each time you surveil"** (701.25b) is written as an
  optional replacement: surveil two more. The player decides for each such permanent separately.
- **Several players who would scry different numbers at once** (after "scry that many plus one"
  for one of them) do so one number after the other, not all at the same time (701.22c).
- **"If a creature attacks, all of them attack if able"** (508.1d) is a requirement only in declarations in which
  that creature attacks. A declaration is legal if it obeys as many of the requirements that apply in it as any
  declaration in which the same ones apply. So nobody has to begin, but who begins has to go on. No more than
  `MOST_IFS` such conditions are told apart in one combat.
- **What is distributed as a spell resolves** goes to objects that are chosen first, none of them if "any number"
  (107.1c), and each of these gets at least one.
- **Whoever may pay to stop a delayed trigger** (116.2c) is found anew each time: "that planeswalker's controller" is
  who controls it then.
- **Secret votes and choices** are asked one after another, and nothing that a player can see tells them of the
  others' until all have been made.

## Cards from outside the game (400.11, 100.4)

`Zone::Outside` holds each player's sideboard. The rules say that it isn't a zone; it is one here
only so that cards there can be found and moved like others. Nothing looks there without naming it.
A player's cards outside the game are always their sideboard, never a larger collection, as in
tournaments. `Game::sample` treats the split between deck and sideboard as known (as it does the
decklist) until a card has been brought in without being shown.

## Keyword abilities (702)

- **Variants count as the keyword itself** wherever something looks for it, takes it away, or changes
  its costs: typecycling for cycling (702.29f says so), megamorph for morph (702.37b), equip
  planeswalker for equip, and trample over planeswalkers for trample. For the last two the rules only
  say "variant".
- **Changing a word in the text of a card** (612.2) changes what stands after a keyword, not the words
  in the rule that defines it: fear still says "black".
- **Protection from a player** (702.16k) also stops that player's abilities when their source is
  controlled by somebody else.
- **"Already attached"** (702.16p) goes by timestamps: what is attached with a timestamp not later
  than that of the Aura giving the protection was there before.
- **Counters from combat damage** (wither, infect, toxic) aren't put by an effect (609.1), so Doubling
  Season doesn't change them; those from other damage are.
- **All life from one source with lifelink at one time** is one event, also when the damage goes to
  several places (702.15e, ruling for Ajani's Pridemate).
- **Banding and trample (702.22j).** The defending player divides the damage of an attacker blocked
  by a creature with banding "among any creatures blocking it", so none of it tramples over.
  Forming bands is a series of questions, one for each creature that can begin a band.
- **Modes that can't be paid for aren't offered** (700.2h, 702.120a): with {R} and four more mana,
  a spell with spree gets only one mode for {2}. The same goes for entwining and for declining an
  offering that is the only way to pay, or to cast the spell now.
- **Reducing a cost by hybrid mana** (118.7e): the payer is asked for a half (`Reason::ReduceBy`) if
  more than one would take something off.
- **A card discarded with madness** that isn't cast is found by effects that refer to it (400.7k),
  also when a replacement effect puts it somewhere else than the graveyard, if that is public.
- **"Remains revealed"** (702.49b, 702.57b): once revealed, a card in a hand stays known to everybody
  until it leaves the hand, even after the time those rules name. The players have seen it, and the
  observation never forgets what a player knew.
- **A card with recover that dies as a creature** isn't in the graveyard before the event. Its own
  ability functions only there and doesn't look back, so the reminder text's "another" is left out.
- **A copy of a foretold spell** wasn't foretold: 702.143c speaks of "a spell that was a foretold
  card before it was cast", and a copy never was a card.
- **Suspend** (702.62c): whether the card "could begin to be cast" goes by its type and by effects
  that forbid it, not by whether it has targets or could be paid for.
- **The foretell cost of another player's card** isn't shown, as it would tell which card it is.
  Two cards foretold by one player can be told apart by their order (702.143e).
- **What a creature was attacking** (702.190b) is a record of the past, so a static ability may use
  it although the creature has left. 604.7 forbids last-known information, not that.
- **A paradigm spell's copy** (702.192a) is made from the object as it last was, wherever its card is
  by then: the text says "this object", not "the exiled card".
- **Morph and disguise on one card** don't occur together. If they did, it would be cast with
  disguise.
- **Several cards cloaked or manifested from a library** (701.40e, 701.58e) enter one after another;
  those from exile, as in "cloak those cards", at the same time.
- **Compleated** (702.150a) changes how many loyalty counters are put on the permanent as it enters,
  so its controller orders it with other effects about counters (616.1).
- **Bestow and splice** are remembered with the choices made while casting (`Announced`), and what
  they change follows from that. So a copy of the spell has them too (702.103c, 707.10; the rulings
  for Everdream and Fork say so for splice), and a copy of the permanent doesn't.
- **Assist** (702.132a): a spell is offered if the player could pay for it with as much generic mana
  as another player could be seen to have: from their mana pool and public zones, not from their
  hand, since offering it would give that away. If less help comes, the spell is taken back, and
  each player decides about undoing their own mana abilities (734.1).
- **Abilities without a source** (speed, 702.179d) belong to a hidden object that is in no zone.
- **Piles of face-down cards in exile** (406.4) are the cards exiled by one event, so at the same
  time and in the same way. A player who chooses one they can't look at gets a random card of its
  pile, whichever they named. That goes for costs too (Cryptic Cruiser). The card is revealed by
  being put into the graveyard, although 406.4 would keep it hidden until the cost is fully paid.
- **"Casts it if able"** (118.8c, Wild Evocation): it is optional if it has a mandatory cost about
  cards with a stated quality in a hidden zone, or one that needs mana which isn't in the pool yet,
  as nobody has to activate mana abilities (118.3c).
- **"If you cast it any time a sorcery couldn't have been cast"** (Armor of Thorns): by the ruling,
  only if nothing but its own ability allowed it. With another permission there, that one is used.
- **The Ring** (701.54c): the emblem has all four abilities from the beginning; those that need the
  Ring to have tempted its player more often are triggered abilities with that as a condition. It
  only ever goes up, so nobody can tell the difference. By the rulings, the emblem comes first, then
  the count, then the choice, and choosing the same creature again counts as choosing it.
- **Several instances of one keyword** (607.1, 607.5, 702.157b): what was paid is remembered with
  the name of the cost and with which effect gave the ability (`paid_as`). Those that are printed
  twice on a card are told apart when it is read.
- **Delayed abilities of dash, blitz, and warp** (608.3g) come from the spell, not from what the
  permanent is. An effect that gives only the spell dash still returns the permanent.
- **Sunburst on something that enters as a copy** (702.44a): only effects of layer 4 are
  "type-changing effects", so what it copies counts.
- **Cards revealed for a time** (forecast, 702.57b) stay in the observations of who has seen them.
- **Designations** (701.54b, 701.60b) aren't characteristics. Effects in every layer can see them,
  whatever layer the abilities that come with them apply in.
- **Checking stays complete in every `./verify`.** Playing fewer games with older decks in ordinary
  runs was considered, to save time, and not done: a change to the engine can break any deck.
  The time was found in the builds instead: `.cargo/config.toml` gives the tests the linker flags
  that maturin uses, so the engine isn't compiled a second time for Python (macOS only; there an
  undefined symbol shows when a program starts, not when it is linked).
- **A copy of a Room spell** becomes a token with the same half unlocked. By the letter of 709.5d
  neither half of it "was cast", but the release notes for Duskmourn say that the copy keeps which door
  was cast and that the token enters with it unlocked. A Room that is put onto the battlefield, or a
  token that copies a Room permanent, has both halves locked.
- **Daybound and nightbound turn permanents at once** (702.145c, 702.145f), as part of the event that
  made it day or night. So an effect that would replace the transforming doesn't apply; no card with
  daybound has one of its own.
- **The card reference is given to a game** (108.1, 201.4): all fixtures, for games started from
  Python or by the batch runner. It is kept, and saved with the game, only if a card of the game
  has somebody choose a card name. Without one, players choose among the names of the cards
  they own, since any other list would give away what their opponents play.
- **A prepared permanent's copy is created right after the batch** in which it became prepared
  (723.3c), before triggers are looked for, from what the permanent is then.
- **Card data with a field that doesn't exist is refused.** Four fixtures had one, which
  had been ignored and made them do something else than their text.
- **A melded permanent is one object of its own kind** (`ObjKind::Merged`), which holds its
  characteristics and its cards. Each card is known by the object it was before, so that its owner can
  put them in an order (713.8a). One event moves them all; the cards it becomes are the event's
  `became` and `also`. In a graveyard they can lie apart (404.3).
- **An order in exile is asked for only with `ask_timestamp_order`** (713.8b): it is about timestamps.
- **What a merged permanent is, is worked out from its components** (`Game::remerge`) whenever one of
  them changes: it merges, turns over, or is flipped. Each knows when it merged, and whether over or
  under what was there, so a copy effect from between two mergings replaces only what was there
  (731.2a, 613.2a). The object's own status is that of the topmost component.
- **A mutating creature spell has its target from a spell ability** of the keyword, which is there only
  if the mutate cost was paid, and resolves by doing what that says. If the target is illegal, it
  goes on as a creature spell (702.140b).
- **Observations name the face-down components of a permanent only to its controller** (708.5).
- **Each player owns one of every dungeon card in the `Reference`** of the game, since dungeon cards
  are no part of a deck or sideboard (309.2). Without a reference nobody owns any, and venturing
  does nothing. They aren't objects until they are brought into the game.
- **"For each nonland card milled this way, that player loses 1 life"** of rad counters (729.1) is one
  loss of that much life, as with other effects that count something.
- **Instructions after "end the turn"** (Glorious End) are followed right after the stack is exiled,
  before the check of state-based actions, since the spell has not finished resolving (725.1).
- **Who controls another player learns what that player sees** (724.4), and goes on knowing it once
  the control ends, as with revealed cards. Their sideboard stays hidden.
- **Sideboards go along into a subgame** and stay outside it (730.4), so that cards from there can be
  brought in. What has been brought in is one of the cards that go into the main library (730.5).
- **Conceding during a subgame** concedes the subgame, as the game that is being played (104.3a).
- **Names "originally printed in" an expansion** (206.3) are generated from the lists in the rules by
  `rules/gen_expansions.py`, like the subtypes. No other card data has an expansion.
- **"Nth from the top"** (401.7) is `nth` of a `Move` to a library, counted from 1.
- **Tokens by the name of a card** (111.11) come from the `Reference` a game is given, or else from
  the cards in the game. If neither has the name, no token is created.
- **Calling a coin is no decision**: both calls are equally good, so a flip is won or lost (705.2).
  With Krark's Thumb the player chooses which coin counts only if the coins differ.
- **Which of several tied lowest rolls is ignored isn't asked** (706.6): the dice are of one kind, so
  nothing depends on it.
- **After a roll, its player is offered every way to change it in one list**, rerolls first and then
  increases and decreases (706.2b), each ability once for each die. Dice count as rolled, and
  abilities trigger, once nobody changes anything any more. A rerolled die is still the same roll.
- **An action in which a coin was flipped or a die rolled isn't taken back**, like one that revealed a
  card (734.1 names only libraries): otherwise players could try again until the result suits them.
- **Attraction decks are a zone of their own here** (`Zone::Attractions`), though the rules put them in
  the command zone (718.2): face down, in an order nobody knows, and never touched by effects. The
  junkyard is the owner's cards in the ordinary command zone (718.6a). They do nothing there.
- **Attractions are visited together** (701.52a): one event for each, at the same time, so that
  "whenever you visit an Attraction" triggers for each and nobody orders the visits.
- **A sticker goes where a blank line is, if its place is chosen there** (123.6a, 123.6b): "Wolf in
  _____ Clothing" with "Minotaur" after two words is "Wolf in Minotaur Clothing", as the card is meant.
  The rules only say that the line isn't a word.
- **The game picks three sticker sheets at random itself** if a player brings more (103.2d). Fewer are
  allowed: that there are at least ten different ones (123.2a) is a matter of deck checking.
- **Stickers on things in the main game are in use during a subgame** (123.3): they are on objects that
  the player owns. In a restarted game they are all free again.
- **How big an Attraction deck has to be isn't checked by a game**, like the size of a deck. That it
  has only Attractions, and that other decks have none, is (108.5, 718.2).
- **The layers pass over cards nothing has happened to** (`Objects::settled`, `Card::plain`): most cards
  in libraries, hands, and graveyards. Any change to an object lifts that; a change of the card
  table has to call `Objects::unsettle`. The invariant check works everything out without it.
- **The property tests use the allocator mimalloc** (a dev-dependency), which makes them about an eighth
  faster. The engine and the Python module don't.
- **Which permission a card is played with is asked** (601.3, 611.3d) only if it matters: if one of them can be used
  once or once a turn, gives the card something (Serra Paragon), or says something about the spell cast this way, as
  that it will be exiled, and there is another. Only that one is used, and the others don't find the spell (400.7h).
  One without which the spell can't be paid for isn't asked about. Not covered: two lasting effects that each allow another
  cost (`paying` or `word`) both count as used. It would
  take two such effects on one card in exile or in a graveyard.
- **"A spell or ability you control exiles"** (Hero of Bretagard, Ranar) isn't about costs. A cost is paid by a player, who
  carries out its instructions (118.1), also while an ability resolves (118.12), and the rulings only speak of "the spell or
  ability that exiled them". No ruling says anything about costs, so this follows from the rules alone. What leaves the hand counts for
  any reason, by the rulings.
- **The X of Relentless Dead** ("you may pay {X}. If you do, return another target Zombie creature card with mana value X")
  is the mana value of the target. By 107.3f the player could choose another X as it resolves, but would
  then pay for nothing, as the target wouldn't be a card with that mana value. So only the X that does something is offered.
- **Yorion** needs 80 cards. A game doesn't know whether a deck is for Limited, where 60 would do, and with a commander the
  deck has exactly as many cards as it may have (903.5a), so there Yorion is never a companion, as the ruling says.
- **What would be put into two zones at once** (400.6) is asked of its controller, or of its owner if
  it has none, as part of the event in which it happens.
- **"Plays that card if able" (Word of Command) is tried once** (724.7): if what the controlling player
  chooses turns out to be illegal, the game goes back and nobody has to try again. All mana from
  abilities activated along the way has to be spent on it, or the attempt is illegal.
- **A subgame can fetch cards from the main game only if their owner knows which they are** (730.4,
  730.4a): those in public zones, and those the owner has seen. A permanent made of several cards
  isn't offered: no rule says which of its cards would come, or whether all of them would.
- **Modes that need a kicker** (601.4): a player chooses modes first, as in 601.2b. If their number is
  only allowed with the kicker, that has to be paid later, so they are offered only if it can be.
- **Players who keep undoing each other's actions** (733.3): after 40 actions in a turn, the game
  compares states whenever a player gets priority. If several players led it back to one, the first of
  them in turn order can't do the same thing in it again. How often an ability was used doesn't count,
  nor how much life was lost this turn and the like once it is over 30; the same goes for draws by
  a mandatory loop. One player alone may go on up to the decision limit.
- **A mandatory loop that can end by itself isn't a draw** (104.4b, 733.4): what is left of a "prevent the
  next N damage" shield is part of the state that is compared, and if coins, dice, or shuffling play
  a part, the same state has to come up 1000 times instead of 3. A way out that chance can take is
  then as good as certain to have been taken.
- **There are no shortcuts** (733.1, 733.2): agents make every choice, which a shortcut only announces.
- **Circled colors are part of a card's name in a deck list** (207.5): "Cryptic Spires (W U)". The plain
  name is refused with a hint, since the colors are chosen as the deck is made.
- **Questions about abilities name the kinds they are about** (`Game::working(&[Has::Cant])`, `kinds.rs`), so
  that objects without any are passed over. `Objects` remembers the kinds of each object until it
  changes; the invariant check compares them with the real ones. A new kind that is asked about has
  to be added to the list there.
- **Dependencies are built with full optimisation for tests**: that happens once, and makes the random
  games about 4% faster. More for the engine or the tests costs as much in building as it saves.

## Several players (8xx)
- **Whoever leaves in the middle of something** (800.4a): what they were casting, activating, paying for,
  attacking, or blocking with isn't finished, and their spells and abilities stop resolving where they
  are. If another player is in the middle of casting or paying for something at that moment, they
  finish that first, and what was about to happen at once happens.
- **A concession can't be undone** (104.3a): if casting a spell is taken back (734.1), whoever conceded
  meanwhile has still left.
- **Who declares again when somebody leaves** (508.1, 509.1, 805.10): the rest of a team that was attacking or
  blocking begins its declaration anew. Other defending players keep what they have declared.
- **If the starting player leaves before the first turn**, the next player has that turn, and nobody skips a draw.
- **Last known information about a player beats old rulings** (800.4i): an old ruling makes Entropic
  Specter 0/0 when the chosen player leaves. The rule now says that effects use what was last known
  about that player, so it keeps the size of their hand. That goes for the cards in their hand,
  library, and graveyard, and for the permanents they controlled.
- **Who answers for somebody who has left** (800.4g, 800.4h): for a spell or ability, its controller chooses
  another opponent, or answers if there is none; for a rule, the next player in turn order does.
- **Cards that were face down are named to everybody as their owner leaves** (702.143f, 708.9):
  `PlayerView.shown` lists them, since the cards themselves aren't in the game any more.
- **Redistributing life totals** (119.7, 119.8): each player gets one of the totals, and a player is only
  offered those they can get, so that everybody can have one in the end.
- **"Nobody else blocks" is known once the last defending player has declared blockers** (802.4a), so
  "blocks alone" triggers only then, although defending players block one after another.
- **Players sit in the order in which they are given** (800.5). Seating them at random (806.3) is up to
  whoever makes the game, later the batch runner.
- **Limited range of influence works in one place** (801): `has_qualities` says no to whatever is out of range
  of the controller of a spell or ability. Targets, choices, effects, triggers, and prevention all ask it.
  Named objects such as "that player" are checked as an effect looks them up (`refs`). Combat damage
  isn't limited, since creatures can only attack within range anyway. Other damage is limited by the range of
  its source's controller (801.2, 801.10).
- **Seats close up as the next turn begins** (801.2c). Attacking left or right (803.1a, 803.1b) goes by the
  next player who is still in the game, at once.
- **Players for whom the game is a draw, while others go on** (104.4e, 104.4f), leave it with the reason `Drawn`.
  The game's result is that of the players who go on.
- **Who is part of a loop** (801.16): the controllers of what is next to resolve while the states come round
  again. What waits below on the stack all the while isn't part of it.

## Teams (804, 808, 809, 811)
- **Teams, ranges, and whom one can attack are separate options** (`Config`), and `teams.rs` sets them as
  each variant usually does. Seats are in the order of the decks, so a team decides its order that way.
- **A team wins with everybody on it** (104.2c), also those who had lost before: `TeamWin` lists them all.
- **If an effect says that a player wins**, that player's opponents lose (104.2b, 801.14), and so the whole
  team wins unless an opponent was out of range.
- **Teammates always know each other's hands** (808.5, 809.7), instead of asking to look. In Alternating Teams
  only those who sit next to each other do (811.5), and that includes two whose neighbor in between has left.
- **The creatures' ability to be deployed** (804.2) is given in layer 6 before all other effects there, so
  "loses all abilities" takes it away.

## Shared turns and Two-Headed Giant (805, 810)
- **`turn.active` is the first player of the active team** in the order of seats who is still in the game (the
  primary player, 805.2). `is_active` says whether it is somebody's turn, and `side` who shares it. Because a team
  sits together, turn order already goes through one team after the other.
- **The primary player makes the team's joint choices**: attacks, blocks, and the order of all abilities that the
  team puts on the stack (805.7, 805.10b, 805.10d). The team can't be asked to agree.
- **Where a team may act in any order it likes**, the primary player says who goes first
  (`Reason::TeamOrder`) for mulligans (805.3a), actions with opening hands (103.6c, 805.3b), simultaneous choices
  (805.6: discarding, sacrificing, searching, "each player ..."), and draws if an effect that everybody can
  see may let them choose something as they draw (121.2d). They aren't asked if fewer than two of them have
  something to choose. A team is asked once the teams before it have chosen.
- **A team has priority as long as one of its players hasn't passed** since anybody has done something (805.5). Whoever
  has just done something is asked first, then their teammates.
- **Each player has the life total and poison counters of the team** (810.4, 810.10); what happens to one player is
  applied to all of them, but counts as life lost or gained only for that player (810.9).
- **An ability about "each player's upkeep" triggers once for each active player** if its text has
  `TriggeringPlayer`, and once otherwise (805.4d).
- **Shared turns and shared life are two options**, since Archenemy uses only the first (805.1, 904).

## Grand Melee (807)
- **The game goes on with one turn at a time** (`markers.rs`). `Game::turn` and `Game::stack` belong to that turn; the
  others are put away with everything that is counted per turn. Every time players would begin to pass, another turn
  goes on. So the turns take place at the same time, but each question still has one definite place in an order.
- **Which stack something goes on** (807.5b) is the one the player has priority for when casting it. Somebody with
  priority for two of them is asked for each in turn, which is how they choose.
- **"This turn" is the turn in which an effect began.** Damage is removed from all permanents in every cleanup step,
  as 514.2 says.
- **"It's your turn" is true during any turn of that player**, but sorceries wait for the player's own turn to go on.
- **There is always one marker**, even with fewer than four players (807.4a would give none).
- **The game doesn't change turns while there may be a loop**, or the loop would never be noticed.

## Vanguard, Archenemy, and conspiracies (902, 904, 905)
- **Their cards are given apart from the deck** (`Deck.vanguard`, `Deck.schemes`); conspiracies are in the
  sideboard, and their owner is asked which to use. A vanguard works in any game, so that experiments can mix them.
- **A scheme deck is a zone of its own** (`Zone::Schemes`), although it is a part of the command zone (904.4). That way
  hidden schemes are treated like the cards of any other deck.
- **"Set a scheme in motion" means the top one** unless the instruction names one that is face up.
- **An archenemy goes first in subgames and restarted games too** (103.1b). Power Play applies there as well (103.1c).
- **Vanguards go into a subgame, conspiracies stay behind** (730.2b says so only for vanguards); more conspiracies can
  be put into the subgame's command zone from the sideboard, and they go back there afterwards.
- **In a restarted game conspiracies are there from the start** and new names are chosen, since the old choice belongs
  to the game that ended (728.2).
- **In Archenemy Commander, one player with ten poison counters loses the game for the team** (904.13c): the shared life
  total brings the rules of 810.8 along, by which a team loses together.
- **What others know about a face-down conspiracy** is that it is one with hidden agenda. `Game::sample` guesses the card
  and its names; it draws names from the owner's deck, since any other would be pointless.

## Planechase (901)
- **`Config.planechase` says whether each player has a planar deck or everybody shares one.** For a shared deck, the
  cards the players bring along are put together. It is kept in the first player's list, and its cards change owners
  with the planar controller (901.15b).
- **A teammate who may planeswalk does so for the planar controller** (901.12): the ability belongs to whoever rolled
  (901.8), but only the planar controller can planeswalk (701.31a), and the die would do nothing otherwise.
- **"You" on a plane is both teammates** for effects and triggers (901.12c).
- **A planeswalking ability ends when a plane leaves the game** if it is on the stack right then (901.10a). One that
  triggers later isn't affected. A phenomenon that leaves doesn't end it. An ability of a phenomenon goes on under the
  next planar controller (901.10b), also if it is resolving right then.
- **In Grand Melee, there is a plane for each turn marker.** A planar controller who leaves takes their plane along
  if a marker goes too (901.14b), but the rules may designate another player's marker. When that one is removed, its plane
  stays for the turn that has none. If no turn needs it, it is put away without planeswalking.
- **The planar die isn't affected by "roll that many dice plus one and ignore the lowest"**, which compares numbers (706.7).
- **In a subgame the planar decks are used without what is face up**, and if a deck has no plane left there is no
  starting plane, because looking for one would never end (103.7).
- **Not covered:** cards that change what rolling results in as a whole, such as Fixed Point in Time, and a second
  planar deck such as that of Norn's Seedcore.

## Ante and drafting (407, 905.1, 905.2)
- **A game is played for ante only if `Config.ante` says so.** Otherwise a deck with cards about ante is refused,
  although other illegal decks aren't: 407.3 says that these can't be brought into the game at all.
- **Changes of ownership last**, also from a subgame to its main game and into a restarted game. In a subgame, everybody
  antes again, and its winner owns what is there (407.2, 730.2).
- **When a team wins, the ante stays with its owners**: 407.2 knows only one winner.
- **A draft isn't simulated.** Games start from decks, and what was noted (905.2b) is part of a deck (`Deck.notes`). The
  cards that were drafted and aren't played are the sideboard, from which cards are set aside before the game (607.2n).
  In the playtester, they are entered in the decklist under a line `Draft notes`; the page says which cards need them.
- **In the playtester, conspiracies count as part of the sideboard** wherever the decklist has them, because the game asks
  which of them to use. Of the sideboard of a Commander deck, only a companion is brought along.

## Making decks (100.2, 100.4, 903.5)
- **Checking a deck is apart from playing** (`decks.rs`, `deck_problems` in Python): games take any deck,
  so that experiments can be made with any cards. The checker lists everything that is wrong.
- **What a format bans or restricts isn't checked**: that is in no rule of the Comprehensive Rules, and
  neither is which cards belong to Standard (903.12b).
- **A card pool is given without added basic lands.** What a limited deck doesn't use has to be in its
  sideboard (100.4b). Drafting itself (903.13b to d) isn't part of the engine.
- **A Commander deck can name a companion as its sideboard** of one card, because it comes from outside the
  game. It has to fit the commander (903.11a).
- **Faceless One can be the only commander**, although it is a Background: 702.124k asks for a commander with
  "choose a Background", and it has that itself.

## Commander (903)
- **A deck's commanders are given apart from its other cards** (`Deck.commanders`), each perhaps with
  the color chosen for it (607.2p), since that choice applies while the deck is made. A game only refuses
  more than two. Whether a deck is legal is for the deck checker, so that experiments can bend it.
- **Color identity is worked out from the card data** (903.4): mana symbols in costs and abilities, color
  indicators, and what defines colors, on every face. `check_oracle.py` compares it with Scryfall for
  every card. Basic land types are apart from it (903.5d).
- **The state-based action asks once** (903.9a): one question to the owner for all of their commanders that
  have just been put into a graveyard or exile. An owner who can't know that a face-down exiled card
  is their commander isn't asked, because the question would tell them.
- **Going to the command zone instead of a hand or library** (903.9b) is an ordinary replacement effect
  without a source. It alone can apply again to the same event.
- **Cards from outside a Commander game** (903.11a) that don't fit the commander, or that share a name
  with a card their owner has in the game, aren't among those that can be chosen. For a companion, its
  special action isn't offered.

## Built-in players (brief, section 8)
- **Only what the player can see.** An agent gets a `Seat`, which gives it the question, an
  observation, and sampled games, never the true one. `Game::sample` sorts the unknown cards before it
  shuffles them, so games a player can't tell apart have the same samples, and the same agent gives
  the same answer in them. A test plays both and compares every answer.
- **The heuristic player tries things out** in one sampled game per decision and takes what `worth`
  likes best once the stack is empty, or after combat damage. Rules of thumb decide about mulligans,
  paying, attacks, and blocks. So it needs no knowledge of single cards, but it never plans for a later
  turn, holds nothing back, and doesn't play around what an opponent could have.
- **A budget in answers, not in time.** Each decision may go through a fixed number of answers, so
  that results are the same on any computer. On crowded boards it looks less far.
- **What fails isn't tried again.** An attack or a spell whose costs can't be paid after all is taken
  back (734.1). Whoever then chose the same again would go on forever, so it remembers for the step.
- **The idle player** keeps and passes: the opponent for goldfishing.
- **The Monte Carlo player** compares what the heuristic player would do with other answers, all in
  the same sampled games and with the same luck. It takes another one only if that is better by more
  than a standard error. When the heuristic player passes, it passes too: the rules of thumb that play
  on use up cards too early, which made it look good to waste one, and it lost more than it won.

## Experiments (brief, section 8)
- **Paired comparisons** pair single games: both versions get the same seed and the same first player,
  who changes from game to game. Playing each seed with everybody going first in turn was tried: 92%
  of those games had the same winner, so it doubled the cost and added little.
- **The interval of a comparison** is that of Bonett and Price for paired shares. Student's, which came
  first, contained the true difference in only 75% of cases when few pairs differ.
- **Who went first in a position** is worked out from the turn number, as if everybody had taken their
  turns in order.
- **Results have the numbers of the decks**, also with random seats (806.3, 807.3). Only the raw log has
  those of the seats. Teams, ranges, and archenemies go by seats, so random seats are refused there.
- **A position begins a turn of its active player**, so that turn is their first in `own_turn`.
- **Recording is part of the config** but not of the state: it changes neither hashes nor results, and
  sampled games have none of it, since the log can name hidden cards.

## From the last reading of the rules (M10)
- **"Defending player" where there are several** (508.5a, 802.2a): `Ref::Defender` is the player that the
  creature attacks, or the only one there is. A card that lets its controller choose says
  `Choose(from: [Defending], …)`, and one that targets says `ControlledBy(All([Defending]))`.
- **What a permanent could produce** (106.7) follows every replacement effect that applies if it is tapped
  for mana. If several do, any of them could be the last, and each one's mana counts.
- **A commander that comes back from a subgame** (730.5, 903.9b) waits in the main game's command zone while
  its owner is asked whether it stays there. If not, it goes to the library before that is shuffled.
- **Dungeons and emblems never leave the command zone** (309.2c), whatever an effect says. For emblems no
  rule says so, but none says where else one could be.
- **"Up to one target" and something that must be a target** (601.2c): the number of targets is announced
  first and can be none. Whoever chooses at least one has to choose what must be one.
- **An option that begins with choosing something** (608.2d) can't be chosen if there are fewer things to
  choose from than it says, also if nobody else can see that.

## Single cards whose texts leave something open
- **"Could block"** (Sorrow's Path, General Jarkeld) asks what 509.1a and 509.1b ask when blockers are declared. So
  a creature that has become tapped couldn't block, unless something lets tapped creatures block, though it goes on
  blocking what it blocks now (506.4b).
- **"Other players can't gain control of them"** (Guardian Beast) stops an effect that would give control as it begins
  (101.2). One that began while the Beast was tapped goes on when it untaps, since control has been gained already, and
  one that was stopped doesn't begin later (611.2c).
- **Charmed Pendant** isn't a mana ability, since its cost moves a card from a library (605.1a). It uses the stack. A
  ruling says otherwise, but the rules as they are now win over rulings.
- **"Are colorless sources of damage"** (Ghostly Flame) counts for protection, prevention, and whatever else asks about a
  source of damage. What asks about a red spell or a black creature that deals damage still finds one: they keep their
  colors, as the rulings say.
- **"It blocks an attacking creature of your choice"** (Balduvian Warlord, False Orders): only one that attacks the creature's
  controller, a planeswalker they control, or a battle they protect. No creature can block another one (509.1a, 802.4a;
  506.3e says it of what enters blocking), and nobody can choose what is impossible (608.2d). The rulings don't speak of it.
- **"Named Tiamat" on Tiamat** is that name, whatever Tiamat is called now. 201.5 is about text that means the object itself,
  and 201.5b changes only those names in an ability that another object gains.

## Playtester
- **The first version is far smaller than its brief**, as the owner asked: goldfishing only, no AI opponent,
  a skeleton for two players. So it is one HTML page and Python's own HTTP server, without FastAPI, React,
  or a build step, and without any dependency.
- **One control for every decision**: the page lists the options of `next_picks` as buttons, and marks the
  cards they are about. Nothing can get stuck because a kind of decision has no control of its own.
- **Seats are a list** in `Session`, each "human" or "idle", and `view` and `pick` take a player. For two
  people, what is missing is that the server tells browsers apart: it always uses seat 0.
- **What is answered without asking** is up to the settings under "Automations" (`Automations` in `session.py`),
  which stay for the next game and deck, and in the browser: paying mana, attacking with everything (off at
  first), putting triggered abilities on the stack in a random order, and passing where there is nothing to
  do, over one's own spells, and in the opponent's turn. Undo goes back to the last answer that somebody gave, so it takes back
  what was done without asking since. Space says yes wherever that can be said, except to a mulligan: it keeps the hand.
  Whole turns can go by if there is nothing to do in them. In the combat steps it stops only if something attacks.
- **What only makes mana** (`is_just_mana`) isn't something to do, and isn't listed unless "Show mana abilities" is on;
  a click on the card uses it anyway, and then nothing is passed. It is an ability that costs no more than tapping,
  mana, life, its own counters, or its own card, and does nothing else but harm: nobody uses a Treasure or a painland
  except to pay. The others are listed, and passing stops for them:
  those that give up something else (Ashnod's Altar, Phyrexian Altar), since a creature dying or a card
  discarded can be the point, and those that also do something good, such as drawing a card. So are those
  that say "Activate only as an instant" (Lion's Eye Diamond). By 605.1a these are mana
  abilities, but by 602.5e they can't be used while paying, so nobody would ever be asked in time. For
  them, passing stops even over one's own spells, because answering those is what they are for.
- **Autotap** is `Game::autotap` (`announce/autotap.rs`). Wizards hasn't published how MTG Arena's works, so it
  can't be the same in everything. What is documented, from patch notes unless it says otherwise:
  1. It leaves open mana that can pay for more cards
     ([April 2020](https://draftsim.com/mtga-updates-and-patch-notes/)), and thinks harder about tapping creatures so that something can be cast
     ([2025.52.20](https://mtgarena-support.wizards.com/hc/en-us/articles/41752489132564-Patch-Notes-2025-52-20)).
  2. It avoids losing life if it can, and players see it tap creatures before painlands for that
     ([players](https://steamcommunity.com/app/2141910/discussions/0/4335357576655508263),
     [players](https://steamcommunity.com/app/2141910/discussions/0/4695657593802077497)).
  3. For generic mana it takes the colorless mana of a painland before other lands, and permanents that make a variable
     amount later than others
     ([2022.21.0](https://mtgarena-support.wizards.com/hc/en-us/articles/10838477467028-Patch-Notes-2022-21-0)).
  4. It sacrifices two Treasures before it taps Mana Vault or Grim Monolith, but not three
     ([2026.56.10](https://mtgarena-support.wizards.com/hc/en-us/articles/46389734064532-Patch-Notes-2026-56-10)).
  5. It keeps a land with an Aura that matters (Old-Growth Troll) if it can, and a land that the ability is about to animate
     ([Kaldheim](https://upcomer.com/here-are-your-magic-the-gathering-arena-patch-notes-for-kaldheim/),
     [March 2019](https://www.tentonhammer.com/news/mtga-march-27th-patch-notes)).
  6. It keeps lands with other abilities, players say too much
     ([a guide](https://sites.google.com/view/asap-bg-to-mtga/playing-a-match)), and as many colors as possible
     ([a player, in a thread where a developer answers](https://devtrackers.gg/magic-arena/p/cae667a9-psa-with-eld-releasing-soon-be-extra-careful-with-auto-tapper-when-dealing-with-spells-that-have-adamant)).

  The support site refuses automatic reading, so its notes were read as a search engine quotes them.
  The order in which these count is a judgment. First mana that is there already is used. Then, of the ways to
  pay, the best one has, each only if the ones before are equal: the least that is given
  up for good (what is sacrificed, exiled, or discarded, and what doesn't untap), so no Treasure is spent while lands can
  pay, even if one of them costs life, unless that life is the last; the least other harm (life, counters); the most other cards in hand that could each still be cast
  this turn; the least burden (creatures weigh most, then a second ability, an Aura, and being an artifact);
  the most mana left; the most colors left; and the least flexible sources. What each
  ability does is found out by trying it in a copy of the game, not by its name. Basic lands aren't
  preferred as such: they come first because they do least.
- **What autotap leaves to the player**: whether to pay life for a Phyrexian symbol (hybrid ones are settled like
  the lands), which creature to sacrifice, which card to discard, or which
  cards to exile for delve if not all of them go. Lands are tapped before creatures for convoke; cards are
  exiled for delve before lands are tapped. If it finds no way, the player is asked, as they are with it turned off.
  Costs of attacking and other abilities are paid like spells. Two ways of paying that differ in effect
  (adamant) aren't offered as in Arena. Simulated games go on using `payment_advice`, which is quicker and simpler.
  Which mana pays for doubling the unspent mana (Doubling Cube) is the player's to say if there is some already. Nor
  does it go on turning mana into other mana: if a source has done that more often than there is mana to pay, it asks.
- **Choosing some of several things** shows all of them at once (`Decision::menu` in `playing.rs`), and "Choose none" or
  "Done" when that is enough. Agents still decide about one after the other (`next`), since that reaches each answer
  only once. From more than five, a field finds them by name.
- **What is about to be lost** (`Game::lost_by_passing`): if one's own permanent has an ability that can be used now, and will be
  gone once the top of the stack has resolved, passing stops before that, also over one's own spells and with nothing but
  mana abilities: Urza's Saga can still make mana. It is found by trying it in a copy, with the first answer to each
  question, so what depends on another answer is missed. What goes away without the stack gives no such chance by the rules.
- **The stack** shows what is on it when somebody is asked. What resolved since the last answer without a question
  is shown there for a moment (`Game::run_watching`), while the game has already gone on.
- **Auto attack all** attacks players rather than what they control. If the same attack is asked about again, because its
  cost wasn't paid, the player decides.
- **The turn that is shown** counts rounds (`Game`'s `Rounds`): it goes up when somebody who has had a turn in this
  round begins another one, so both players' first turns are turn 1. An extra turn belongs to the round it is in, and says "(extra)";
  a turn that is skipped counts as had. Rules, records, and `Observation.turn` go on counting each turn.
- **The button for passing says where the game stops next.** The session tries it out in a sample of the game
  as this player sees it, never in the real one, so that the label can't give away a hidden card. If a card is drawn or
  anything else turns up on the way that nobody knows yet, it says only "Pass to next turn", or "Pass" within a turn.
- **A list with a commander** starts a Commander game with 40 life, any other list one with 20. Alone against the idle
  opponent, a Commander deck starts as in multiplayer, which it is for: the first mulligan is free, and the first player
  draws (`Config::multiplayer_start`). Two people would play by the rules for two players, with neither.
  The idle opponent has as many Wastes as the player has cards, with the commanders and without what is beside the deck.
- **Cards are put back only once a hand is kept**, although CR 103.5 has them put back after each mulligan. The
  session asks first and then gives the engine both answers; what goes back before another mulligan is
  shuffled in anyway. With Serum Powder in hand it matters, so then the order of the rule stays.
- **Triggered abilities go on the stack in a random order** unless that is turned off. Then "Random order", or
  space, does it for those that are waiting.
- **The battlefield never scrolls or cuts anything off.** `arrange` in `index.html` is a function without a page: it
  makes cards smaller first (to 84 pixels), then lets them cover each other (62% of each stays visible, and what
  there is to know is written there), then both. Lands have a band of their own, and stand beside the other
  noncreatures if there is no height for another row. `test_playtest_board.py` checks it with Node, and the page
  itself in Chrome if Playwright is there; without them those tests are skipped.
- **What is the same in every way is one stack** (`like` in the view: everything of an object that this player
  can see, except its id, and what `bound` finds: that one can't block this turn, or is sacrificed later). Tokens and lands always are, other cards only when there isn't room. A click takes one of a stack.
- **Attackers are chosen on the page, in any order,** and declared together (`Session.declare`), since the engine asks
  creature by creature. If they can't attack like that, the session says which one is the reason, and nothing happens.
- **Yellow is a thin line, red a wide band, orange dashed**, and attackers, blockers and targets have a sign as well,
  so that nobody has to tell the colours apart.
- **Cards move, but nothing waits for them.** The page is drawn anew as before and is at once right; `settle()`
  then puts each card back to where it was last seen and lets it go to its place (at most 180 ms, only
  translate, scale, rotate and opacity). Which new object is which old one [CR 400.7] comes from the log of the engine
  (`trail.py`), never from a guess, and ends where a card was hidden from the player. The log is
  emptied each time it is read, so what can be gone back to doesn't keep it. Undo, restart and
  `prefers-reduced-motion` show the new state without any of it.
- **Graveyard order isn't asked** in the playtester.
- **A face-down card of one's own** has its name and picture, but the size, colors, and types that it has now.
- **A click counts only for the question that the page shows** (`now` in the server's answers). A page of
  another tab that is behind gets the game as it is instead.
- **If the engine breaks while it answers,** the game goes back to the question before, and the page shows the error.
- **What cards say comes from Scryfall's bulk data**, because the engine knows what a card does but not its
  wording. The whole file (26 MB) is fetched at the first start and every 30 days, in the background, so no
  site learns which deck is played; only names and texts are kept, in `~/.cache/mtg-playtest`. Without it,
  a card shows its keywords and activated abilities, and says so if it has others. So do tokens, whose
  names don't tell them apart. An object without abilities shows no text, and keywords that its text
  doesn't mention are listed apart: something gave them to it.
- **Zones are piles beside the hand**, with the newest card on top: library, graveyard and exile always, then the
  command zone, phased-out permanents, and the opponent's graveyard when there is something in them. The library shows
  a card back (our own, not that of Magic) unless this player knows the card on top. If that is the only card known
  there, or a card is alone in the command zone, a click does what can be done with it; otherwise it shows the pile.
- **A new game waits behind a screen for its card images**, with a button to play at once. The game itself doesn't wait.
- **Holding a card down enlarges it**, and nothing else: the click at the end of a hold is ignored, and so is
  the next one, anywhere, which closes it. Resting the mouse on a card in any zone for 2 seconds enlarges it until it moves.
- **Card images are fetched per deck and kept only in the server's memory** (`images.py`), so nothing has to be
  deleted: a new deck or the end of the program drops them. With "Use card images" on, Scryfall can tell
  which cards are in the deck, unlike with the texts; without it, nothing about the deck is sent.
- **Symbols in costs and texts** are those of Scryfall (`symbols.py`). They say nothing about a deck beyond which symbols it
  has, and are kept with the texts in `~/.cache/mtg-playtest`, not in the repository. Without one, the page draws a circle.
- **Which printing**: set and number, else the set, else the oldest one (Scryfall's `prefer:oldest`, which
  counts promos). So a set that can't be read or doesn't have the card gives the oldest. The engine doesn't
  tell copies of a card apart, so the first printing in the list stands for all of them.
  Moxfield names a printing for each card, chosen or not. So an import checks "Ignore the printings in the list", for
  exactly that list: a change to it unchecks the box, unless the player has set it by hand.
- **Tokens are in one pile if they look the same**: name, size, abilities, state and picture, whatever made them,
  as on Arena. Two of the same kind with different pictures are in two piles, and so are those that something
  is only true of one of (`bound` in `session.py`: it can't block this turn, or is sacrificed later).
- **Which token card**: one of the set of the printing of the card that made it, or of what came out with that
  set; else the nearest by date. Scryfall names a token for each printing, but the newest one where it knows
  none of the set, so its answer only chooses among those of one set. A token is known by name, types, colors,
  size, and keywords, and by its maker if the engine tells it. If the set's own token card differs only in not
  saying "haste", as many do, it comes before one of another set that says so.
- **All token cards are in a table in the repository** (`tokens.json`, 450 KB, made by `mtg-cards tokens
  --build` from the bulk data), so nobody has to be asked which tokens a deck makes; only the pictures are
  fetched, after those of the cards. For 64 tokens that were never printed, a similar one stands in, chosen by
  hand in `tokens_by_hand.json`; the page gets `stand_in` for them. A token that nobody expected, such as one of
  a chosen type, is looked up in the whole table when it appears, and drawn as text until its picture is here.
- **Over a picture** come size, counters, and what was given to the card; enlarged, it has today's text
  below, because old printings have old wordings.
- **The opponent is an icon with their life total**, and can be clicked whenever an option is about them, as
  `label` says in `players`: as a target, for example. The same option stays in the list.
- **"Attack all"** takes, creature by creature, what `next_picks` offers, so it is never an illegal attack.
- **A question about a target quotes the card** ("Choose target creature you control (1 of 2)"), and only the mode that it
  is for is shown. The engine says which instance of "target" is asked about (`AbilitiesBehind::announcing`). The words are
  the card's only if it says "target" as often as the ability has targets, and with the same types; otherwise, as for equip,
  they come from the engine's data (`wanted_text`). Options keep their names, and whose they are is beside them (`detail`).
- **The playtester calls abilities what the card calls them.** `wording.py` matches the Oracle text to
  the abilities that are printed on the card, and what an object has in play to those by equality.
  So an ability that it gained never gets a line of the card. Where the match leaves doubt, the words
  come from the engine's data ("Suspend 1—{R}"), which is vaguer but not wrong. Two things that only
  the engine knows are asked of it: which keyword an ability is part of the meaning of
  (`keywords_behind`), and which ability is on the stack or waits for it (`Game::abilities_behind`).
- **Against a bot, a forced question is answered by the session, not by the engine** (`auto_forced` is off). Otherwise a
  spell of one's own would resolve before it was seen on the stack, and a stop where one can only pass would be skipped.
- **The bot's moves are only watched, never replayed**: the browser gets each state as it happens, and nothing that the
  player can't see. Skipping ends in the same state as watching.
- **Two sides look like one.** The table against a bot is the one for playing alone with another board across, without a phase
  bar, colours for the sides, or a panel at the end: the owner found those too much like Magic Online.
- **Lands with one name overlap, and are stacked from five on** (`STACKED_LANDS`), counted whether tapped or not, so that tapping
  one doesn't change how the others lie.
- **The real back of a card is shown**, from Scryfall, and kept beside the symbols, not in the repository. Without images
  or a connection, the page draws one.

## Cards from their text
- **`mtg_cards` refuses a card unless it understands every word of it.** A rule is a pattern for a whole
  clause (`parse.py`), and what is ambiguous is refused, even if one reading is likelier: what "it" is
  after something else was mentioned or a target has moved, "other" than which, whether "tapped" is about
  both of "artifact or creature". No guesses: a wrong card would spoil games without a sign of it.
- **Checks**: definitions must be read by the engine; `uv run mtg-cards coverage` tries every
  card in Scryfall's file and compares those that were also written by hand. Hundreds of those differ, mostly in how the same is written, so
  that alone doesn't show a mistake. Being readable isn't proof either: cards are read against their text and played as
  well (`mtg-cards soak`).
- **They are kept for good**, unlike pictures: `mtg_sim/library.ron`, one line for each card, is a part of
  the repository, and `import mtg_sim` adds what is in it, so simulations have those cards too. At first
  a card only got there when somebody played a deck with it. Now every card that the parser understands
  is there, because the owner asked for it: `mtg-cards import` adds what is new, and is worth running
  again whenever the parser or the engine has learned something. What it costs at every `import mtg_sim`
  is under "Speed". Tests of the whole pool leave these cards out, to stay fast; `test_library.py` and
  `test_this_turn.py` play with some of them. A definition by hand in `crates/cards/data` comes first.
- **They need no rebuild**: `_native.add_cards` adds to the cards for new games. A running or saved game has
  its own definitions. The page says which cards of a deck were made this way.
- **What is refused gets written by Claude**, not replaced with a blank card, which the owner didn't want: it
  would change how a deck plays. See the next section.

## Cards from many people
- **One file for each card** (`mtg_sim/cards`), so pull requests don't get in each other's way, and no rebuild.
  Before, they were in one file that was compiled in, with tests in Rust: each card cost a build, and any two
  pull requests had a conflict.
- **A pull request with cards is only data**, tests included, and CI refuses any mixture. So a green one can be
  merged without reading code from strangers, and can't break another card.
- **Claude writes only what needs thought.** When half of all cards were open, 78% of those had a single line that the
  parser didn't understand. The brief has the rest of the definition, the nearest wordings, and nothing else; the answers for all cards
  go into one file; the tool says only what is wrong. No document has to be read, which `CLAUDE.md` says too.
- **Tests are played through `Session`**, not the bare engine: what the owner wants is a card that works in
  the playtester. Their language can say what players do and see, and nothing about the inside.
- **A test has to be able to fail.** Each effect, condition, and number that was written is left out or changed
  in turn, and some test must notice. That is what makes tests by the author of a card worth something.
- **The words of a line are compared with its definition** (`examine.lint`), since a test only covers what its
  author thought of. It was measured on the lines that the parser understands: 38 false alarms in 16,275, and
  83% of definitions that belong to another line are noticed. `despite:` with a reason overrules it.
- **A line that was written once is reused** for all cards that have only such lines, also with other numbers if
  it is clear which number is which. They say which card they come from (`from:`), and the check makes them again and compares.
  A wording that keeps coming back should still become a rule of the parser.
- **The hash of the Oracle text** is in each file, so a card with errata is noticed rather than wrong.
- **`needs:` files** name what the engine lacks, so that nobody tries in vain, and `mtg-cards status` lists them. Some
  stay that way: cards that do something during a draft, which isn't simulated, and cards that are thrown on a table.
- **A fresh Claude reads each batch** against its text. It is the only step besides writing that costs tokens, and
  the only one that finds a misread rule that the tests share.

## Many wordings
- **Rules of the parser are in many files** (`mtg_cards/rules`), most of them for one family of wordings and some for
  single cards. They were written side by side, and files of their own kept them from colliding. Which rule comes first
  goes by the names of the files, after those of the base.
- **What several players do happens at once**, after all have chosen in turn order (101.4, 608.2e). `several.py` turns
  "each player ..." into that, also in cards where one after the other would mostly come to the same: abilities
  that trigger can tell the difference, and so can whoever chooses later.
- **What a card refers to after it has moved** is found only if the definition says so (400.7): `Now(This)`, or the slot
  of the effect that moved it. Without that the effect silently does nothing.
- **A wrong card is taken out.** If the engine can't do what a card says, the parser refuses it again, and
  `mtg-cards pool --write` drops it from `library.ron`.

## Where the engine falls short
Known, and left as it is, because it is rare or would cost much:
- **Something may be offered that can't be paid for** (601.2h). The search for a way to pay ends after a number of tries, and
  then says yes. That also goes for targets that change the cost, and for an X that nothing fits. The action is
  taken back (734.1), and the playtester says so.
- **"Costs more unless it targets ..."** counts in full before there are targets (601.2c, 601.2f), so a spell that could be
  paid for with the right target may not be offered. Mavinda, the only such card, says {8} more for each spell and {8} less
  with such a target, for which the search is hopeful.
- **A companion that asks for a larger deck** (Yorion) takes the smallest deck to be 60 cards, also in a Limited game.
- **What a permanent could produce** (106.7) takes account of five different effects like "white instead of any other
  color" at most, and leaves out what a sixth would add. Only Hall of Gemstone, False Dawn, and Quarum Trench Gnomes have
  one: it takes four Halls with different colors in one turn, though Hall is a world enchantment, and both of the others.
- **Work that is too much ends the game** (`bounds.rs`) as `Aborted`, though by the rules it would go on.
- **A loop of mandatory actions in which something grows** isn't seen to be one (104.4b, `repeat.rs`): life, counters,
  abilities given until end of turn, a list of what was noted. By the rules it is a draw if nothing ever comes of that, but
  whether that is so can't be told in general. It ends as `Aborted`. What waits on the stack below the loop may grow, and
  amounts of this turn count as "a lot" from 30 on.
- **Which choices could end a loop** is looked for in 300 states, and in twice as many each time it comes round again, up to
  2,400. What waits on the stack is compared by which kinds of abilities there are, not how many or in which order.
- **Requirements to attack or block are left out on large boards** (508.1d, 509.1c, `MOST_WORK` in `pairing.rs`) if they come
  together with restrictions that connect all creatures: from about 15 attackers with menace and as many blockers that all
  have to block. Restrictions always count, and requirements that are about one creature each have no limit.
- **Whoever chooses so many targets that nothing is left for a later one** ("up to two target creatures you control", then
  "another target creature") is only told so afterwards: the spell is taken back (601.2c, 734.1).

## What has happened this turn
- **Everything that happens is remembered** (`past.rs`): each batch of events of this turn and the one before,
  with the objects it was about as they were then. Cards ask in the words of triggers (`Happened`, `HowOften`,
  `HowMuch`), and the code that finds triggers answers, so whatever can trigger an ability can be asked
  about, without a new counter for each question. The older counters (`AttackedWith`, `LifeLost`, ...) stay,
  since cards and keywords use them. Events are left out by name, so a new kind is remembered unless
  somebody decides otherwise. This made games between Heuristic agents about 2% slower and those between
  Random ones about 15%. It was chosen over recording only what a deck asks about, which would leave
  cards added or created later without a past. "This game" isn't covered.

## Who puts something onto the battlefield (110.2a)
- **Some cards ask who did it**, whoever controls it then (rulings on Nature's Wrath, Thelon's Chant, Land Equilibrium and
  Arboria). `Move::putter` says so: whoever plays the land (305.1), controls the permanent spell that
  resolves (608.3), creates the token (701.7a), or is told to by an effect. That is "you", unless the text names somebody else:
  "that player puts it onto the battlefield" is `put_by`, which the parser adds (`rules/who_puts_it_there.py`).
- **"Return" counts as "put"**, since it is the same instruction about a card that was there before.
- **What was exiled "until" something happens** is put back by nobody: 610.3 has an effect return it, which tells no player to.
- No rule or ruling says the last two outright; they are the plainest readings.

## Snowblind (613.4c, 613.7, 613.8)
"Enchanted creature gets -X/-Y", where Y is at most its toughness minus 1.
- **It waits for all else that changes its toughness in layer 7c**, whenever that began: what those effects do changes what this one does,
  so it depends on them (613.8a). Without an answer for counters in 613.8a, which speaks of effects, they are treated the same: 613.4c
  applies "effects and counters" together, and 613.7c orders them as if they were effects. So a +1/+1 counter that comes later is
  part of the toughness that Y is compared with, as the text says: "enchanted creature's toughness", not what it was (611.3a).
  There is no ruling. The other reading, by timestamps, would make the result depend on which of them was there first.
- **Y is never less than 0** (107.1b), so it doesn't save a creature whose toughness is 0 already.

## Testing only what changed
- **`./verify` skips a test only if nothing it depends on has changed since it passed**, not by which
  rules a change seems to be about: in the engine nearly everything touches everything.
  `./verify --all` runs all of it, and fails if a game goes differently than it did before.
- **Rust test programs** are skipped when the compiled program is the same, byte for byte. What it could
  learn from elsewhere (files, clocks, the environment) is searched for in the code, and fails the run.
- **Each random game** is kept by the source of `engine` and `sim`, the compiler, and how the game
  begins (`kept_at` in `check.rs`). A saved game has everything it needs to go on, which the games
  check themselves, so a new or changed card replays only the games that have it, or whose cards name
  any card there is.
- **Python tests** are skipped by file when the engine, `mtg_sim`, and the file's own inputs are the
  same. `rules/opened.py` fails a run that reads any other file of the project. Those that don't need the
  cards that are data (`alone` in `verify`) run without them (`MTG_NO_LIBRARY`), so a new card or parser
  rule doesn't repeat them.
- **`--quick`** plays a tenth of the random games, tries everything at a quarter as many of their decisions
  (invariants are still checked after every event), stops games of players who think after 300 decisions
  instead of 1500, and takes a quarter of the games for statistics. A full run that passed counts for it.
- Any change to the source of the engine, even to a comment, plays all games again.

## Speed
Measured as processor time or instructions, next to the version before, since time by the clock depends on what else runs.
- **The parser** tries only the rules whose fixed words are in a text, and remembers what it made of a line
  (`matching.py`, `parse.py`): 32,600 cards went from 31.9 to 10.3 s with the same result for each.
  `mtg-cards pool` uses processes, and repeats only what could differ: 23 to 8.5 s, or 0.8 s if nothing changed.
- **`library.ron` is read by line when a card is needed.** The engine only finds where each definition
  starts, and reads all of them once after the file or the engine changed: a mark in
  `~/.cache/mtg-playtest/checked` says that this file was fine. So a mistake is still found at the first import, and
  importing takes 0.11 instead of 0.78 s. A compact binary form was not needed. The first view of a
  game took 320 ms, because the names of all cards were gathered for it, and takes 1 to 2 ms.
- Asking the engine less often from `session.py` made no difference that could be measured for `pick` (0.5 ms)
  and `view` (0.8 ms): most of the latter is making the texts.
- **The layers are applied again only if something they look at has changed** (`calm.rs`). Each time, the engine notes
  which kinds of things the effects at work look at: whose turn it is, life, hands, what is tapped, and so
  on. Whatever isn't on the list of those that are understood counts as looking at anything, so a new filter or value is
  slower, not wrong. `check_invariants` applies all of them anyway and compares, after every event of the random games.
  Leaving out one thing at a time on purpose showed that the quick random games didn't notice it for life, what is tapped, and
  combat: no deck had such an effect alone. `effects_that_look_at_other_things_keep_every_promise` does, and finds each.
- **Questions about abilities pass over what can't have any** of that kind, now also for activated and mana abilities
  (`kinds.rs`). Triggers, state-based actions, and what enters ask the cheap question first.
- Games with random decks of 60 cards from the library (`cargo run --release -p mtg-sim --example library`) take
  33 instead of 75 billion instructions between Random players and 35 instead of 70 between Heuristic ones. All of
  them, and the random games of `properties.rs`, end in the same states as before.
- The three simple decks of `speed.rs`, same seeds, before all this and after: Random 132, 122, and 130 games per second
  became 159, 191, and 162; Heuristic 98, 121, and 43 became 111, 165, and 51. Copying a game became about 10% slower
  (2.18 to 1.96 million per second).
- `test_python_understands_every_card` plays its games in 4 threads, since the engine lets go of Python's lock: 63 s by
  the clock instead of 195 on a very busy computer, and as much processor time. The quick run of `properties.rs` went from
  361 to 278 s of processor time only because games are faster: a third of what is left is `check_invariants`,
  nearly all of it applying the layers anew. That is what finds mistakes in the skipping above, so it stays.
- **What lasts longer than its spell** (`lasting.rs`) is kept with the kinds of its rules and with what it does, ready for
  the layers. Long games gather hundreds of these, and each was copied and looked through for every question.
- **All effects of a layer are applied in one go** if none can depend on another. Before, the next one was looked for
  again after each. The first version applied an effect twice that lasts and works in two layers; no random game
  showed it. `a_rule_for_a_time_in_two_layers` does.
- **Rare large parts of card definitions are boxed** (`card.rs`): an ability takes 312 instead of 680 bytes. The files
  look the same.
- **Names to choose from are found once for each question** (`names.rs`), if what is asked is printed on the cards. That
  was 9% of the time of Heuristic players: 34,000 names were sorted for each choice.
- All of these together, with random decks from the whole library, loading included: Random players 75.5 to 65.4 billion
  instructions; Heuristic ones 103.5 to 72.1 with some seeds and 103.5 to 85.6 with others. At most 735 instead of 914 MB
  of memory. The simple decks of `speed.rs` are up to 10% faster, copying a game is as fast as before. About 2,800
  games ended in the same states. What notices loops has other private keys, so `state_hash` can differ from
  that of an older version.
