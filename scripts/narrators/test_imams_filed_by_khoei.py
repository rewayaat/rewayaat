"""imams_said.filed_by_khoei: only al-Khoei's own filing of the man himself."""
import unittest

from imams_said import filed_by_khoei as f


class Filed(unittest.TestCase):
    def test_his_three_forms(self):
        self.assertEqual(set(f("زيد مولى هبيرة: الفزاري: من أصحاب الصادق عليه السلام، ذكره البرقي.")), {6})
        self.assertEqual(set(f("سلم أبو الفضيل: الخياط: روى عنه عاصم بن حميد، من أصحاب الصادق عليه السلام، رجال الشيخ (141).")), {6})
        self.assertEqual(set(f("محمد بن زيد: عده البرقي من أصحاب الكاظم عليه السلام.")), {7})

    def test_ali_ibn_al_husayn_is_the_fourth(self):
        self.assertEqual(set(f("إسماعيل: ابن أبي كريمة، ذكره الشيخ في رجاله من أصحاب علي ابن الحسين عليهما السلام (5).")), {4})

    def test_a_second_listing(self):
        self.assertEqual(set(f("عبد الرحمان بن عبد ربه: عده الشيخ (تارة) من أصحاب علي (عليه السلام) (56)، و (أخرى) مع "
                               "توصيفه بالخزرجي في أصحاب الحسين (عليه السلام) (11).")), {1, 3})

    def test_said_of_somebody_else(self):
        self.assertEqual(f("محمد بن إسماعيل: روى عن بكر. أقول: هو أحد من يأتي من أصحاب الصادق عليه السلام."), {})
        self.assertEqual(f("عمرو: المسلمي: روى عمن سمع أبا عبد الله عليه السلام، رجال الشيخ، في باب من لم يسم من أصحاب الصادق عليه السلام (1)."), {})


if __name__ == "__main__":
    unittest.main()
