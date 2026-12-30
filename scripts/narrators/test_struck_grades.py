"""Every struck grade says why, and a hand-read grade is never struck as well."""
import json
import os
import unittest

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "narrators")


def load(name):
    with open(os.path.join(DATA, name)) as handle:
        return json.load(handle)


class StruckGrades(unittest.TestCase):
    def setUp(self):
        self.struck = load("grade_corrections.json")["struck"]

    def test_each_is_struck_once_with_its_reason(self):
        keys = [(s["source_key"], s["grade"]) for s in self.struck]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertFalse([s for s in self.struck if not s.get("why")])

    def test_a_weak_route_does_not_weaken_the_man(self):
        self.assertIn(("khoei:36471", "daif"), {(s["source_key"], s["grade"]) for s in self.struck})

    def test_no_grade_is_both_read_by_hand_and_struck(self):
        struck = {(s["source_key"], s["grade"]) for s in self.struck}
        read = {(r["source_key"], r["grade"]) for r in load("grade_readings.json")["readings"]}
        self.assertFalse(struck & read)


if __name__ == "__main__":
    unittest.main()
