"""Titles read against the entry: the right name in both languages, only while the title is the one read."""
import unittest

import index_people as I


class Titles(unittest.TestCase):
    def setUp(self):
        self.before = I.TITLES_PUT_RIGHT
        I.TITLES_PUT_RIGHT = {
            "tusi:1": {"was": "عثمان بن حامد", "en": "Uthman ibn Hamid", "not": "Uthman bin Hammad"},
            "tusi:2": {"was": "ميسر وعبد الله بن عجلان", "ar": "ميسر بن عبد العزيز", "not": "Maysir"}}

    def tearDown(self):
        I.TITLES_PUT_RIGHT = self.before

    def test_wrong_english_goes_from_title_and_aliases(self):
        self.assertEqual(("عثمان بن حامد", "Uthman ibn Hamid", ["Uthman al-Wajini"]), I.title_put_right(
            ["tusi:1", "khoei:9"], "عثمان بن حامد", "Uthman bin Hammad", ["Uthman bin Hammad", "Uthman al-Wajini"]))

    def test_arabic_alone_keeps_a_right_english(self):
        self.assertEqual(("ميسر بن عبد العزيز", "Maysir", ["Maysir"]), I.title_put_right(
            ["tusi:2"], "ميسر وعبد الله بن عجلان", "Maysir", ["Maysir"]))

    def test_a_title_that_has_changed_since_is_left(self):
        self.assertEqual(("عثمان بن حماد", "Uthman bin Hammad", []), I.title_put_right(
            ["tusi:1"], "عثمان بن حماد", "Uthman bin Hammad", []))


if __name__ == "__main__":
    unittest.main()
