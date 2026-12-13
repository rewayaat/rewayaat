"""The heading pass: read corrections, the books' usual spelling, and the rows that follow."""
import unittest
from collections import Counter

import heading_fixes


def doc(pid, ar, en="", **more):
    return {"person_id": pid, "display_ar": ar, "display_en": en, "slug": en.lower(),
            "entries": [{"heading_ar": ar}], "names_ar": [ar], "search_ar": [ar], **more}


class TidyTest(unittest.TestCase):
    TOKENS = Counter({"علي": 500, "على": 3, "أبي": 200, "أبى": 2, "موسى": 300, "موسي": 1,
                      "الأسدي": 60, "الاسدي": 4, "محمد": 900})

    def test_spelling_the_books_mostly_use(self):
        self.assertEqual(heading_fixes.tidy("على بن أبى حمزة الاسدي", self.TOKENS),
                         "علي بن أبي حمزة الأسدي")

    def test_a_spelling_the_books_keep_is_kept(self):
        # «موسى» is how the headings write it; nothing turns it into «موسي».
        self.assertEqual(heading_fixes.tidy("موسى بن جعفر", self.TOKENS), "موسى بن جعفر")

    def test_diacritics_are_dropped(self):
        self.assertEqual(heading_fixes.tidy("محمّد", self.TOKENS), "محمد")

    def test_a_rare_spelling_alone_is_not_enough(self):
        tokens = Counter({"السرى": 5, "السري": 30})
        self.assertEqual(heading_fixes.tidy("عيسى بن السرى", tokens), "عيسى بن السرى")


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self._load = heading_fixes._load
        heading_fixes._load = lambda: {"n1": [{"person": "n1", "from": "أحمتد", "to": "أحمد",
                                               "en": "Muhammad ibn Ahmad"}]}

    def tearDown(self):
        heading_fixes._load = self._load

    def test_the_page_its_rows_elsewhere_and_its_slug_follow(self):
        man = doc("n1", "محمد بن أحمتد", "Muhammad ibn Ahmtad",
                  blurb="Muhammad ibn Ahmtad was from Kufa.", blurb_ar="محمد بن أحمتد من الكوفة.",
                  also_named={"names": [{"ar": "محمد بن أحمتد", "en": "Muhammad ibn Ahmtad"},
                                        {"ar": "محمد بن أحمد", "en": "Muhammad ibn Ahmad"},
                                        {"ar": "حمدان", "en": "Hamdan"}]})
        other = doc("n2", "سهل بن زياد", "Sahl ibn Ziyad",
                    students=[{"person_id": "n1", "display_ar": "محمد بن أحمتد",
                               "display_en": "Muhammad ibn Ahmtad", "slug": "muhammad-ibn-ahmtad"}])
        counts = heading_fixes.apply([man, other], lambda s: s.lower().replace(" ", "-"))
        self.assertEqual(man["display_ar"], "محمد بن أحمد")
        self.assertEqual(man["entries"][0]["heading_ar"], "محمد بن أحمد")
        self.assertEqual(man["blurb_ar"], "محمد بن أحمد من الكوفة.")
        self.assertEqual(man["blurb"], "Muhammad ibn Ahmad was from Kufa.")
        self.assertEqual(man["slug"], "muhammad-ibn-ahmad")
        self.assertEqual(man["names_ar"], ["محمد بن أحمد"])
        self.assertEqual(man["also_named"]["names"],
                         [{"ar": "محمد بن أحمد", "en": "Muhammad ibn Ahmad"},
                          {"ar": "حمدان", "en": "Hamdan"}])
        self.assertIn("محمد بن أحمتد", man["search_ar"])    # the printed form still finds him
        self.assertIn("محمد بن أحمد", man["search_ar"])
        row = other["students"][0]
        self.assertEqual((row["display_ar"], row["display_en"], row["slug"]),
                         ("محمد بن أحمد", "Muhammad ibn Ahmad", "muhammad-ibn-ahmad"))
        self.assertEqual(counts["headings corrected, read one by one"], 1)


if __name__ == "__main__":
    unittest.main()
