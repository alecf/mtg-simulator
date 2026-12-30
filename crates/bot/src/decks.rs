//! Lists of cards as text: "4 Island" in each line.

use mtg_cards::CardDb;
use mtg_engine::Deck;

/// A deck with its name.
#[derive(Clone, Debug)]
pub struct Named {
    pub name: String,
    pub deck: Deck,
}

/// Reads a list. Empty lines are ignored.
pub fn read(db: &CardDb, name: &str, text: &str) -> Result<Named, String> {
    let mut list = vec![];
    for line in text.lines().map(str::trim).filter(|l| !l.is_empty()) {
        let wrong = || format!("{name}: \"{line}\" isn't a number and a card");
        let (n, card) = line.split_once(' ').ok_or_else(wrong)?;
        // The engine calls a split card by its left half.
        let card = card.split(" // ").next().unwrap_or(card).trim();
        list.push((n.parse().map_err(|_| wrong())?, card));
    }
    let cards = db.deck(&list).map_err(|e| format!("{name}: {e}"))?;
    Ok(Named { name: name.to_string(), deck: Deck::from(cards) })
}
