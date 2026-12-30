"""A grade goes with the entry that gives the man's standing, not with the list of his chains."""
from index_people import normalize_arabic, rijal_entry

TEXT = {"khoei:1": "درست: وقع بهذا العنوان في أسناد عدة من الروايات",
        "khoei:2": "درست بن أبي منصور: قال النّجاشي: روى عن أبي عبد الله",
        "khoei:3": "درست الواسطي: من أصحاب الكاظم، رجال الشيخ (3)"}


def words(key):
    return normalize_arabic(TEXT[key])


def test_the_entry_quoting_the_older_books_is_the_one():
    assert rijal_entry("khoei", ["khoei:1", "khoei:2"], words) == "khoei:2"


def test_two_such_entries_name_neither():
    assert rijal_entry("khoei", list(TEXT), words) is None


def test_a_list_of_chains_is_no_verdict():
    assert rijal_entry("khoei", ["khoei:1"], words) is None
