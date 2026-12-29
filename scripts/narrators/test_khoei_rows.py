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

    def test_father_stands_in_the_entry_as_abihi(self):
        rows = [{**row("أبوه"), "stated": True}]
        held = lambda name, text: "absent"
        for text in ("بدر: روى عن أبيه، وروى عنه سعد.", "أخوا علي: رويا عن أبيهما، وروى عنهما علي."):
            self.assertEqual(len(K.tested(rows, "from", [text], held, *KHOEI["books"], *KHOEI["books_ar"])), 1)
        self.assertEqual(K.tested(rows, "from", ["بدر: روى عن سعد."], held, *KHOEI["books"], *KHOEI["books_ar"]), [])

    def test_two_brothers_under_one_heading(self):
        self.assertEqual(K.read("أخوا علي بن الحسن: رويا عن أبيهما، وروى عنهما علي بن الحسن أخوهما. التهذيب")[:2],
                         (["أبوه"], ["علي بن الحسن"]))

    def test_a_stated_name_is_added_once(self):
        docs = [{"person_id": "n1", "chain_from": []}]
        item = {"page": "n1", "side": "from", "name": "محمد بن علي", "his": "محمد بن علي", "do": "add"}
        K.rows_corrected(docs, [item])
        K.rows_corrected(docs, [item])
        self.assertEqual([r["name"] for r in docs[0]["chain_from"]], ["محمد بن علي"])

    def test_a_son_his_lineage_proves_keeps_his_page(self):
        docs = [{"person_id": "n1", "display_ar": "زرارة بن أعين", "narrated_to": [row("عبيد ابنه", person_id="n2"),
                                                                                    row("علي ابنه", person_id="n3")]},
                {"person_id": "n2", "display_ar": "عبيد بن زرارة بن أعين الشيباني"},
                {"person_id": "n3", "display_ar": "علي بن إدريس"}]
        K.links_corrected(docs, [])
        self.assertEqual([r.get("person_id") for r in docs[0]["narrated_to"]], ["n2", None])

    def test_one_man_twice_is_one_row(self):
        doc = {"narrated_to": [row("سعد", person_id="n1", narration_ids=["a"], narrations=1)],
               "chain_to": [row("سعد بن عبد الله", person_id="n1", narration_ids=["a", "b"], narrations=2), row("سعد")]}
        self.assertEqual(K.same_man_once(doc, False), 0)
        self.assertEqual(K.same_man_once(doc, True), 1)
        self.assertEqual((doc["narrated_to"][0]["narrations"], len(doc["chain_to"])), (2, 1))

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
