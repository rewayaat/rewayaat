"""A man in the chain a book was handed down by is not the man's pupil, unless he heard it."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from relation_evidence import relayed_only  # noqa: E402

NAJASHI = ("له كتاب الصلاة، أخبرنا محمد بن جعفر عن أحمد بن محمد بن سعيد قال: حدثنا علي بن "
           "الحسن بن فضال قال: حدثنا عبد الله بن محمد بن ناجية عن حماد به. وروى عنه إبراهيم بن هاشم.")


def same(name):
    return name


def test_the_links_above_the_one_who_heard_are_set_aside():
    for name in ["محمد بن جعفر", "أحمد بن محمد بن سعيد", "علي بن الحسن بن فضال"]:
        assert relayed_only(name, NAJASHI, same, {"حماد"}), name


def test_the_man_before_him_heard_it():
    assert not relayed_only("عبد الله بن محمد بن ناجية", NAJASHI, same, {"حماد"})


def test_a_pupil_the_book_names_outright_stays():
    assert not relayed_only("إبراهيم بن هاشم", NAJASHI, same, {"حماد"})


def test_before_his_pronoun_or_the_book_he_heard_it():
    for text in ["أخبرنا أحمد بن محمد بن عيسى عنه بكتابه", "رواه عنه أحمد بن محمد بن عيسى به",
                 "حدثنا أحمد بن محمد بن عيسى رحمه الله عنه"]:
        assert not relayed_only("أحمد بن محمد بن عيسى", text, same, {"حماد"}), text


def test_one_place_where_he_heard_is_enough():
    text = "أخبرنا علي بن إبراهيم عن أبيه عنه. وأخبرنا علي بن إبراهيم عنه بكتابه"
    assert not relayed_only("علي بن إبراهيم", text, same, {"حماد"})


def test_a_bare_word_is_never_set_aside():
    assert not relayed_only("فضالة", "أخبرنا فضالة عن أبان عنه", same, {"حماد"})


def test_a_bare_akhbarana_after_him_starts_the_authors_own_chain():
    text = "له كتاب يرويه جماعة، منهم عبيس بن هشام الناشري أخبرنا القاضي قال حدثنا جعفر عنه"
    assert not relayed_only("عبيس بن هشام الناشري", text, same, {"صالح"})


def test_a_pupil_before_his_kunya_or_nisba_heard_from_him():
    text = "أخبرنا فلان قال حدثنا يونس بن عبد الأعلى قال حدثنا أبو ضمرة بكتابه"
    assert not relayed_only("يونس بن عبد الأعلى", text, same, {"انس", "عياض", "ضمره"})
    text = "روى يعقوب بن يزيد عن الوشاء"
    assert not relayed_only("يعقوب بن يزيد", text, same, {"الحسن", "علي", "الوشاء"})


def test_a_son_from_his_father_by_name_heard_from_him():
    text = "عن محمد بن سليمان، عن أبيه سليمان الديلمي"
    assert not relayed_only("محمد بن سليمان", text, same, {"سليمان", "الديلمي", "عبد"})
    # and «حدثنا أبي عن موسى» still puts the father between
    text = "أحمد بن محمد بن يحيى قال حدثنا أبي، عن موسى بن جعفر بكتابه"
    assert relayed_only("أحمد بن محمد بن يحيى", text, same, {"موسى", "جعفر"})


def test_a_co_transmitter_joined_by_wa_does_not_hide_the_step():
    text = "محمد بن الحسن الصفار والحسن بن متيل، عن محمد بن الحسين بن أبي الخطاب، عن جعفر بن بشير"
    assert relayed_only("محمد بن الحسن الصفار", text, same, {"جعفر", "بشير"})
    # and where the two heard from him, he is still the pupil
    text = "رواه عنه علي بن الحكم وصفوان بن يحيى عنه"
    assert not relayed_only("علي بن الحكم", text, same, {"جعفر", "بشير"})
