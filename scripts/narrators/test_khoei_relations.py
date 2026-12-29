"""khoei_relations: whom al-Khoei's own sentence says a man narrated from and to."""
import unittest

import khoei_relations as k


class Relations(unittest.TestCase):
    def read(self, text):
        return k.read(text)[:2]

    def test_one_of_each_and_the_chain_above_is_not_his(self):
        self.assertEqual(self.read("عمر: روى عن خالد القلانسي، عن أبي عبد الله عليه السلام، وروى عنه "
                                   "عمرو بن عثمان الخزاز. الكافي: الجزء 2، باب الحلم 55، الحديث 9."),
                         (["خالد القلانسي"], ["عمرو بن عثمان الخزاز"]))

    def test_a_list(self):
        self.assertEqual(self.read("علي بن سعيد: فقد روى عن أبي عبد الله عليه السلام، وعن بكير بن أعين "
                                   "وزرارة، وسليمان الجعفري. وروى عنه سهل بن زياد، وهارون بن مسلم."),
                         (["أبو عبد الله عليه السلام", "بكير بن أعين", "زرارة", "سليمان الجعفري"],
                          ["سهل بن زياد", "هارون بن مسلم"]))

    def test_two_imams(self):
        self.assertEqual(self.read("زيد: روى عن أبي جعفر وأبي عبد الله عليهما السلام.")[0],
                         ["أبو جعفر عليه السلام", "أبو عبد الله عليه السلام"])

    def test_a_waw_of_the_name(self):
        self.assertEqual(self.read("زيد: روى عن معاوية بن وهب، وروى عنه أحمد بن وهيب.")[0], ["معاوية بن وهب"])

    def test_nobody_named(self):
        self.assertEqual(self.read("زيد: روى عن رجل، وروى عنه أبيه."), ([], []))
        self.assertEqual(self.read("زيد: روى عنه ابنه محمد.")[1], ["ابنه محمد"])

    def test_his_discussion_and_differing_copies(self):
        self.assertEqual(self.read("زيد: روى عن بكر. أقول: روى عن خالد بن سعيد."), (["بكر"], []))
        self.assertEqual(self.read("زيد: روى عن علي بن سعد، وفي الوافي عمر بدل علي بن سعد."), ([], []))

    def test_a_quotation_about_another_man(self):
        self.assertEqual(self.read('محمد بن سنان: قال الشيخ: " محمد بن زياد، كوفي، روى عنه محمد بن سنان ".'),
                         ([], []))

    def test_no_comma_and_a_bracketed_blessing(self):
        self.assertEqual(self.read("زيد: روى عن أبي عبد الله (عليه السلام) وروى عنه أبان بن عثمان. الكافي."),
                         (["أبو عبد الله عليه السلام"], ["أبان بن عثمان"]))

    def test_shared_headings_are_left_and_the_index_is_kept_apart(self):
        self.assertEqual(k.statements("khoei:1", {}, "أحمد: مشترك بين جماعة. روى عن بكر."), ([], []))
        rows = k.statements("khoei:1", {}, "زيد: روى عن بكر، وروى عنه علي. وقع بهذا العنوان في إسناد عدة. روى عن خالد.")[0]
        self.assertEqual([(r["value"], r["key"]) for r in rows], [("بكر", "khoei:1"), ("خالد", None)])

    def test_a_servant_of_an_imam_is_not_the_imam(self):
        self.assertEqual(self.read("زيد: روى عن دلهاث مولى الرضا عليه السلام، وروى عنه أبيه علي بن يقطين."),
                         (["دلهاث"], ["علي بن يقطين"]))

    def test_brothers_named_with_their_father_once(self):
        self.assertEqual(self.read("زيد: روى عن الحسين والحسن ابني سعيد، وروى عنه بكر.")[0], [])
        self.assertEqual(self.read("زيد: روى عن بكر، والحسين، والحسن ابني سعيد.")[0], ["بكر"])

    def test_what_his_entry_does_not_bear_out(self):
        text = ["محمد بن الحسين: روى عمن حدثه، عن ربعي بن عبد الله، وروى عنه الحسين بن سعيد. الكافي."]
        self.assertFalse(k.bears_out("الحسين بن سعيد", "from", text))
        self.assertTrue(k.bears_out("الحسين بن سعيد", "to", text))
        text = ["زيد: روى عن أبيه، عن ربعي بن عبد الله، وروى عنه بكر. وروى عن علي بن سعد، وروى عنه خالد."]
        self.assertFalse(k.bears_out("ربعي بن عبد الله", "from", text))
        self.assertTrue(k.bears_out("علي بن سعد", "from", text))

    def test_the_pupils_printed_as_teachers(self):
        self.assertEqual(self.read("عنبسة: روى عن أبي حمزة، وجابر. وروى عن ابن سنان، وابن محبوب."),
                         (["أبو حمزة", "جابر"], []))

    def test_a_link_out_of_time_is_taken_off(self):
        docs = [{"person_id": "a", "entries": [{"book": "khoei"}], "imam_ordinals": [4],
                 "narrated_from": [{"name": "معاوية بن عمار", "person_id": "b"}]},
                {"person_id": "b", "entries": [{"book": "tusi"}], "imam_ordinals": [6]}]
        self.assertEqual(k.unlink_out_of_time(docs), 1)
        self.assertNotIn("person_id", docs[0]["narrated_from"][0])

    def test_a_man_listed_twice_is_one_row(self):
        doc = {"person_id": "a", "entries": [{"book": "khoei", "text_ar": "زيد: روى عن عمارة بن زيد، وروى عنه بكر بن علي."}],
               "narrated_from": [{"name": "عمارة بن زيد", "name_ar": "عمارة بن زيد", "books": ["M"], "books_ar": ["م"]}],
               "chain_from": [{"name": "Imara ibn Zayd", "name_ar": "عمارة ابن زيد", "books": ["T"], "books_ar": ["ت"],
                               "person_id": "p", "narrations": 2},
                              {"name": "بكر بن علي", "name_ar": "بكر بن علي", "books": ["T"], "books_ar": ["ت"]},
                              {"name": "خالد", "name_ar": "خالد", "books": [], "books_ar": [], "person_id": "q"}]}
        k.finish([doc])
        self.assertEqual([r["name"] for r in doc["chain_from"]], ["خالد"])
        self.assertEqual((doc["narrated_from"][0]["books"], doc["narrated_from"][0]["person_id"]), (["M", "T"], "p"))

    def test_two_pages_are_two_men(self):
        self.assertFalse(k._same_row({"name": "محمد بن علي", "person_id": "a"}, {"name": "محمد بن علي", "person_id": "b"}))

    def test_a_shared_name_is_said_to_be_shared(self):
        doc = {"display_ar": "معمر", "blurb": "", "entries": [{"book": "khoei", "text_ar":
               "معمر: روى عن أبيه. أقول: معمر هذا مشترك بين جماعة، والتمييز إنما بالراوي والمروي عنه."}]}
        self.assertTrue(k.say_shared(doc))
        self.assertIn("told apart by", doc["blurb"])
        self.assertFalse(k.say_shared({"display_ar": "زيد", "entries": [{"book": "khoei", "text_ar": "زيد: ثقة."}]}))


if __name__ == "__main__":
    unittest.main()
