"""Rows the older pages print in English only, and al-Kashshī's entries on several men."""
import copy
import unittest

import index_people as P
import khoei_relations as K

BOOKS = {"books": ["Jāmiʿ al-Ruwāt"], "books_ar": ["جامع الرواة"]}
ROWS = K._data("older_rows_fixed_2026-12-31.json")
GROUP = K._data("kashshi_group_entries_2026-12-31.json")


def english(name, **more):
    return {"name": name, "name_ar": None, **BOOKS, **more}


def arabic(name, **more):
    return {"name": name, "name_ar": name, **BOOKS, **more}


def items(page, *names):
    return [i for i in ROWS if i["page"] == page and (not names or i["name"] in names)]


def apply(pages, rows):
    return K.last_fixes(pages, rows, shown=True)


def twice(test, pages, rows):
    apply(pages, rows)
    once = copy.deepcopy(pages)
    test.assertFalse(any(apply(pages, rows).values()))
    test.assertEqual(once, pages)


class EnglishRows(unittest.TestCase):
    def test_a_name_is_shown_in_arabic_and_its_link_stays(self):
        page = {"person_id": "n1", "narrated_to": [english("Miqran", person_id="n9"), english("Another")]}
        rows = [{"page": "n1", "side": "to", "name": "Miqran", "do": "name", "name_ar": "مقرن"}]
        twice(self, [page], rows)
        self.assertEqual([("مقرن", "مقرن", "n9"), ("Another", None, None)],
                         [(r["name"], r["name_ar"], r.get("person_id")) for r in page["narrated_to"]])

    def test_the_arabic_twin_stays(self):
        twin = {"name": "Sa'd ibn Talif", "name_ar": "سعد بن طريف", **BOOKS}
        page = {"person_id": "n1", "narrated_to": [english("Sa'd ibn Talif"), dict(twin)], "chain_to": [dict(twin)]}
        twice(self, [page], [{"page": "n1", "side": "to", "name": "Sa'd ibn Talif", "do": "drop"}])
        self.assertEqual(([twin], [twin]), (page["narrated_to"], page["chain_to"]))

    def test_a_name_already_there_in_arabic_is_folded_into_its_row(self):
        page = {"person_id": "n1", "student_count": 2, "narrated_to": [english("Sahh"), english("Another")],
                "chain_to": [{**arabic("سعد بن عبد الله"), "books": ["Muʿjam"], "books_ar": ["معجم"], "person_id": "n9"}]}
        twice(self, [page], [{"page": "n1", "side": "to", "name": "Sahh", "do": "fold", "name_ar": "سعد بن عبد الله",
                               "into": "سعد بن عبد الله"}])
        self.assertEqual((["Another"], 1), ([r["name"] for r in page["narrated_to"]], page["student_count"]))
        self.assertEqual([("n9", ["معجم", "جامع الرواة"])], [(r["person_id"], r["books_ar"]) for r in page["chain_to"]])

    def test_a_row_from_the_chains_is_counted_off_the_tab(self):
        page = {"person_id": "n1", "student_count": 4, "chain_only_count": 3,
                "chain_from": [arabic("أحمد بن يوسف", person_id="n9"), arabic("أبو الحسين أحمد بن يوسف الجعفي")],
                "chain_to": [english("Harith")]}
        twice(self, [page], [{"page": "n1", "side": "from", "name": "أبو الحسين أحمد بن يوسف الجعفي", "do": "fold",
                              "name_ar": "أبو الحسين أحمد بن يوسف الجعفي", "into": "أحمد بن يوسف"}])
        self.assertEqual((["أحمد بن يوسف"], 2, 4),
                         ([r["name_ar"] for r in page["chain_from"]], page["chain_only_count"], page["student_count"]))

    def test_the_second_list_is_whole(self):
        rows = K._data("older_rows_fixed_2027-01-01.json")
        counts = {}
        for row in rows:
            counts[row["do"]] = counts.get(row["do"], 0) + 1
            self.assertTrue(row["why"], row)
            self.assertEqual(row["do"] != "drop", bool(row.get("name_ar")), row)
        self.assertEqual({"name": 38, "fold": 152, "drop": 19, "move": 3}, counts)
        self.assertEqual(len(rows), len({(r["page"], r["side"], r["name"]) for r in rows}))

    def test_the_other_side_takes_it_once(self):
        move = {"page": "n1", "side": "to", "name": "Ahmad", "do": "move", "name_ar": "أحمد بن يوسف"}
        page = {"person_id": "n1", "narrated_to": [english("Ahmad")], "chain_from": []}
        twice(self, [page], [move])
        self.assertEqual(([], ["أحمد بن يوسف"], 1),
                         (page["narrated_to"], [r["name_ar"] for r in page["chain_from"]], page["chain_only_count"]))
        there = {"person_id": "n1", "narrated_to": [english("Ahmad")], "chain_from": [arabic("أحمد بن يوسف")]}
        twice(self, [there], [move])
        self.assertEqual(([], 1), (there["narrated_to"], len(there["chain_from"])))

    def test_maabad_is_renamed_and_loses_the_link_to_mualla(self):
        linked = arabic("علي بن معبد", person_id="n000742")
        page = {"person_id": "n001040", "chain_from": [dict(linked)],
                "narrated_from": [english("Ali ibn Mu'alla", person_id="n002878", slug="ali-ibn-mualla",
                                          display_ar="علي بن معلى", display_en="Ali ibn Mu'alla")]}
        twice(self, [page], items("n001040", "Ali ibn Mu'alla"))
        self.assertEqual([], page["narrated_from"])
        self.assertEqual([linked], page["chain_from"])

    def test_the_misprinted_father(self):
        page = {"person_id": "n002720", "narrated_to": [english("Muhammad ibn al-Muthanna al-Hadrami's father"),
                                                        arabic("والد محمد بن المستنير")]}
        twice(self, [page], items("n002720"))
        self.assertEqual([arabic("والد محمد بن المثنى الحضرمي")], page["narrated_to"])

    def test_the_file(self):
        self.assertEqual({"name": 62, "fold": 35, "drop": 69, "move": 2, "unlink": 1},
                         {d: sum(i["do"] == d for i in ROWS) for d in ("name", "fold", "drop", "move", "unlink")})
        self.assertFalse(any(i.get("link") for i in ROWS))


