"""Headings the first extraction cut at a bracket (khoei_headings)."""
import unittest

import khoei_headings as k


class MendedTest(unittest.TestCase):
    def test_another_reading_is_left_out_of_the_name_and_kept_beside_it(self):
        self.assertEqual(k.mended("سعد", "سعد (سعيد) بن هبة الله: قال الشيخ"),
                         ("سعد بن هبة الله", ["سعيد بن هبة الله"]))

    def test_two_readings_of_one_word(self):
        self.assertEqual(k.mended("بسر", "بسر (بشر) (بشار) بن أبي غيلان: الكوفي"),
                         ("بسر بن أبي غيلان", ["بشر بن أبي غيلان", "بشار بن أبي غيلان"]))

    def test_two_words_each_with_a_reading(self):
        self.assertEqual(k.mended("بشر", "بشر (بشير) بن عمر (عمرو) الهمداني: قال"),
                         ("بشر بن عمر الهمداني", ["بشير بن عمر الهمداني", "بشر بن عمرو الهمداني"]))

    def test_inside_a_compound_name(self):
        self.assertEqual(k.mended("محمد بن عبد", "محمد بن عبد (عبيد) الله بن علي: روى")[0],
                         "محمد بن عبد الله بن علي")

    def test_words_a_copy_adds_stay_as_printed(self):
        for cut, whole in (("الحسين بن", "الحسين بن (أبي) علي"), ("الحكم", "الحكم (بن) القتات"),
                           ("ثابت", "ثابت (الأنصاري) البناني"),
                           ("خالد", "خالد بن (خليل بن) السري")):
            found = k.mended(cut, whole + ": روى")
            if cut == "خالد":           # cut before the bracket's own «بن»: not this fault
                self.assertIsNone(found)
            else:
                self.assertEqual(found, (whole, []))

    def test_a_reading_at_the_end_leaves_the_name_as_it_was(self):
        self.assertEqual(k.mended("حفص بن عمر", "حفص بن عمر (عمرو): ابن بنان"),
                         ("حفص بن عمر", ["حفص بن عمرو"]))

    def test_an_honorific_or_a_second_nisba_is_no_reading(self):
        self.assertEqual(k.readings("العباس مولى الرضا (عليه السلام)"), ("العباس مولى الرضا", []))
        self.assertEqual(k.readings("يحيى بن أبي البلاد (السلمي)"), ("يحيى بن أبي البلاد", []))
        self.assertEqual(k.readings("عمران بن قطر (قطن)")[1], ["عمران بن قطن"])

    def test_a_whole_heading_is_not_touched(self):
        self.assertIsNone(k.mended("كرب الصيرفي", "كرب الصيرفي: روى عن"))
        self.assertIsNone(k.mended("حبش", "حبيش بن المغيرة: روى"))

    def test_the_mended_name_reaches_the_profile_and_the_person(self):
        source = {"khoei:1": {"primary_arabic_name": "سعد", "source_pages": [9], "t": "سعد (سعيد) بن هبة الله: قال"},
                  "khoei:2": {"primary_arabic_name": "سعد", "source_pages": [3], "t": "سعد: روى"}}
        found = k.mend_profiles(source, lambda p: p["t"])
        self.assertEqual(list(found), ["khoei:1"])
        person = {"source_keys": ["khoei:1", "khoei:2"], "anchor": "khoei:1",
                  "primary_arabic_name": "سعد",
                  "primary_names": [{"value": "سعد", "source_book": "khoei", "source_pages": [9]},
                                    {"value": "سعد", "source_book": "khoei", "source_pages": [3]}]}
        k.mend_person(person, found, source)
        self.assertEqual([n["value"] for n in person["primary_names"]], ["سعد بن هبة الله", "سعد"])
        self.assertEqual(person["primary_arabic_name"], "سعد بن هبة الله")
        # another copy's reading is for the name search alone: it joins no chain to him
        self.assertEqual(person["other_readings_ar"], ["سعيد بن هبة الله"])
        self.assertNotIn("arabic_aliases", person)

    def test_what_follows_the_colon_is_read_after_a_bracket(self):
        self.assertEqual(k.opening("حفص بن عمر", "حفص بن عمر (عمرو): ابن بنان"),
                         "حفص بن عمر: ابن بنان")

    def test_a_page_is_not_named_from_an_entry_that_only_points(self):
        entries = [{"source_key": "khoei:1", "heading_ar": "بشر بن أرطاة",
                    "text_ar": "بشر بن أرطاة: تقدم في بسر."},
                   {"source_key": "khoei:2", "text_ar": "بسر (بشر) بن أرطاة: القرشي: هو الذي قتل"}]
        self.assertEqual(k.naming_key("khoei:1", entries), "khoei:2")
        self.assertEqual(k.naming_key("khoei:2", entries), "khoei:2")
        self.assertEqual(k.naming_key("khoei:1", entries[:1]), "khoei:1")
        # anchored on a bare record of the pointer's name
        entries[0]["heading_ar"], entries[1]["heading_ar"] = "بشر بن أرطاة", "بسر بن أرطاة"
        self.assertEqual(k.naming_key("khoei:9", entries, "بشر بن أرطاة"), "khoei:2")
        other = [{"source_key": "khoei:3", "heading_ar": "الخليل بن إبراهيم النحوي",
                  "text_ar": "الخليل بن إبراهيم النحوي: تقدم في الخليل النحوي."},
                 {"source_key": "khoei:4", "heading_ar": "الخليل النحوي",
                  "text_ar": "الخليل النحوي: العروضي: فاضل"}]
        self.assertEqual(k.naming_key("khoei:3", other), "khoei:3")
        self.assertEqual(k.naming_key("khoei:9", entries, "بسر بن أرطاة"), "khoei:9")


if __name__ == "__main__":
    unittest.main()
