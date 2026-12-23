"""Passages proved on their own page join the file only where the commentary has a gap."""
import unittest

import build_tafsir_passages as b


def passage(slug, *verses):
    return {"tafsir_slug": slug, "verse_keys": list(verses)}


class Proved(unittest.TestCase):
    def test_only_what_reaches_a_verse_not_held_is_added(self):
        kept = [passage("ar-amthal", "6:1", "6:2"), passage("al-mizan", "6:3")]
        gap, partly, repeat = (passage("ar-amthal", "6:3"), passage("ar-amthal", "6:2", "6:3"),
                               passage("ar-amthal", "6:1", "6:2"))
        self.assertEqual([gap, partly], b.unheld([gap, partly, repeat], kept))

    def test_a_verse_starts_at_its_paragraph(self):
        text = "أ" * 1500 + "\n\n" + "ب" * 100
        self.assertEqual({"3": 1502}, b.verse_starts(text, {2: 10, 3: 1550}))


if __name__ == "__main__":
    unittest.main()
