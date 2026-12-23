"""Tests of the ledger tooling itself: a checker that cannot fail proves nothing."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cr_parse
import ledger


class Parser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.raw = cr_parse.load()

    def corrupt(self, old, new):
        self.assertEqual(self.raw.count(old), 1, old)
        raw = self.raw.replace(old, new)
        try:
            return cr_parse.validate(cr_parse.parse(raw), raw)
        except cr_parse.ParseError as e:
            return [str(e)]

    def test_pinned_text_is_clean(self):
        self.assertEqual(cr_parse.validate(self.doc, self.raw), [])

    def test_known_irregularities_are_kept(self):
        rules = {r.id: r for r in self.doc.rules}
        self.assertTrue(rules["119.1d"].text.startswith("In a two-player Brawl"))
        self.assertIn("704.5aa", rules)
        self.assertEqual(sum("\n" in r.text for r in rules.values()), 2)  # continuations

    def test_missing_rule_is_detected(self):
        self.assertTrue(self.corrupt("\n104.3b ", "\n\n"))

    def test_duplicate_rule_is_detected(self):
        self.assertTrue(self.corrupt("\n104.3b ", "\n104.3a "))

    def test_last_subrule_glued_to_previous_line_is_detected(self):
        start = self.raw.index("\n704.5aa ")
        prev_end = len(self.raw[:start].rstrip())
        raw = self.raw[:prev_end] + " " + self.raw[start + 1 :]
        self.assertTrue(cr_parse.validate(cr_parse.parse(raw), raw))

    def test_unparseable_line_is_detected(self):
        self.assertTrue(self.corrupt("\n104.3b ", "\nstray text "))


class Checks(unittest.TestCase):
    def setUp(self):
        self.doc, _ = cr_parse.load()
        self.links = ledger.Links()
        self.entries = ledger.build(self.doc, {}, self.links)

    def problems(self):
        return ledger.problems_in(self.doc, self.entries, self.links)

    def test_fresh_ledger_is_clean(self):
        self.assertEqual(self.problems(), [])

    def test_implemented_requires_test_and_code(self):
        self.entries["104.3a"]["status"] = "implemented"
        self.assertEqual(len(self.problems()), 2)

    def test_note_is_required(self):
        self.entries["104.3a"]["status"] = "deferred"
        self.assertEqual(len(self.problems()), 1)

    def test_bulk_notes_are_rejected(self):
        for i in ("104.1", "104.2", "104.3", "104.4"):
            self.entries[i].update(status="definitional", note="heading with no behavior")
        self.assertEqual(len(self.problems()), 1)

    def test_changed_text_is_detected(self):
        self.entries["104.3a"]["hash"] = "0"
        self.assertEqual(len(self.problems()), 1)

    def test_unknown_tag_is_detected(self):
        self.links.tests["999.1"].add("x")
        self.links.tests["104.1#9"].add("x")
        self.assertEqual(len(self.problems()), 2)

    def test_missing_entry_is_detected(self):
        del self.entries["104.3a"]
        self.assertEqual(len(self.problems()), 1)


if __name__ == "__main__":
    unittest.main()
