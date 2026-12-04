"""Short names placed by the company a man keeps; dates; rows that are not a man."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import relations_check as rc  # noqa: E402


def test_a_short_name_fits_the_fuller_one_it_abbreviates():
    assert rc.fits("ربعي", "ربعي بن عبد الله بن الجارود")
    assert rc.fits("ربعي بن عبد الله بن جارود", "ربعي بن عبد الله بن الجارود")
    assert rc.fits("ابن فضال", "الحسن بن علي بن فضال")
    assert rc.fits("الحلبي", "عبيد الله بن علي الحلبي")
    assert rc.fits("إبراهيم عمر اليماني", "إبراهيم بن عمر اليماني")
    assert rc.fits("فضالة", "فضالة بن أيوب الأزدي")


def test_a_word_from_inside_a_name_does_not_fit_it():
    assert not rc.fits("عمر", "إبراهيم بن عمر اليماني")        # his father, not him
    assert not rc.fits("أبو بصير", "ليث بن البختري")            # a kunya must be his own
    assert not rc.fits("محمد بن علي", "علي بن محمد")             # order matters
    assert not rc.fits("ابن سنان", "عبد الله بن مسكان")
    assert not rc.fits("الحسين بن حماد", "الحسين بن سعيد بن حماد بن مهران")  # a grandfather
    assert rc.fits("محمد بن الفضيل", "محمد بن فضيل بن كثير الصيرفي")
    assert rc.fits("حبيب الخثعمي", "حبيب بن المعلل الخثعمي")
    assert not rc.fits("ضريس", "عبد الملك بن أعين أبو الضريس")      # his kunya's tail


def man(pid, name, died=None, imams=None, **extra):
    rc._NAMES.pop(pid, None)            # the caches are per build; ids repeat across tests
    rc._ALL_WORDS.pop(pid, None)
    return dict({"person_id": pid, "display_ar": name, "names_ar": [name], "slug": pid,
                 "life": {"died": died, "imams": imams or []}}, **extra)


def test_a_short_name_is_placed_only_when_one_man_of_his_company_fits():
    ribi = man("n2", "ربعي بن عبد الله بن الجارود")
    hariz = man("n3", "حريز بن عبد الله السجستاني")
    doc = man("n1", "حماد بن عيسى")
    doc["chain_from"] = [{"name": "ربعي", "books": ["M"]},
                         {"name": "Rib'i", "person_id": "n2", "books": ["T"]},
                         {"name": "عبد الله", "books": ["M"]}]
    rc.place_short_names(doc, {"beside": {"n3": 5}}, {"n1": doc, "n2": ribi, "n3": hariz})
    assert [(r.get("person_id"), r["books"]) for r in doc["chain_from"]] == [
        ("n2", ["M", "T"]), (None, ["M"])]


def test_dates_rule_out_a_pupil_two_centuries_on():
    hammad = man("n1", "حماد بن عيسى", died=209, imams=["al-Ṣādiq", "al-Kāẓim"])
    saduq = man("n2", "محمد بن علي بن الحسين", died=381)
    assert rc.cannot_have_heard(hammad, saduq)
    ibn_shammun = man("n3", "محمد بن الحسن بن شمون", died=258)
    kazim_era = man("n4", "x", died=183)
    assert not rc.cannot_have_heard(kazim_era, ibn_shammun)


def test_an_index_row_the_dates_rule_out_goes_and_a_book_row_loses_its_link():
    hammad = man("n1", "حماد بن عيسى", died=209)
    saduq = man("n2", "الصدوق", died=381)
    hammad["chain_to"] = [{"name": "الصدوق", "person_id": "n2", "books": ["M"]}]
    hammad["narrated_to"] = [{"name": "الصدوق", "person_id": "n2", "books": ["N"]}]
    rc.check_dates(hammad, {"n1": hammad, "n2": saduq}, {})
    assert hammad["chain_to"] == []
    assert hammad["narrated_to"] == [{"name": "الصدوق", "books": ["N"]}]


def test_the_served_chains_turn_an_index_row_round():
    a, b = man("n1", "a"), man("n2", "b")
    a["chain_to"] = [{"name": "b", "person_id": "n2", "books": ["M"]}]
    rc.check_dates(a, {"n1": a, "n2": b}, {"after": {"n2": 5}, "before": {}})
    assert a["chain_to"] == [] and [r["person_id"] for r in a["chain_from"]] == ["n2"]


def test_descriptions_are_not_names():
    for name in ["Some of the companions", "Unknown Narrator A", "Weak narrators",
                 "General and Specialized groups", "Citation of other narrators only",
                 "مشايخ كثيرة يبلغ عددهم زهاء مائة وستين شخصا"]:
        assert rc.not_a_name({"name": name}), name
    for name in ["Abu Basir", "Muhammad ibn Muslim", "Ibn Abi Umayr", "زرارة", "Farat"]:
        assert not rc.not_a_name({"name": name}), name


def test_unchecked_rows_move_to_the_isnad_list_only_when_the_chains_confirm_them():
    doc = man("n1", "حماد بن عيسى")
    doc["unsaid_to"] = [{"name": "إبراهيم بن هاشم", "person_id": "n2", "books": ["J"]},
                        {"name": "زياد", "books": ["J"]},
                        {"name": "x", "person_id": "n3", "books": ["J"]}]
    doc["unsaid_from"] = [{"name": "y", "person_id": "n4", "books": ["J"]}]
    rc.fold_unsaid(doc, {"beside": {"n2": 40, "n3": 1, "n4": 3},
                         "before": {"n2": 40, "n4": 3}, "after": {}})
    assert doc["unsaid_to"] == [] and doc["unsaid_from"] == []
    # n4 was filed as a teacher, but the chains have him a pupil every time
    assert sorted((r["person_id"], r["narrations"]) for r in doc["chain_to"]) == [("n2", 40), ("n4", 3)]


def test_a_man_named_by_kinship_is_never_placed():
    assert rc._arabic({"name": "ابنه محمد"}) is None
    assert rc._arabic({"name": "محمد بن سليمان"}) == "محمد بن سليمان"


def test_a_misprint_of_a_man_on_the_list_is_folded_into_him():
    doc = man("n1", "حماد بن عيسى")
    doc["chain_from"] = [{"name": "ناجية", "person_id": "n5", "books": ["M"]},
                         {"name": "ناحية", "books": ["M"]}]
    rc.fold_misspellings(doc)
    assert [r["person_id"] for r in doc["chain_from"]] == ["n5"]


def test_three_imams_apart_can_still_be_teacher_and_pupil():
    """Saʿd b. ʿAbd Allāh (al-ʿAskarī) heard from Ibrāhīm b. Hāshim (al-Riḍā): 57 years."""
    ibrahim = man("n1", "إبراهيم بن هاشم", imams=["al-Riḍā"])
    sad = man("n2", "سعد بن عبد الله", imams=["al-ʿAskarī"])
    assert not rc.cannot_have_heard(ibrahim, sad)
    # filed under al-ʿAskarī alone, al-Khashshāb still heard Ghiyāth (al-Bāqir, al-Ṣādiq)
    ghiyath = man("n5", "غياث بن إبراهيم", imams=["al-Bāqir", "al-Ṣādiq"])
    khashshab = man("n6", "الحسن بن موسى الخشاب", imams=["al-ʿAskarī"])
    assert not rc.cannot_have_heard(ghiyath, khashshab)
    # a Companion of the Prophet is beyond any misfiling of a man of al-ʿAskarī's
    sahabi = man("n7", "عمرو بن الحمق", imams=["the Prophet", "ʿAlī"])
    assert rc.cannot_have_heard(sahabi, khashshab)


def test_the_dates_do_not_overrule_the_chains():
    ali = man("n3", "x", imams=["ʿAlī"])
    hammad = man("n4", "حماد بن عيسى", imams=["al-Ṣādiq"])
    hammad["chain_from"] = [{"name": "x", "person_id": "n3", "books": ["M"]}]
    rc.check_dates(hammad, {"n3": ali, "n4": hammad}, {"beside": {"n3": 2}})
    assert [r["person_id"] for r in hammad["chain_from"]] == ["n3"]


def test_an_index_row_the_chains_hold_apart_goes_and_one_they_never_hold_is_marked():
    doc = man("n1", "ابن مسكان")
    doc["chain_to"] = [{"name": "علي بن إبراهيم", "person_id": "n2", "books": ["M"]},
                       {"name": "x", "person_id": "n3", "books": ["M"]},
                       {"name": "y", "person_id": "n4", "books": ["M"]}]
    rc.weigh_index_rows(doc, {"beside": {"n4": 5}, "together": {"n2": 40, "n4": 5}})
    assert [(r["person_id"], r.get("unconfirmed")) for r in doc["chain_to"]] == [
        ("n2", True), ("n3", True), ("n4", None)]


def test_two_men_fit_and_the_chains_choose():
    doc = man("n1", "سماعة بن مهران")
    a, b = man("n2", "يحيى بن أبي القاسم أبو بصير"), man("n3", "ليث بن البختري أبو بصير")
    a["kunyahs_ar"], b["kunyahs_ar"] = ["أبو بصير"], ["أبو بصير"]
    for pid in ("n2", "n3"):
        rc._NAMES.pop(pid, None)
        rc._ALL_WORDS.pop(pid, None)
    doc["chain_from"] = [{"name": "أبو بصير", "books": ["M"]}]
    rc.place_short_names(doc, {"beside": {"n2": 150, "n3": 4}}, {"n1": doc, "n2": a, "n3": b})
    assert doc["chain_from"][0]["person_id"] == "n2"


def test_a_man_on_both_lists_keeps_the_side_the_chains_favour():
    doc = man("n1", "ابن أبي عمير")
    doc["chain_from"] = [{"name": "a", "person_id": "n2", "books": ["M"]}]
    doc["chain_to"] = [{"name": "a", "person_id": "n2", "books": ["M"]}]
    rc.one_way(doc, {"after": {"n2": 1}, "before": {"n2": 128}})
    assert doc["chain_from"] == [] and len(doc["chain_to"]) == 1


def test_an_imam_is_never_a_pupil_and_moves_from_the_teachers():
    doc = man("n1", "أحمد بن محمد بن عيسى")
    doc["narrated_to"] = [{"name": "علي بن موسى بن جعفر", "person_id": "i08", "books": ["N"]}]
    doc["chain_from"] = [{"name": "الرضا", "person_id": "i08", "books": ["M"]}]
    rc.imams_out_of_the_lists(doc, {"i08": {"display_en": "ʿAlī al-Riḍā", "slug": "ali-al-rida"}})
    assert "person_id" not in doc["narrated_to"][0]
    assert doc["chain_from"] == [] and doc["imams_from"][0]["imam_id"] == "i08"


def test_an_imam_after_his_death_is_dropped_unless_a_book_says_it():
    doc = man("n1", "يونس بن عبد الرحمن", died=208)
    doc["imams_from"] = [{"imam_id": "i10", "stated": False}, {"imam_id": "i08", "stated": False},
                         {"imam_id": "i11", "stated": True}]
    rc.imams_after_his_death(doc)
    assert [r["imam_id"] for r in doc["imams_from"]] == ["i08", "i11"]


def test_one_death_year_against_imams():
    tusi = man("n2", "الطوسي", died=460)
    yaqub = man("n1", "يعقوب بن يزيد", imams=["al-Riḍā", "al-Jawād", "al-Hādī"])
    assert rc.cannot_have_heard(yaqub, tusi)


def test_an_imam_moved_out_of_the_teachers_must_be_in_his_reach():
    jabir = man("n1", "جابر بن يزيد", died=128, imams=["al-Bāqir", "al-Ṣādiq"])
    jabir["chain_from"] = [{"name": "علي", "person_id": "i01", "books": ["M"]}]
    rc.imams_out_of_the_lists(jabir, {})
    assert jabir["chain_from"] == [] and not jabir.get("imams_from")
