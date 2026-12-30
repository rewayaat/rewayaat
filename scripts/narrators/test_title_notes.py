#!/usr/bin/env python3
"""Tests for title_notes: what may tell apart two men who share a name, and what may not."""
import unittest

import title_notes

LEARNED = {"محمد": "Muhammad", "يحيى": "Yahya", "بن": "ibn", "سالم": "Salim", "أبو": "Abu",
           "الكوفي": "al-Kufi", "إسماعيل": "Isma'il"}


def man(pid, text, name="محمد بن يحيى", english="Muhammad ibn Yahya", imams=(), **more):
    return {"person_id": pid, "display_ar": name, "display_en": english,
            "imam_ordinals": list(imams), "life": {}, "kind": "narrator",
            "entries": [{"source_key": f"tusi:{pid}", "book": "tusi", "text_ar": text,
                         "is_printed_entry": True}], **more}


def listed(value, pid):
    return [{"value": value, "source_key": f"tusi:{pid}"}]


HADI = "أصحاب أبي الحسن الثالث علي بن محمد عليهما السلام"
RIDA = "أصحاب أبي الحسن الثاني علي بن موسى الرضا عليهما السلام"


def notes(*documents):
    return title_notes.compute(documents, LEARNED)


def said(found, pid, language="en"):
    return found.get(pid, {}).get(language, {}).get("note")


class TitleNotes(unittest.TestCase):

    def test_identical_names_told_apart_by_their_imams(self):
        found = notes(man("1", "محمد بن يحيى.", imams=[10], generations=listed(HADI, "1")),
                      man("2", "محمد بن يحيى.", imams=[8], generations=listed(RIDA, "2")))
        self.assertEqual(said(found, "1"), "listed among the companions of al-Hadi")
        self.assertEqual(said(found, "1", "ar"), "من أصحاب الهادي")
        self.assertEqual(said(found, "2"), "listed among the companions of al-Rida")
        self.assertEqual(found["2"]["ar"]["source_key"], "tusi:2")

    def test_an_imam_no_book_lists_him_under_is_not_used(self):
        found = notes(man("1", "محمد بن يحيى.", imams=[10]), man("2", "محمد بن يحيى."))
        self.assertEqual(found, {})

    def test_cross_reference_is_not_read_as_lineage(self):
        found = notes(man("1", "محمد بن يحيى = محمد بن يحيى بن سالم."),
                      man("2", "محمد بن يحيى: تقدم في محمد بن يحيى بن إسماعيل."),
                      man("3", "محمد بن يحيى، ذكره في ترجمة سالم بن إسماعيل."))
        self.assertEqual(found, {})

    def test_lineage_in_his_own_entry_is(self):
        found = notes(man("1", "محمد بن يحيى بن سالم، روى عن أبيه."),
                      man("2", "محمد بن يحيى."))
        self.assertEqual(said(found, "1"), "ibn Salim")
        self.assertEqual(said(found, "1", "ar"), "بن سالم")
        self.assertIsNone(said(found, "2"))

    def test_a_man_with_nothing_gets_none(self):
        found = notes(man("1", "محمد بن يحيى الكوفي."), man("2", "محمد بن يحيى."))
        self.assertEqual(said(found, "1"), "al-Kufi")
        self.assertNotIn("2", found)

    def test_what_is_true_of_both_is_rejected(self):
        found = notes(man("1", "محمد بن يحيى الكوفي.", imams=[10], generations=listed(HADI, "1")),
                      man("2", "محمد بن يحيى، كوفي.", imams=[10], generations=listed(HADI, "2")))
        self.assertEqual(found, {})

    def test_an_imams_ambiguous_kunya_is_not_a_teacher(self):
        row = {"name_ar": "أبي جعفر", "person_id": "n9", "display_en": "Abu Ja'far",
               "kind": "person"}
        found = notes(man("1", "محمد بن يحيى: روى عن أبي جعفر.", narrated_from=[row]),
                      man("2", "محمد بن يحيى."))
        self.assertEqual(found, {})

    def test_a_teacher_his_entry_names(self):
        row = {"name_ar": "سالم بن إسماعيل", "person_id": "n9",
               "display_en": "Salim ibn Isma'il", "kind": "person"}
        found = notes(man("1", "محمد بن يحيى: روى عن سالم بن إسماعيل.", narrated_from=[row]),
                      man("2", "محمد بن يحيى."))
        self.assertEqual(said(found, "1"), "narrates from Salim ibn Isma'il")
        self.assertEqual(said(found, "1", "ar"), "عن سالم بن إسماعيل")

    def test_apply_writes_the_two_fields_and_clears_old_ones(self):
        documents = [man("1", "محمد بن يحيى الكوفي."),
                     man("2", "محمد بن يحيى.", title_note_en="stale")]
        title_notes.apply(documents, LEARNED)
        self.assertEqual(documents[0]["title_note_ar"], "الكوفي")
        self.assertNotIn("title_note_en", documents[1])


if __name__ == "__main__":
    unittest.main()