def entry(key, heading="x", **more):
    return {"source_key": key, "book": key.split(":")[0], "heading_ar": heading, "pages": [5], "page_first": 5,
            "text_ar": heading, "grade": "not_assessed", "grade_said": None, "grade_said_ar": None,
            "grade_leaning": None, **more}


class WhatEntriesAre(unittest.TestCase):
    def test_marked_and_counted_as_they_stand(self):
        page = {"person_id": "n1", "entry_count": 3, "entries": [
            entry("kashshi:590", book_entry_index=2, book_entry_total=2), entry("khoei:2")]}
        right = {"person_id": "n2", "entry_count": 1, "entries": [entry("khoei:3", book_entry_index=1, book_entry_total=1)]}
        as_it_was = copy.deepcopy(right)
        P.say_what_entries_are([page, right, {"person_id": "n3", "moved_to": "n1", "entry_count": 4}], ["kashshi:590"])
        self.assertEqual((2, True, None), (page["entry_count"], *(e.get("several_men") for e in page["entries"])))
        self.assertEqual((1, 1), (page["entries"][0]["book_entry_index"], page["entries"][0]["book_entry_total"]))
        self.assertEqual(as_it_was, right)

    def test_every_copied_entry_is_one_on_several_men(self):
        self.assertLessEqual({i["key"] for i in GROUP}, set(K._data("kashshi_several_men_2027-01-01.json")))


class GroupEntries(unittest.TestCase):
    def pages(self):
        home = {"person_id": "n1", "entries": [entry("kashshi:405", "الأخوان", grade="thiqa", grade_said="thiqa",
                                                     grade_said_ar="ثقة", grade_leaning="for")]}
        other = {"person_id": "n2", "books": ["najashi", "khoei"], "entry_count": 3, "standing": "unknown",
                 "entries": [entry("najashi:1"), entry("kashshi:900", "مالك"), entry("khoei:2")]}
        P.mark_same_work(home["entries"])
        P.mark_same_work(other["entries"])
        return home, other

    ITEMS = [{"key": "kashshi:405", "page": "n2", "name": "مالك بن عطية"}]

    def test_the_entry_is_copied_without_its_judgement(self):
        home, other = self.pages()
        was = copy.deepcopy(home)
        P.add_group_entries([home, other], self.ITEMS)
        self.assertEqual(was, home)
        self.assertEqual(["najashi:1", "kashshi:405", "kashshi:900", "khoei:2"],
                         [e["source_key"] for e in other["entries"]])
        new = other["entries"][1]
        self.assertEqual(("الأخوان", 5, "not_assessed", None, None, None),
                         (new["heading_ar"], new["page_first"], new["grade"], new["grade_said"],
                          new["grade_said_ar"], new["grade_leaning"]))
        self.assertEqual((1, 2, ["مالك"], ["kashshi:900"]),
                         (new["book_entry_index"], new["book_entry_total"], new["same_work_other_headings"],
                          new["shares_page_with"]))
        self.assertEqual(2, other["entries"][2]["book_entry_index"])
        self.assertEqual((["najashi", "kashshi", "khoei"], 4, "unknown"),
                         (other["books"], other["entry_count"], other["standing"]))

    def test_it_is_not_added_twice_and_the_page_it_stands_on_wins(self):
        home, other = self.pages()
        P.add_group_entries([home, other], self.ITEMS)
        once = copy.deepcopy(other)
        P.add_group_entries([other, home], self.ITEMS)
        self.assertEqual(once, other)
        # a served copy, listed after its home page, is not where the entry is looked up
        item = GROUP[0]
        home = {"person_id": "n-home", "entries": [entry(item["key"])], "chain_to": [arabic("زيد")]}
        served = {"person_id": item["page"], "entries": [entry(item["key"])], "chain_to": [arabic("زيد")]}
        K.last_fixes([home, served], [{"page": item["key"], "side": "to", "name": "زيد", "do": "drop"}])
        self.assertEqual(([], 1), (home["chain_to"], len(served["chain_to"])))

    def test_the_file(self):
        self.assertEqual((94, 89, 94), (len(GROUP), len({i["page"] for i in GROUP}),
                                        len({(i["page"], i["key"]) for i in GROUP})))


if __name__ == "__main__":
    unittest.main()
