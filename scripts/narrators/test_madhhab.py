"""python3 -m pytest scripts/narrators/test_madhhab.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import madhhab  # noqa: E402
import isnad_neighbours  # noqa: E402


def sects(*texts, book="tusi"):
    return [m["sect"] for m in madhhab.read([{"book": book, "text_ar": t} for t in texts])]


def test_a_bare_label_is_his():
    assert sects("سماعة بن مهران، له كتاب، روى عن أبي عبد الله عليه السلام، واقفي.") == ["waqifi"]
    assert sects("عبد الله بن بكير، فطحي المذهب، إلا أنه ثقة") == ["fathi"]
    assert sects("طلحة بن زيد، له كتاب، وهو عامي المذهب") == ["ammi"]


def test_a_group_phrase_about_someone_else_is_not():
    assert sects("قال لي رجل أحسبه من الواقفة: ما فعل أخوك") == []
    assert sects("دخول رجلين من الزيدية على أبي عبد الله") == []
    assert sects("وكان شيخ الواقفة ووجهها") == ["waqifi"]


def test_a_negation_and_another_mans_nisba_are_not():
    assert sects("وليس بواقفي") == []
    assert sects("عن علي بن أبي حمزة الواقفي") == []


def test_khoei_is_read_only_at_his_opening():
    long = "محمد بن أبي عمير: ثقة جليل. " + "روى عن فلان. " * 60 + "واقفي."
    assert sects(long, book="khoei") == []


def test_the_quote_is_kept():
    [found] = madhhab.read([{"book": "tusi", "book_title": "Rijāl al-Ṭūsī",
                             "text_ar": "عثمان بن عيسى الرواسي، واقفي، له كتاب."}])
    assert "واقفي" in found["books"][0]["quote_ar"]


def test_a_chain_opened_by_the_compilers_shaykh():
    assert isnad_neighbours.opens_the_chain("1 - حَدَّثَنَا ")
    assert isnad_neighbours.opens_the_chain("")
    assert isnad_neighbours.opens_the_chain("حدثنی")
    assert not isnad_neighbours.opens_the_chain("عدة من أصحابنا عن")
    assert not isnad_neighbours.opens_the_chain("و بهذا الإسناد عن")
