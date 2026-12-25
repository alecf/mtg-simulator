//! Print every fixture card and sticker sheet as JSON, for check_oracle.py.
fn main() {
    let cards: Vec<_> = mtg_cards::CardDb::fixtures().iter().collect();
    let sheets: Vec<_> = mtg_cards::sticker_sheets().values().collect();
    println!("{}", serde_json::to_string(&(cards, sheets)).unwrap());
}
