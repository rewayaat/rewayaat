import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from english_follows_arabic import settle  # noqa: E402


def ar(p, t, s):
    return {"p": p, "t": t, "s": s, "e": s + len(t), "g": "slug-" + p}


def en(p, t, s):
    return {"p": p, "t": t, "s": s, "e": s + len(t), "g": "old-" + p}


HAMMAD = {"chain_links": [ar("n912", "ابن أبي عمير", 0), ar("n395", "حماد", 20), ar("n637", "الحلبي", 30)],
          "chain_links_en": [en("n912", "Ibn Abi Umayr", 0), en("n394", "Hammad", 20), en("n637", "al-Halabi", 40)]}


class EnglishFollowsArabic(unittest.TestCase):
    def test_moved_to_the_man_the_arabic_names(self):
        links, did = settle(HAMMAD)
        self.assertEqual([l["p"] for l in links], ["n912", "n395", "n637"])
        self.assertEqual((links[1]["g"], links[1]["s"]), ("slug-n395", 20))
        self.assertEqual(did, [(20, "Hammad", "n394", "n395")])

    def test_a_narrator_the_arabic_leaves_unlinked_is_no_imam(self):
        links, did = settle({
            "chain_links": [ar("n492", "سعد", 0), ar("n743", "علي بن حديد", 20)],
            "chain_people": [{"p": "", "t": "أبي جعفر", "s": 8, "e": 16}],
            "chain_links_en": [en("n492", "Sa'd", 0), en("i09", "Abu Ja'far", 10), en("n743", "Ali ibn Hadid", 30)]})
        self.assertEqual([l["p"] for l in links], ["n492", "n743"])
        self.assertIsNone(did[0][3])

    def test_agreeing_links_and_offered_candidates_stay(self):
        source = {"chain_links": [ar("n1", "زرارة", 0)], "chain_people": [{"p": "", "c": [{"p": "n2"}]}],
                  "chain_links_en": [en("n1", "Zurara", 0), en("n2", "Sa'd", 9)]}
        self.assertEqual(settle(source), (source["chain_links_en"], []))

    def test_what_was_read_goes_before_the_rule(self):
        key = (20, "n394")
        self.assertEqual(settle(HAMMAD, {key: None})[1], [])
        self.assertEqual(settle(HAMMAD, {key: "n637"})[1][0][3], "n637")


if __name__ == "__main__":
    unittest.main()
