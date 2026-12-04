"""Which Imam rows leave a man's human lists, which move to the Imams, and which stay."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import index_people as ip  # noqa: E402

SADIQ_KAZIM = {6, 7}


def row(name, name_ar=None, stated=False, kind="person"):
    return {"name": name, "name_ar": name_ar, "kind": kind, "books": ["Muʿjam"],
            "books_ar": [], "stated": stated, "unsaid": False}


def settled(rows, imams=SADIQ_KAZIM, teachers=True):
    return [(r["name"], r.get("imam_id")) for r in ip.settle_imams(rows, imams, teachers)]


def test_a_nominative_ordinal_kunya_is_his_imam():
    """«أبو الحسن الأوّل» from Tanqīḥ's index is al-Kāẓim, whom Ḥammād heard."""
    assert settled([row("أبو الحسن الأوّل")]) == [("Mūsā al-Kāẓim", "i07")]


def test_a_latin_row_is_read_through_its_arabic():
    assert settled([row("Ja'far bin Muhammad", "جعفر بن محمد")]) == [("Jaʿfar al-Ṣādiq", "i06")]


def test_an_imam_he_could_not_have_heard_leaves_the_index_rows():
    """«علي بن أبي طالب» among Ḥammād b. ʿĪsā's teachers is the far end of a chain."""
    assert settled([row("Ali bin Abi Talib", "علي بن أبي طالب")]) == []


def test_a_book_statement_is_never_dropped():
    assert settled([row("علي بن أبي طالب", stated=True)]) == [("علي بن أبي طالب", None)]


def test_names_ordinary_men_bear_stay():
    """A companion of ʿAlī: none of these can be one of his Imams, and each may be a man."""
    names = ["أبو جعفر", "أبي عبد الله", "علي بن الحسين", "جعفر بن محمد", "الحسين"]
    kept = settled([row(n) for n in names], imams={1})
    assert [n for n, _ in kept] == names


def test_a_name_only_the_seventh_bears_leaves_a_companion_of_the_first():
    assert settled([row("أبى الحسن موسى")], imams={1}) == []


def test_an_imam_one_generation_out_stays():
    """Zayd al-Narsī is filed under al-Ṣādiq and narrates from al-Kāẓim too."""
    assert settled([row("أبو الحسن موسى بن جعفر")], imams={6}) == [("أبو الحسن موسى بن جعفر", None)]


def test_an_imam_on_the_pupils_side_always_goes():
    assert settled([row("أمير المؤمنين")], imams={0, 1}, teachers=False) == []


def test_a_bracketed_gloss_is_not_a_title():
    for name in ["الحسين بن سعيد (Al-Husayn ibn Sa'id)", "محمد بن الحسن (الحسين)",
                 "أبو الحسين بن أبي جيد القمي (Abu al-Husayn ibn Abi Jayd al-Qumi)"]:
        assert ip.only_an_imam(name) is None, name
    assert ip.only_an_imam("أبو جعفر (الباقر)") == "i05"


def test_without_his_imams_nothing_is_dropped_from_his_teachers():
    assert settled([row("علي بن أبي طالب")], imams=set()) == [("علي بن أبي طالب", None)]


def test_fatima_is_never_dropped():
    assert settled([row("Fatima", "فاطمة")], imams={0, 1}) == [("Fatima", None)]


def test_a_latin_title_the_roster_knows_is_not_traded_for_a_plain_arabic_nasab():
    """"Al-Hasan ibn Ali" names the second Imam by its English; «الحسن بن علي» alone would not."""
    rows = [row("Al-Hasan ibn Ali", "الحسن بن علي", kind="imam")]
    assert settled(rows, imams={1, 2}) == [("al-Ḥasan ibn ʿAlī", "i02")]


def test_a_latin_name_holding_an_imams_name_is_still_a_man():
    for name in ["Muhammad ibn al-Husayn", "Al-Husayn ibn Sa'id", "al-Hasan ibn Ali ibn Faddal",
                 "Ali ibn al-Husayn ibn Babawayh", "Musa ibn Ja'far", "Al-Hasan ibn Ali"]:
        assert not ip.only_an_imam(name), name
    for name in ["Abu Ja'far (al-Baqir)", "al-Rida", "Abu al-Hasan al-Kazim"]:
        assert ip.only_an_imam(name), name


def test_an_imam_two_generations_out_stays_too():
    """Ibn Shammūn, filed under al-Jawād onward, lived long enough to have heard al-Kāẓim."""
    assert settled([row("أبو الحسن موسى")], imams={9, 10, 11}) == [("أبو الحسن موسى", None)]


def test_an_imams_nasab_one_generation_further_is_the_imam_in_his_company():
    """Ḥammād b. ʿĪsā's «جعفر بن محمد بن علي» is al-Ṣādiq."""
    assert settled([row("جعفر بن محمد بن علي", stated=True)]) == [("Jaʿfar al-Ṣādiq", "i06")]
    # and for a man the books put nowhere near al-Ṣādiq it stays a name
    assert settled([row("جعفر بن محمد بن علي", stated=True)], imams={10, 11}) == [
        ("جعفر بن محمد بن علي", None)]
