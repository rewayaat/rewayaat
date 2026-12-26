"""python3 -m pytest scripts/narrators/test_entry_grade.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entry_grade  # noqa: E402
import madhhab  # noqa: E402
from entry_grade import own_grade, quotes_verdict, read  # noqa: E402


def test_a_plain_verdict_is_read():
    assert read("عبد الله بن سنان، ثقة. له كتاب، رواه جماعة", "fihrist") == ("thiqa", "read")
    assert read("كان ضعيفا جدا، فاسد الرواية والدين", "duafa") == ("very_weak", "read")


def test_the_plural_that_takes_him_in():
    assert read("نصر بن عامر، من ثقات أصحابنا، له كتب", "najashi")[0] == "thiqa"
    assert read("أحمد بن مهران، كان من أصحابنا الثقات", "fihrist")[0] == "thiqa"


def test_a_weak_route_is_not_a_weak_man():
    assert read("ضعيف بمحمد بن سنان", "ardabili")[0] is None
    assert read("والى جعفر بن محمد بن عبيد الله ضعيف في (ست) واليه صحيح", "ardabili")[0] is None
    assert read("فلان الكوفي له كتاب وطريقه إليه ضعيف", "najashi")[0] is None


def test_another_man_or_his_sources_are_not_his_grade():
    assert read("فلان بن فلان، كوفي، وأخوه علي ثقة، له كتاب", "najashi")[0] is None
    assert read("يروي عن الضعفاء", "duafa")[0] is None
    assert read("ولعله ابن هارون الشيباني الثقة الآتي", "ardabili")[0] is None
    assert read("أخبرنا بها جماعة من الثقات عنه", "ardabili")[0] is None


def test_negation_title_and_both_sides_are_left_to_a_reader():
    assert read("لم تثبت وثاقته", "ardabili")[0] is None
    assert read("الشيخ ثقة الدين الحسن", "ardabili")[0] is None
    assert read("ثقة، ضعفه القميون", "najashi") == (None, "unsure")


def test_a_weak_report_condition_or_variant_is_not_his_grade():
    for text in ("أسامة بن زيد، مولى رسول الله، وفي كش بسند ضعيف عن أبي جعفر أنه رجع",
                 "ما ذكره الكشي من الطعن فيه خمسة أحاديث كلها ضعيف السند",
                 "كردويه لا أعرف حاله فإن كان ثقة فالحديث صحيح",
                 "من أصحاب أمير المؤمنين وفي بعض النسخ ثقة وليس في د",
                 "روى عنه البلوي والبلوي رجل ضعيف مطعون عليه",
                 "كثير السماع، ضعيف في مذهبه",
                 "وفي التقريب قال العجلي تابعي ثقة"):
        assert read(text, "ardabili")[0] is None, text


def test_a_verdict_cited_after_it_is_quoted():
    assert quotes_verdict("فلان كوفي ثقة، روى عن أبي عبد الله ذكره النجاشي", "النجاشي", ["النجاشي"], "for")
    assert quotes_verdict("من أصحاب الهادي، ثقة، رجال الشيخ (22)", "رجال الشيخ", ["رجال الشيخ"], "for")
    assert not quotes_verdict("ثقة، لأنه من مشايخ النجاشي", "النجاشي", ["النجاشي"], "for")


def test_khoei_and_kashshi_are_read_by_hand_only():
    assert own_grade("khoei:1", "قال النجاشي: ثقة") is None
    assert own_grade("khoei:21974", "") == "thiqa"


def test_naming_a_rijali_is_not_quoting_his_grade():
    text = ("قال النجاشي: أبان بن عثمان أصله كوفي له كتاب. وقال الكشي في تسمية الفقهاء: "
            "أجمعت العصابة على تصحيح ما يصح من هؤلاء. وهو يكفي في توثيقه")
    names = ["النجاشي", "الكشي"]
    assert not quotes_verdict(text, "النجاشي", names, "for")
    assert quotes_verdict(text, "الكشي", names, "for")


def test_a_charge_al_khoei_rejects_is_shown_with_his_words():
    rows = madhhab.read([
        {"source_key": "kashshi:132", "book": "kashshi", "text_ar": "وكان من الناووسية"},
        {"source_key": "khoei:21974", "book": "khoei", "text_ar": "أبان بن عثمان"}])
    assert [b.get("rejects") for b in rows[0]["books"]] == [None, True]


def test_every_reading_names_a_grade_and_quotes_it():
    import json
    path = os.path.join(os.path.dirname(entry_grade.__file__), "..", "data", "narrators",
                        "grade_readings.json")
    held = json.load(open(path))["readings"]
    assert len({r["source_key"] for r in held}) == len(held)
    assert all(r["grade"] in ("thiqa", "daif", "kadhdhab") and r["quote_ar"] for r in held)
