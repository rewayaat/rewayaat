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

    def test_the_basmala_our_text_puts_before_a_first_verse_is_set_aside(self):
        basmala = "بسم الله الرحمن الرحيم "
        self.assertTrue(r.same(WORDS("إذا جاء نصر الله والفتح"), WORDS(basmala + "إذا جاء نصر الله والفتح")))
        self.assertFalse(r.same(WORDS(basmala + "قل أعوذ برب الناس"), WORDS(basmala + "إذا جاء نصر الله والفتح")))
        self.assertTrue(r.same(WORDS(basmala), WORDS(basmala)))

    def test_every_verse_left_out_is_named(self):
        verses = dict.fromkeys(["1:1", "1:2", "1:3", "2:1", "2:2"])
        self.assertEqual(["1:1-2", "2:2"], r.runs({"1:3", "2:1"}, verses))

    def test_a_number_left_blank_is_read_only_between_its_neighbours(self):
        shown, _ = r.printed(["والقمر ﴿2﴾ والنهار ﴿﴾ والليل ﴿4﴾"])
        self.assertEqual({2: WORDS("والقمر"), 3: WORDS("والنهار"), 4: WORDS("والليل")}, shown)
        shown, _ = r.printed(["والقمر ﴿2﴾ والنهار ﴿﴾ والليل ﴿5﴾"])
        self.assertEqual([2, 5], sorted(shown))

    def test_the_two_spellings_of_a_short_verse_are_the_same(self):
        self.assertTrue(r.same(WORDS("والليل إذا يغشاها"), WORDS("وَٱلَّيْلِ إِذَا يَغْشَىٰهَا")))
        self.assertFalse(r.same(WORDS("والنهار إذا جلاها"), WORDS("وَٱلَّيْلِ إِذَا يَغْشَىٰهَا")))

    def test_a_title_naming_other_verses_is_not_shown(self):
        self.assertEqual("الآيات 39-45", r.heading("الآيات 15-38", (15, 38), 39, 45))
        self.assertEqual("الآيات 1-8", r.heading("الآيات 1-8", (1, 8), 1, 8))

    def test_misprinted_marks_are_read_where_only_one_number_fits(self):
        read = lambda *parts: r.printed(list(parts))[0]
        self.assertEqual([32, 33, 34], sorted(read("أ ﴿32﴾ ب ﴿33 ج ﴿34﴾")))
        self.assertEqual({60: ["ب"], 61: ["ج"], 62: ["د"]}, read("ب ﴿60﴾ ج ﴿60﴾ د ﴿62﴾"))
        self.assertEqual([60, 63], sorted(read("ب ﴿60﴾ ج ﴿60﴾ د ﴿63﴾")))

    def test_a_verse_printed_as_a_number_alone_needs_the_commentary_to_quote_it(self):
        verse = WORDS("ولئن سألتهم من خلق السماوات والأرض")
        self.assertEqual([], r.printed(["﴿61﴾ الله يبسط ﴿62﴾"])[0][61])
        self.assertTrue(r.quotes("قوله تعالى: ولئن سألتهم من خلق السماوات والأرض المراد", verse))
        self.assertFalse(r.quotes("قوله تعالى: ولئن سألتهم من نزل من السماء ماء", verse))

    def test_a_page_published_twice_is_kept_once_under_its_right_title(self):
        page = lambda differs: {"verse_keys": ["50:39"], "text": "بيان", "_title_differs": differs}
        self.assertEqual([page(False)], r.once([page(True), page(False)]))

    def test_the_site_misspells_the_title(self):
        self.assertEqual((258, 260), r.title_range("الأيات 258 - 260"))
        self.assertEqual((284, 284), r.title_range("الأية 284"))

    def test_a_page_that_turns_into_another_passage_is_cut_there(self):
        last, foreign = r.SPLICED["12907"]
        shown, text = r.cut("12907", {45: [], 46: [], 47: []}, "في التوراة\n\n" + foreign + " إلى آخره")
        self.assertEqual(([45, 46], "في التوراة"), (sorted(shown), text))
        self.assertRaises(ValueError, r.cut, "12907", {45: []}, "نص آخر")

    def test_a_block_is_placed_by_its_words_and_not_by_the_title(self):
        verses = {"6:1": WORDS("بسم الله الرحمن الرحيم الحمد لله الذي خلق السماوات والأرض"),
                  "6:2": WORDS("هو الذي خلقكم من طين ثم قضى أجلا"), "6:3": WORDS("وهو الله في السماوات وفي الأرض"),
                  "6:4": WORDS("وما تأتيهم من آية من آيات ربهم")}
        self.assertEqual(((2, 3), None), r.placed(verses["6:2"] + verses["6:3"], 6, verses, (1, 2)))
        self.assertEqual(((1, 1), None), r.placed(verses["6:1"][4:], 6, verses, (1, 1)))
        self.assertIsNone(r.placed(WORDS("كلام ليس من هذه السورة في شيء"), 6, verses, (1, 1))[0])

    def test_verses_that_read_alike_need_the_title(self):
        verses = {"26:1": WORDS("كذبت ثمود المرسلين"), "26:2": WORDS("إني لكم رسول أمين"),
                  "26:3": WORDS("فاتقوا الله وأطيعون"), "26:4": WORDS("إني لكم رسول أمين")}
        self.assertEqual((4, 4), r.placed(verses["26:2"], 26, verses, (4, 4))[0])
        self.assertIsNone(r.placed(verses["26:2"], 26, verses, (3, 3))[0])


if __name__ == "__main__":
    unittest.main()
