import unittest

import index_people as ip
import relations_join


class ImamPages(unittest.TestCase):
    def test_a_man_with_an_imams_name_keeps_his_page(self):
        self.assertIsNone(ip.imam_meant([{"source_key": "najashi:1459"}], ["i03"]))
        self.assertIsNone(ip.imam_meant([{"source_key": "khoei:29786"}], ["i01"]))

    def test_the_imams_own_listing_goes_to_him(self):
        self.assertEqual(ip.imam_meant([{"source_key": "tusi:298"}], ["i02"]), "i02")
        self.assertEqual(ip.imam_meant([{"source_key": "tusi:5162"}, {"source_key": "khoei:30466"}], []), "i08")

    def test_a_bare_kunya_goes_to_the_imam(self):
        self.assertEqual(ip.imam_meant([{"source_key": "tusi:5013"}], ["i06"]), "i06")

    def test_mentioned_in_another_mans_entry_is_not_that_man(self):
        text = "الحسن بن معاوية: تقدم في إسماعيل بن محمد بن إسماعيل، أنه سمع أصحابنا منه."
        self.assertTrue(ip.hedged(text, ip.POINTS_ACROSS.match(text).end(1)))
        text = "أحمد بن عمر: تقدم في أحمد بن عمرو الحلال."
        self.assertFalse(ip.hedged(text, ip.POINTS_ACROSS.match(text).end(1)))

    def test_a_name_an_imam_shares_names_no_narrator(self):
        later = {"person_id": "n026482", "display_ar": "الحسين بن علي"}
        self.assertIsNone(relations_join.whose({"name": "الحسين بن علي"}, relations_join.lookup([later])))

    def test_the_imams_own_listing_is_the_imam(self):
        listing = {"person_id": "n010789", "moved_to": "i08", "display_ar": "علي بن موسى الرضا"}
        tables = relations_join.lookup([listing])
        self.assertEqual(relations_join.whose({"name": "علي بن موسى الرضا"}, tables), "i08")


if __name__ == "__main__":
    unittest.main()
