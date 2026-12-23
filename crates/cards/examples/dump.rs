//! Print every fixture card as JSON, for check_oracle.py.
fn main() {
    let cards: Vec<_> = mtg_cards::CardDb::fixtures().iter().collect();
    println!("{}", serde_json::to_string(&cards).unwrap());
}
