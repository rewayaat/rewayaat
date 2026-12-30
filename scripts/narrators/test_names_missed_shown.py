import unittest

import index_people as i


class Shown(unittest.TestCase):
    def rows(self, read):
        first = {"value": "حريز", "source_book": "khoei", "source_pages": [1]}
        index = {"value": "حريز", "source_book": "khoei", "source_pages": [], "key": None, "read": read}
        return i.sources_by_name([first, index], {"khoei:7"}, lambda book, pages: "khoei:7", lambda key: "روى عن زرارة")

    def test_a_name_read_in_his_index_is_not_hidden_by_an_older_misreading(self):
        row, = self.rows(True)
        self.assertEqual((False, False), (row["unsaid"], row["stated"]))


if __name__ == "__main__":
    unittest.main()
