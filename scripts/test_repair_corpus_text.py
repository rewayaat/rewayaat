"""The repair's rules on the cases that decided them."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repair_corpus_text as R  # noqa: E402


def invisible(text):
    return R.INVISIBLE.sub(R.invisible_instead, text)


def glued(text):
    return R.GLUED_YA.sub(r"\1 ", R.GLUED_TA.sub(r"\1 ", text))


def test_a_mark_inside_a_word_is_dropped():
    assert invisible("شي‏ء") == "شيء"
    assert invisible("جاء‌ه") == "جاءه"
    assert invisible("قراء‌ة") == "قراءة"
    assert invisible("فَ‏آتَاهُمُ") == "فَآتَاهُمُ"
    assert invisible("ت‍شتري") == "تشتري"
    assert invisible("قال: ‏حدثنا") == "قال: حدثنا"
    assert invisible("the ‫word‬.") == "the word."


def test_a_mark_between_two_words_becomes_the_space_it_stood_for():
    assert invisible("حَدَّثَني‏أَبي") == "حَدَّثَني أَبي"
    assert invisible("بْنِ‏الأَشْعَرِيِّ") == "بْنِ الأَشْعَرِيِّ"
    assert invisible("صلى‌الله‌عليه") == "صلى الله عليه"


def test_the_name_written_letter_by_letter_stays_apart():
    assert invisible("م‏ح‏م‏د") == "م ح م د"


def test_glued_words_are_parted():
    assert glued("يحيىالعطار") == "يحيى العطار"
    assert glued("القيامةلا ينام") == "القيامة لا ينام"
    assert glued("الْيُسْرَىوَ قَدْ") == "الْيُسْرَى وَ قَدْ"


def test_a_hamza_seated_on_ya_is_not_a_word_end():
    assert glued("سنبلَة مىةُ حبة") == "سنبلَة مىةُ حبة"
    assert glued("بِالسيِىة فَلا") == "بِالسيِىة فَلا"
    assert glued("شىء") == "شىء"


def test_a_stray_letter_is_not_parted_off_as_a_word():
    assert glued("الْوَغَىي، وَ") == "الْوَغَىي، وَ"


def test_the_salutation_shadda_moves_and_alladhi_stays():
    rule = lambda t: R.ARTICLE_SHADDA.sub("\\1\\2\u0651", t)
    assert rule("عَلَيْهِ ال\u0651س\u064eلامُ") == "عَلَيْهِ الس\u0651\u064eلامُ"
    assert rule("الّذي") == "الّذي"
    assert rule("الّتي") == "الّتي"


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
    print(f"{len(tests)} passed")
