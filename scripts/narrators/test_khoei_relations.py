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
        rows = k.statements("khoei:1", {}, "زيد: روى عن بكر. وقع بهذا العنوان في إسناد عدة. روى عن خالد.")[0]
        self.assertEqual([(r["value"], r["key"]) for r in rows], [("بكر", "khoei:1"), ("خالد", None)])

    def test_a_servant_of_an_imam_is_not_the_imam(self):
        self.assertEqual(self.read("زيد: روى عن دلهاث مولى الرضا عليه السلام، وروى عنه أبيه علي بن يقطين."),
                         (["دلهاث"], ["علي بن يقطين"]))

    def test_brothers_named_with_their_father_once(self):
        self.assertEqual(self.read("زيد: روى عن الحسين والحسن ابني سعيد، وروى عنه بكر.")[0], [])
        self.assertEqual(self.read("زيد: روى عن بكر، والحسين، والحسن ابني سعيد.")[0], ["بكر"])


if __name__ == "__main__":
    unittest.main()
