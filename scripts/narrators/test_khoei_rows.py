"""The rows of an al-Khoei page: one man once, Imams apart, relatives not led to a namesake."""
import unittest

import khoei_relations as K

KHOEI = {"books": ["Muʿjam Rijāl al-Ḥadīth"], "books_ar": ["معجم رجال الحديث"]}


def row(name, **more):
    return {"name": name, "name_ar": name, **KHOEI, **more}


class Rows(unittest.TestCase):
    def test_son_named_twice_is_one_row(self):
        doc = {"display_ar": "والد حماد", "narrated_to": [row("ابنه حماد")], "chain_to": [row("حماد")]}
        self.assertEqual(K.one_row_each(doc), 1)
        self.assertEqual(doc["chain_to"], [])

    def test_father_by_name_and_as_his_father(self):
        doc = {"display_ar": "أحمد بن علي بن يقطين", "narrated_from": [row("أبوه")],
               "chain_from": [row("علي بن يقطين", person_id="n1"), row("علي بن مهزيار")]}
        K.one_row_each(doc)
        self.assertEqual([r["name_ar"] for r in doc["chain_from"]], ["علي بن مهزيار"])
        self.assertEqual(doc["narrated_from"][0]["person_id"], "n1")

    def test_two_men_stay_two(self):
        doc = {"display_ar": "س", "narrated_to": [row("محمد بن الحسين")], "chain_to": [row("محمد بن الحسن")]}
        self.assertEqual(K.one_row_each(doc), 0)

    def test_relative_is_not_led_to_a_namesake(self):
        docs = [{"person_id": "n9", "narrated_to": [row("ابنه علي", person_id="n2"), row("علي ابنه", person_id="n2"),
                                                    row("علي بن إدريس", person_id="n2")]}, {"person_id": "n2"}]
        self.assertEqual(K.links_corrected(docs, [])["relatives"], 2)
        self.assertEqual(docs[0]["narrated_to"][2]["person_id"], "n2")

    def test_relative_with_his_own_nasab_keeps_the_link(self):
        docs = [{"person_id": "n9", "chain_from": [row("أخيه جعفر بن عيسى بن يقطين", person_id="n2")]}]
        self.assertEqual(K.links_corrected(docs, [])["relatives"], 0)

    def test_imam_is_not_a_teacher_row(self):
        doc = {"entries": [{"text_ar": "س: روى عن أبي عبد الله عليه السلام."}], "chain_from": [row("أبي عبد الله")]}
        self.assertEqual(K.imams_apart(doc), 1)
        self.assertEqual(doc["imams_from"][0]["imam_id"], "i06")

    def test_kunya_alone_is_not_settled(self):
        doc = {"entries": [{"text_ar": "س: روى عن أبي جعفر عليه السلام."}], "chain_from": [row("أبي جعفر")]}
        K.imams_apart(doc)
        self.assertNotIn("imam_id", doc["imams_from"][0])


if __name__ == "__main__":
    unittest.main()
