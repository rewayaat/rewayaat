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
