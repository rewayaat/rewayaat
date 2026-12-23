"""A narrator's distinct names: each once, however many ways the books wrote it."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import distinct_names as dn  # noqa: E402


def shown(names, heading):
    return [x["ar"] for x in dn.distinct(names, heading)["names"]]


def test_ibn_abi_umayr_is_six_names_not_twenty_one():
    names = ["أبا أحمد محمد بن زياد الأزدي", "ابن أبي عمير", "ابو احمد", "بياع السابري",
             "محمد بن أبي عمير", "محمد بن أبي عمير الأزدي", "محمد بن أبي عمير زياد",
             "محمد بن أبي عمير زياد بن عيسى", "محمد بن ابي عمير", "محمد بن زياد الأزدي",
             "محمد بن زياد الأزدي أبي أحمد", "محمد بن زياد أبي أحمد"]
    out = shown(names, "محمد بن أبي عمير زياد بن عيسى")
    assert out[0] == "محمد بن أبي عمير زياد بن عيسى"
    assert sorted(out) == sorted(["محمد بن أبي عمير زياد بن عيسى", "محمد بن زياد الأزدي",
                                  "ابن أبي عمير", "أبو احمد", "بياع السابري"])


def test_the_article_on_the_ism_is_the_same_name():
    out = shown(["الأصبغ بن نباتة المجاشعي", "أصبغ بن نباتة", "الأصبغ"], "الأصبغ بن نباتة المجاشعي")
    assert out == ["الأصبغ بن نباتة المجاشعي"]


def test_a_kunya_with_a_nisba_is_the_kunya():
    out = shown(["إبراهيم بن هاشم", "أبو إسحاق", "أبو اسحاق القمي", "إبراهيم أبو إسحاق"], "إبراهيم بن هاشم")
    assert out == ["إبراهيم بن هاشم", "أبو إسحاق"]


def test_kinship_is_not_a_name():
    assert shown(["أحمد بن محمد بن عيسى", "أحمد ابنه"], "أحمد بن محمد بن عيسى") == ["أحمد بن محمد بن عيسى"]


def test_a_different_nasab_stays_a_name_of_its_own():
    out = shown(["إسماعيل بن أبي زياد", "إسماعيل بن مسلم", "السكوني"], "إسماعيل بن أبي زياد")
    assert out == ["إسماعيل بن أبي زياد", "إسماعيل بن مسلم", "السكوني"]


def test_reviewed_names_are_sorted_out():
    review = {"hide": [{"name": "أحمد"}], "variant": [{"name": "محمد بن أبي عمر"}], "conjecture": [{"name": "ابن زياد"}]}
    r = dn.distinct(["محمد بن أبي عمير", "أحمد", "محمد بن أبي عمر", "ابن زياد"], "محمد بن أبي عمير", review)
    assert [x["ar"] for x in r["names"]] == ["محمد بن أبي عمير"]
    assert [x["ar"] for x in r["variant"]] == ["محمد بن أبي عمر"]
    assert [x["ar"] for x in r["conjecture"]] == ["ابن زياد"]


def test_the_end_of_his_name_is_not_a_name():
    out = shown(["بن أيوب", "فضالة بن أيوب", "فضالة بن أيوب الأزدي"], "فضالة بن أيوب الأزدي")
    assert out == ["فضالة بن أيوب الأزدي"]
    assert "ابن أبي عمير" in shown(["ابن أبي عمير", "محمد بن زياد"], "محمد بن زياد")


def test_one_name_spelled_two_ways_is_shown_once():
    for best, other in (("بكر بن صالح الرازي", "بكر بن صالح، الرازي"), ("إبراهيم بن رجاء", "إبراهيم بن رجا"),
                        ("محمد بن عبيد الله", "محمد بن عبيدالله"), ("نوفل بن معاوية", "نوفل بن معوية")):
        for heading in (best, other):
            assert shown([best, other], heading) == [best]
    assert len(shown(["أحمد بن عبد الله", "أحمد بن عبيد الله"], "أحمد بن عبد الله")) == 2


def test_two_readings_with_one_english_spelling_share_a_line():
    rows = dn.distinct(["سلامة القلانسي", "سلمة القلانسي"], "سلامة القلانسي", None, lambda a: "Salama al-Qalanisi")
    assert rows["names"] == [{"ar": "سلامة القلانسي / سلمة القلانسي", "en": "Salama al-Qalanisi"}] or \
        rows["names"] == [{"ar": "سلمة القلانسي / سلامة القلانسي", "en": "Salama al-Qalanisi"}]
