import unittest

import book_routes as R
import relations_check as rc

SHUJAI = ("الحسن بن الطيب بن حمزة الشجاعي له كتاب ذوات الاجنحة أخبرنا محمد بن محمد عن أبي الحسن بن داود "
          "قال: حدثنا الحسين بن علان قال: حدثنا العاصمي عنه بهذا الكتاب.")
HIM = ["الحسن بن الطيب بن حمزة الشجاعي"]


class Distance(unittest.TestCase):
    def test_the_last_name_took_it_from_him_and_the_first_did_not(self):
        self.assertEqual(R.distance(SHUJAI, "العاصمي", HIM), 0)
        self.assertEqual(R.distance(SHUJAI, "محمد بن محمد", HIM), 3)
        self.assertIsNone(R.distance(SHUJAI, "حماد بن عيسى", HIM))

    def test_a_route_that_ends_on_his_name(self):
        text = "أخبرنا الحسين قال: حدثنا حميد قال: حدثنا محمد بن خالد الطيالسي قال: حدثنا أبو العباس رزيق بن الزبير بكتابه."
        own = ["رزيق بن الزبير الخلقاني"]
        self.assertEqual(R.distance(text, "محمد بن خالد الطيالسي", own), 0)
        self.assertEqual(R.distance(text, "حميد", own), 1)

    def test_his_son_from_his_father(self):
        text = "أخبرنا أحمد، عن علي بن عقبة، عن أبيه عقبة بن خالد بالكتاب."
        self.assertEqual(R.distance(text, "علي بن عقبة", ["عقبة بن خالد الأسدي"]), 0)

    def test_said_outright(self):
        self.assertEqual(R.distance("له كتاب يرويه عدة منهم بكر بن جناح، أخبرنا ابن شاذان قال: حدثنا فلان عنه.",
                                    "بكر بن جناح", ["شعيب بن أعين"]), 0)


class Takers(unittest.TestCase):
    def test_who_took_it(self):
        self.assertEqual(R.takers(SHUJAI, HIM), ["العاصمي"])

    def test_two_who_took_it_together(self):
        text = "له كتاب، أخبرنا به ابن أبي جيد، عن الصفار، عن ابن أبي عمير وصفوان جميعا، عنه."
        self.assertEqual(R.takers(text, ["خلاد بن خالد المقري"]), ["ابن أبي عمير", "صفوان"])

    def test_his_father_is_named_by_the_son(self):
        text = "له كتاب، أخبرنا به جماعة، عن ابن بطة، عن أحمد بن أبي عبد الله، عن أبيه، عنه."
        self.assertEqual(R.takers(text, ["حديد بن حكيم"]), ["والد أحمد بن أبي عبد الله"])


class Pages(unittest.TestCase):
    def test_the_page(self):
        doc = {"person_id": "n1", "display_ar": HIM[0], "entries": [{"source_key": "najashi:106", "text_ar": SHUJAI}],
               "narrated_to": [{"name_ar": "محمد بن محمد", "books_ar": ["رجال النجاشي"]}]}
        R.read_routes([doc])
        self.assertEqual([r["name_ar"] for r in doc["narrated_to"]], [])     # one word nobody else bears is not added
        doc["entries"][0]["text_ar"] = SHUJAI.replace("العاصمي", "أحمد بن محمد العاصمي")
        R.read_routes([doc])
        self.assertEqual([r["name_ar"] for r in doc["narrated_to"]], ["أحمد بن محمد العاصمي"])


class OneManOfAChapter(unittest.TestCase):
    def test_a_heading_over_three_men(self):
        self.assertEqual(rc._his_alone("صفوان بن يحيى بياع السابري ومحمد بن سنان وزكريا ابن آدم"), "صفوان بن يحيى بياع السابري")
        self.assertEqual(rc._his_alone("معاوية بن وهب بن فلان"), "معاوية بن وهب بن فلان")


if __name__ == "__main__":
    unittest.main()
