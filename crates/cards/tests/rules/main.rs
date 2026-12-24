//! Rules questions, grouped by subject. Expected results come from the CR text.

mod abilities;
mod actions;
mod auras;
mod banding;
mod basics;
mod battles;
mod bonding_keywords;
mod casting;
mod casting_keywords;
mod characteristics;
mod combat;
mod combat_corners;
mod combat_keywords;
mod conditional_combat;
mod copies;
mod corners;
mod costs;
mod counters;
mod crew_keywords;
mod damage;
mod declaring;
mod details;
mod doing;
mod ending;
mod entering;
mod entering_combat;
mod entering_keywords;
mod examples;
mod face_down;
mod faces;
mod fine_points;
mod for_a_time;
mod frames;
mod halves;
mod hidden_keywords;
mod insets;
mod interactions;
mod interface;
mod keeping;
mod keyword_costs;
mod keywords;
mod later_keywords;
mod layer_corners;
mod layers;
mod libraries;
mod limits;
mod making;
mod mana;
mod markers;
mod mode_keywords;
mod newer;
mod newest_keywords;
mod odds;
mod outside;
mod paying_instead;
mod permissions;
mod phasing;
mod planeswalkers;
mod preventing;
mod protecting;
mod rare_keywords;
mod replaced_events;
mod replacing;
mod reviewed_instances;
mod reviewed_keywords;
mod ring;
mod setup;
mod skipping;
mod spell_keywords;
mod spells;
mod text;
mod tokens;
mod totals;
mod triggers;
mod turning;
mod turns;
mod upheaval;
mod x;

/// The examples in the documentation are the fixture cards of the same names.
#[test]
fn documented_cards() {
    let text = include_str!("../../../../docs/CARD_FORMAT.md");
    let mut n = 0;
    for part in text.split("```ron\n").skip(1) {
        let card = part.split("```").next().unwrap();
        let mut db = mtg_cards::CardDb::default();
        db.add_ron(&format!("[{card}]")).unwrap_or_else(|e| panic!("{e} in {card}"));
        for c in db.iter() {
            assert_eq!(Some(c), mtg_cards::CardDb::fixtures().get(&c.name));
            n += 1;
        }
    }
    assert_eq!(n, 12);
}
