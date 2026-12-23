"""The range check has to refuse what went live wrongly in December 2026: a passage one verse out."""
import unittest

import read_hodaalquran as r

PAGE = """<div class="col-lg-9 article card"><p>الآيات 2-3</p>
<P>%s ﴿2﴾ وهو الله في السماوات وفي الأرض ﴿3﴾</P><P>التفسير</P><P>كلام في الآية</P></div>
<div class="container-fluid footer"><p>footer</p>"""
SECOND = "هو الذي خلقكم من طين ثم قضى أجلا"
WORDS = lambda text: [w for w, _ in r.words(text)]


class RangeCheck(unittest.TestCase):
    def test_reads_the_verses_a_page_prints_and_leaves_the_footer(self):
        parts = r.paragraphs(PAGE % SECOND)
        shown, after = r.printed(parts)
        self.assertEqual([2, 3], sorted(shown))
        self.assertEqual(["التفسير", "كلام في الآية"], parts[after:])
        self.assertTrue(r.same(shown[2], WORDS(SECOND)))

    def test_a_verse_filed_one_early_is_not_the_same(self):
        shown, _ = r.printed(r.paragraphs(PAGE % SECOND))
        self.assertFalse(r.same(shown[2], WORDS("الحمد لله الذي خلق السماوات والأرض وجعل الظلمات والنور")))
        self.assertFalse(r.same(shown[3], WORDS(SECOND)))


if __name__ == "__main__":
    unittest.main()
