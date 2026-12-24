"""The live comparison has to see one passage filed a verse early among thousands of right ones."""
import unittest

from compare_tafsir_passages import differing


def passage(verse, text="كلام"):
    return {"tafsir_slug": "ar-amthal", "verse_keys": [verse], "text": text}


class Compare(unittest.TestCase):
    def test_the_same_passages_in_any_order_do_not_differ(self):
        self.assertEqual([], differing([passage("6:1"), passage("6:2")], [passage("6:2"), passage("6:1")]))

    def test_one_filed_a_verse_early_shows_at_both_verses(self):
        self.assertEqual(["6:102", "6:103"], differing([passage("6:103")], [passage("6:102")]))

    def test_a_changed_text_and_a_doubled_passage_differ(self):
        self.assertEqual(["6:1"], differing([passage("6:1")], [passage("6:1", "غيره")]))
        self.assertEqual(["6:1"], differing([passage("6:1")], [passage("6:1"), passage("6:1")]))


if __name__ == "__main__":
    unittest.main()
