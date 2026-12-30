#!/usr/bin/env python3
"""Run-on entries: each part goes to its own man, no key moves, and a second run changes nothing."""
import copy
import json
import os
import unittest

import part_run_on_entries as p

HERE = os.path.dirname(os.path.abspath(__file__))


def entry(text):
    return {"primary_arabic_name": text.split(".")[0], "reliability_grade": "not_assessed",
            "source_assessments": [{"assessment_ar": text}]}


ITEM = {"entry": "ardabili:0", "keeps": "جميع بن عمير. مروك بن عبيد عنه",
        "parts": [{"heading": "جميل بن دراج", "text": "جميل بن دراج ثقة",
                   "same_as": "najashi:353", "source_key": "ardabili:2"}]}


class PartRunOnEntries(unittest.TestCase):
    def setUp(self):
        self.book = [entry(ITEM["keeps"] + " جميل بن دراج ثقة"), entry("حفص. له كتاب")]

    def test_the_neighbour_gets_his_own_entry_at_the_end(self):
        self.assertEqual(1, p.part(self.book, [ITEM]))
        self.assertEqual(ITEM["keeps"], self.book[0]["source_assessments"][-1]["assessment_ar"])
        self.assertEqual("جميل بن دراج ثقة", self.book[2]["source_assessments"][-1]["assessment_ar"])
        self.assertEqual(2, self.book[2]["source_index"])

    def test_a_second_run_changes_nothing(self):
        p.part(self.book, [ITEM])
        after = copy.deepcopy(self.book)
        self.assertEqual(0, p.part(self.book, [ITEM]))
        self.assertEqual(after, self.book)

    def test_words_that_are_not_in_the_entry_stop_it(self):
        with self.assertRaises(SystemExit):
            p.part(self.book, [dict(ITEM, keeps="لا يوجد")])

    def test_the_list_gives_every_part_a_key_of_its_own_and_a_man(self):
        with open(os.path.join(HERE, "..", "data", "narrators", "run_on_entries.json"),
                  encoding="utf-8") as handle:
            items = json.load(handle)
        keys = [piece["source_key"] for item in items for piece in item["parts"]]
        self.assertEqual(len(keys), len(set(keys)))
        for item in items:
            for piece in item["parts"]:
                self.assertTrue(piece["same_as"], piece["source_key"])
                self.assertNotIn(piece["text"][:40], item["keeps"])


if __name__ == "__main__":
    unittest.main()
