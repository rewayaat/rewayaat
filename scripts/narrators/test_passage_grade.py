"""The grade an early notice carries in its opening words, read when an extracted verdict fails."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from grade_evidence import passage_grade  # noqa: E402


def test_thiqa_with_a_remark_on_his_sources_is_thiqa():
    t = "محمد بن أحمد بن يحيى ... أبو جعفر، كان ثقة في الحديث. إلا أن أصحابنا قالوا: كان يروي عن الضعفاء ويعتمد المراسيل"
    assert passage_grade(t, "najashi") == "thiqa"


def test_their_trusted_one_who_rarely_narrates_from_a_weak_man_is_thiqa():
    t = "علي بن الحسن بن فضال أبو الحسن، كان فقيه أصحابنا بالكوفة، ووجههم، وثقتهم، وقل ما روى عن ضعيف"
    assert passage_grade(t, "najashi") == "thiqa"


def test_negated_tawthiq_is_not_thiqa():
    assert passage_grade("أحمد بن علي الخضيب، لم يكن بذلك الثقة في الحديث", "fihrist") == "daif"
    assert passage_grade("وقال بعض أصحابنا لم يكن سهيل بكل الثبت في الحديث", "najashi") == "daif"


def test_praise_without_tawthiq_carries_no_grade():
    assert passage_grade("جليل القدر، كثير الرواية. له كتاب نوادر الحكمة", "fihrist") is None


def test_only_the_early_notices_are_read():
    assert passage_grade("أبان الأحمر ... وليست ساعة الكذب هذه الساعة", "kashshi") is None
    assert passage_grade("ثقة", "khoei") is None


def test_a_story_word_in_a_notice_is_not_a_grade():
    t = "الحسن بن علي بن زياد الوشاء ... وكان من وجوه هذه الطائفة ... وليست ساعة الكذب هذه الساعة"
    assert passage_grade(t, "najashi") is None


def test_a_weakening_by_formula_is_quoted_in_the_books_words():
    from grade_evidence import own_words
    assert own_words("daif", "معلى بن محمد البصري أبو الحسن، مضطرب الحديث والمذهب، وكتبه قريبة.")[0] \
        == "مضطرب الحديث والمذهب"
    assert own_words("daif", "لا يؤنس بحديثه، ولا يوثق به.")[0] == "ولا يوثق به"
    assert own_words("daif", "فلان فاسد الحديث روى عن الرضا")[0] == "فاسد الحديث"
    # the grade's own word is shown as itself
    assert own_words("daif", "كان ضعيفا مضطربا") is None


def test_very_weak_needs_the_books_jiddan():
    import index_people as ip
    assert ip.book_grade("very_weak", "k", "كان ضعيفا في الحديث، قال: كان يضع الحديث", "najashi") == "daif"
    assert ip.book_grade("very_weak", "k", "ضعيف جدا لا يلتفت إليه", "duafa") == "very_weak"
    assert ip.book_grade("daif", "fihrist:477", "وكان ضعيفا لا يعول على ما ينفرد به", "fihrist") is None


def test_the_quoted_rijali_table_is_not_shadowed():
    """A stats Counter of the same name once replaced it, and pages read «quoting 194»."""
    import index_people as ip
    assert ip.RELAYED["النجاشي"] == "najashi"
    assert all(isinstance(code, str) for code in ip.RELAYED.values())
