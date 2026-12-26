"""Words that are no man's name, and praise printed in the book's own words."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grade_evidence import own_words, passage_grade, shown  # noqa: E402
from nameless_en import drop, his_name  # noqa: E402


def test_a_word_for_him_is_not_his_name():
    for value in ("his father", "His father", "My father", "The biographee", "The person in question",
                  "their mawla", "Our Shaykh and our Teacher", "He", "The man", "Ahmad his son"):
        assert his_name(value) is None, value


def test_the_name_beside_it_is_kept():
    assert his_name("His father Kalib al-Saydawi") == "Kalib al-Saydawi"
    assert his_name("His son Muhammad ibn Thabit") == "Muhammad ibn Thabit"
    for value in ("The Judge", "Ibn Baqqah", "Hisham the son of al-Hakam", "A'yan", "Hermes"):
        assert his_name(value) == value


def test_dropped_from_the_searched_forms_too():
    doc = {"names_en": ["Hammad ibn Zayd", "his father"], "normalized_en": ["hammad ibn zayd", "his father"]}
    assert drop(doc) == 1
    assert doc == {"names_en": ["Hammad ibn Zayd"], "normalized_en": ["hammad ibn zayd"]}
    assert drop(doc) == 0


def test_praise_in_the_books_words():
    assert own_words("thiqa", "منبه بن عبد الله أبو الجوزاء التميمي، صحيح الحديث، له كتاب")[0] == "صحيح الحديث"
    assert own_words("thiqa", "أبو ذر الغفاري، أحد الأركان الأربعة، له خطبة")[0] == "أحد الأركان الأربعة"
    assert own_words("thiqa", "كوفي ثقة صحيح الحديث") is None


def test_the_caliph_and_the_verb_grade_no_one():
    assert not shown("thiqa", "وروي أنه حبسه المأمون حتى ولاه قضاء بعض البلاد")
    assert not shown("thiqa", "فامتنع من أخذه وثبت على الحق")
    assert passage_grade("حبسه المأمون", "najashi") is None
    assert shown("thiqa", "شيخ مأمون") and shown("thiqa", "ثقة ثبت علي بن الحسن")
