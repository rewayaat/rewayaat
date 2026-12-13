"""The relation passes added after the rijāl audit of the top fifty (relations_check)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import relations_check as rc  # noqa: E402


def row(pid, **kw):
    return dict({"person_id": pid, "name": pid, "kind": "person", "stated": False}, **kw)


def test_a_retired_id_points_at_the_man_it_joined_and_folds():
    doc = {"chain_from": [row("n000063", narration_ids=["a"]), row("n036590")]}
    rc.remap_retired(doc, {"n036590": "n000063"})
    assert [r["person_id"] for r in doc["chain_from"]] == ["n000063"]


def test_an_index_row_the_lines_contradict_twice_turns_round():
    doc = {"chain_from": [row("abd")], "chain_to": []}
    beside = {"ahead_of": {}, "behind": {"abd": 2}}    # abd printed ahead of him twice: later
    rc.turn_by_order(doc, beside)
    assert doc["chain_from"] == [] and doc["chain_to"][0]["person_id"] == "abd"


def test_one_line_does_not_turn_an_index_row():
    doc = {"chain_from": [row("abd")], "chain_to": []}
    rc.turn_by_order(doc, {"behind": {"abd": 1}})
    assert doc["chain_from"][0]["person_id"] == "abd"


def test_a_books_own_row_is_not_turned():
    doc = {"narrated_from": [row("abd", stated=True)], "narrated_to": []}
    rc.turn_by_order(doc, {"behind": {"abd": 9}})
    assert doc["narrated_from"][0]["person_id"] == "abd"


def test_a_man_on_both_lists_stays_where_the_chains_put_him():
    doc = {"narrated_from": [row("ahmad", stated=True)], "narrated_to": [row("ahmad", stated=True)]}
    rc.one_side_only(doc, {"ahead_of": {}, "behind": {"ahmad": 143}})
    assert doc["narrated_from"] == [] and doc["narrated_to"]


def test_a_chained_row_the_deaths_rule_out_is_kept_and_marked():
    me = {"person_id": "walid", "life": {"died": 343}}
    him = {"person_id": "faddal", "life": {"died": 224}}
    doc = dict(me, chain_from=[row("faddal", narration_ids=["x"])])
    rc.flag_dates(doc, {"faddal": him}, {})
    assert doc["chain_from"][0].get("date_doubt") is True


def test_a_routes_man_no_chain_holds_loses_the_link():
    me = {"person_id": "saffar", "life": {"died": 290}}
    him = {"person_id": "saduq", "life": {"died": 381}}
    doc = dict(me, narrated_to=[row("saduq", stated=True)])
    rc.flag_dates(doc, {"saduq": him}, {})
    assert doc["narrated_to"] and "person_id" not in doc["narrated_to"][0]


def test_a_row_two_generations_apart_by_place_goes_and_an_entry_row_loses_its_link():
    import relations_check as rc
    doc = {"person_id": "p", "chain_from": [{"person_id": "old", "name": "داود الرقي"}],
           "narrated_from": [{"person_id": "old", "name": "داود الرقي"}],
           "chain_to": [{"person_id": "near", "name": "x"}]}
    neighbours = {"p": {"place": 4, "beside": {}}, "old": {"place": 1}, "near": {"place": 5}}
    rc.flag_places(doc, neighbours, neighbours["p"])
    assert doc["chain_from"] == []
    assert "person_id" not in doc["narrated_from"][0] and doc["narrated_from"][0]["name"] == "داود الرقي"
    assert doc["chain_to"][0]["person_id"] == "near"


def test_a_row_the_chains_hold_is_kept_whatever_the_places():
    import relations_check as rc
    doc = {"person_id": "p", "chain_from": [{"person_id": "old", "name": "x"}]}
    neighbours = {"p": {"place": 4, "beside": {"old": 3}}, "old": {"place": 1}}
    rc.flag_places(doc, neighbours, neighbours["p"])
    assert doc["chain_from"][0]["person_id"] == "old"


def test_a_bare_book_name_goes_to_the_man_the_chains_put_beside_him_and_joins_his_row():
    import relations_check as rc
    walid, saffar = "n001068", "n000974"
    by_id = {walid: {"person_id": walid, "slug": "ibn-al-walid", "display_ar": "ابن الوليد",
                     "display_en": "Ibn al-Walid"}, saffar: {"person_id": saffar}}
    doc = {"person_id": "n000492", "narrated_to": [
        {"person_id": saffar, "name_ar": "محمد بن الحسن", "books": ["Al-Fihrist"], "stated": True},
        {"person_id": walid, "name_ar": "محمد بن الحسن بن الوليد", "books": ["Rijāl al-Najāshī"],
         "narration_ids": ["h1"]}]}
    beside = {"beside": {walid: 40}}
    rc.name_rows_by_chains(doc, beside, by_id)
    rows = doc["narrated_to"]
    assert [r["person_id"] for r in rows] == [walid]
    assert rows[0]["books"] == ["Al-Fihrist", "Rijāl al-Najāshī"] and rows[0]["narration_ids"] == ["h1"]


def test_a_later_author_on_a_companions_page_goes():
    import relations_check as rc
    doc = {"person_id": "p", "life": {"imams": ["al-Ṣādiq"]},
           "narrated_to": [{"name_ar": "الشيخ أبو عبد الله المفيد"}, {"name_ar": "صفوان", "person_id": "s"}]}
    rc.drop_later_authorities(doc)
    assert [r.get("person_id") for r in doc["narrated_to"]] == ["s"]


def test_his_son_is_read_off_the_pages_own_name():
    import relations_check as rc
    son = {"person_id": "n000205", "display_ar": "أحمد بن محمد بن خالد البرقي", "names_ar": []}
    isa = {"person_id": "n000220", "display_ar": "أحمد بن محمد بن عيسى",
           "names_ar": ["أحمد بن محمد بن خالد"]}
    father = {"person_id": "n000924", "display_ar": "محمد بن خالد بن عبد الرحمن",
              "chain_to": [{"name_ar": "أحمد ابنه"}]}
    bearers = rc.full_name_bearers([son, father, isa])
    rc.name_his_son(father, bearers, {"n000205": son})
    assert father["chain_to"][0]["person_id"] == "n000205"


def test_an_unlinked_kunya_two_men_bear_goes_to_the_one_beside_him():
    import relations_check as rc
    idris = {"person_id": "n000250", "display_ar": "أحمد بن إدريس", "headings_ar": ["أبو علي الأشعري"]}
    ashari = {"person_id": "n035674", "display_ar": "محمد بن عيسى بن عبد الله الأشعري",
              "also_named": {"names": [{"ar": "أبو علي الأشعري"}]}}
    doc = {"person_id": "n001697", "display_ar": "محمد بن عبد الجبار",
           "chain_to": [{"name_ar": "أبي علي الأشعري"}]}
    bearers = rc.full_name_bearers([idris, ashari, doc])
    rc.name_rows_by_chains(doc, {"beside": {"n000250": 300}}, {"n000250": idris, "n035674": ashari},
                           bearers)
    assert doc["chain_to"][0]["person_id"] == "n000250"


def test_al_khoeis_row_generations_apart_is_kept_and_marked():
    import relations_check as rc
    doc = {"person_id": "p", "chain_from": [{"person_id": "old", "name": "x",
                                             "books": ["Muʿjam Rijāl al-Ḥadīth"]}]}
    neighbours = {"p": {"place": 4, "beside": {}}, "old": {"place": 1}}
    rc.flag_places(doc, neighbours, neighbours["p"])
    assert doc["chain_from"][0]["person_id"] == "old" and doc["chain_from"][0]["place_doubt"]


def test_a_single_bare_word_is_not_given_to_a_bearer():
    import relations_check as rc
    a = {"person_id": "a", "display_ar": "العباس"}
    b = {"person_id": "b", "display_ar": "العباس"}
    doc = {"person_id": "p", "display_ar": "x", "chain_from": [{"name_ar": "العباس"}]}
    rc.name_rows_by_chains(doc, {"beside": {"a": 50}}, {"a": a, "b": b}, rc.full_name_bearers([a, b]))
    assert "person_id" not in doc["chain_from"][0]


def test_his_son_takes_the_longest_name_that_finds_one_page():
    import relations_check as rc
    walid = {"person_id": "n001068", "display_ar": "محمد بن الحسن بن أحمد بن الوليد",
             "narrated_to": [{"name_ar": "أحمد أبو الحسن ابنه"}]}
    son = {"person_id": "n031678", "display_ar": "أحمد بن محمد بن الحسن بن أحمد بن الوليد"}
    other = {"person_id": "x", "display_ar": "أحمد بن محمد بن الحسن القمي"}
    rc.name_his_son(walid, rc.full_name_bearers([walid, son, other]), {"n031678": son, "x": other})
    assert walid["narrated_to"][0]["person_id"] == "n031678"


def test_a_row_the_book_reaches_via_someone_else_goes():
    import relations_check as rc
    doc = {"chain_to": [{"name_ar": "علي بن إبراهيم (via his father)", "person_id": "a"},
                        {"name_ar": "الكليني (via one intermediary)", "person_id": "k", "narration_ids": ["h"]}]}
    rc.drop_via_rows(doc)
    rc.clean_notes(doc)
    assert [(r["person_id"], r["name_ar"]) for r in doc["chain_to"]] == [("k", "الكليني")]


def test_a_bare_nisba_goes_to_the_man_in_the_list_who_bears_it():
    import relations_check as rc
    faddal = {"person_id": "n000702", "display_ar": "علي بن الحسن بن علي بن فضال"}
    ubaydi = {"person_id": "n000922", "display_ar": "محمد بن عيسى بن عبيد", "names_ar": ["محمد بن عيسى العبيدي"]}
    doc = {"chain_to": [{"name_ar": "العبيدي", "person_id": "n000702", "books": ["Muʿjam Rijāl al-Ḥadīth"]},
                        {"name_ar": "محمد بن عيسى العبيدي", "person_id": "n000922", "books": ["Tanqīḥ al-Maqāl"]}]}
    rc.bare_nisba(doc, {"n000702": faddal, "n000922": ubaydi})
    assert [r["person_id"] for r in doc["chain_to"]] == ["n000922"]


def test_an_index_row_opposite_a_books_entry_goes():
    import relations_check as rc
    doc = {"narrated_to": [{"person_id": "b", "stated": True}],
           "chain_from": [{"person_id": "b", "books": ["Tanqīḥ al-Maqāl"]}, {"person_id": "c"}]}
    rc.both_sides_by_entry(doc)
    assert [r["person_id"] for r in doc["chain_from"]] == ["c"]


def test_an_index_imam_row_goes_when_al_tusi_says_he_narrated_from_none():
    import relations_check as rc
    doc = {"generations": [{"book": "tusi", "value": "باب ذكر أسماء من لم يرو عن واحد من الأئمة عليهم السلام"}],
           "imams_from": [{"imam_id": "i11", "books": ["Muʿjam Rijāl al-Ḥadīth"]},
                          {"imam_id": "i10", "stated": True}]}
    rc.imams_tusi_rules_out(doc)
    assert [r["imam_id"] for r in doc["imams_from"]] == ["i10"]


def test_an_imams_pupil_the_books_place_only_with_later_imams_is_marked():
    import relations_check as rc
    barqi = {"person_id": "n000205", "life": {"imams": ["al-Jawād", "al-Hādī"]}}
    hammad = {"person_id": "n000394", "life": {"imams": ["al-Ṣādiq", "al-Kāẓim"]}}
    doc = {"person_id": "i06", "kind": "imam",
           "chain_to": [{"person_id": "n000205"}, {"person_id": "n000394"}]}
    rc.imam_students_too_late(doc, {"n000205": barqi, "n000394": hammad})
    assert [bool(r.get("era_doubt")) for r in doc["chain_to"]] == [True, False]


def test_an_unnamed_man_is_not_a_name():
    import relations_check as rc
    assert rc.not_a_name({"name": "A man (from Ibn Abi Umayr)"})
    assert rc.not_a_name({"name": "A man", "name_ar": "رجل"})
    assert rc.not_a_name({"name": "A shaykh from his grandchildren"})
    assert not rc.not_a_name({"name": "Abu Basir", "name_ar": "أبو بصير"})


def test_english_only_name_takes_the_arabic_its_entry_prints():
    import relations_check as rc
    other = {"display_en": "Husayn ibn Sa'id", "display_ar": "الحسين بن سعيد",
             "chain_to": [{"name": "Zurara", "name_ar": "زرارة"}]}
    doc = {"display_en": "X", "display_ar": "س", "entries": [{"text_ar": "روى عنه الحسين بن سعيد وغيره"}],
           "chain_to": [{"name": "Husayn ibn Saeid"}, {"name": "Zurara"}]}
    words = rc.english_to_arabic([other, doc])
    rc.arabic_for_english_rows(doc, words)
    assert doc["chain_to"][0]["name_ar"] == "الحسين بن سعيد"
    assert not doc["chain_to"][1].get("name_ar")   # its entry does not print «زراره»


def test_one_name_in_two_spellings_is_one_candidate():
    import relations_check as rc
    other = {"display_en": "Abd Allah ibn Ghalib", "display_ar": "عبد الله بن غالب"}
    doc = {"entries": [{"text_ar": "عن عبد الله بن غالب، وعن عبد الله ابن غالب"}],
           "chain_from": [{"name": "Abd Allah ibn Ghalib"}]}
    rc.arabic_for_english_rows(doc, rc.english_to_arabic([other, doc]))
    assert doc["chain_from"][0]["name_ar"] == "عبد الله بن غالب"


def test_an_unpaired_word_is_read_by_its_letters_in_place():
    import relations_check as rc
    other = {"display_en": "Abd Allah ibn Sinan", "display_ar": "عبد الله بن سنان"}
    doc = {"entries": [{"text_ar": "روى عن عبد الله بن جبلة، وعن عمير وابن زيد"}],
           "chain_from": [{"name": "Abdullah ibn Jiblah"}, {"name": "Umar ibn Zayd"}]}
    rc.arabic_for_english_rows(doc, rc.english_to_arabic([other, doc]))
    assert doc["chain_from"][0]["name_ar"] == "عبد الله بن جبلة"
    assert not doc["chain_from"][1].get("name_ar")


def test_a_name_joined_by_waw_is_found():
    import relations_check as rc
    other = {"display_en": "Abd Allah ibn Ghalib", "display_ar": "عبد الله بن غالب"}
    doc = {"entries": [{"text_ar": "روى عن إسحاق بن عمار، وعبد الله بن غالب"}],
           "chain_from": [{"name": "Abd Allah ibn Ghalib"}]}
    rc.arabic_for_english_rows(doc, rc.english_to_arabic([other, doc]))
    assert doc["chain_from"][0]["name_ar"] == "عبد الله بن غالب"


def test_a_man_is_not_his_own_teacher():
    from relations_check import drop_himself
    doc = {"person_id": "n1", "display_ar": "عبد الله بن بكير بن أعين",
           "headings_ar": ["عبد الله بن بكير"],
           "chain_from": [{"name_ar": "عبد الله بن بكير"},
                          {"name_ar": "أبو نصير", "person_id": "n1"},
                          {"name_ar": "زرارة بن أعين", "person_id": "n2"}],
           "chain_to": [{"name_ar": "محمد بن عيسى"}]}
    drop_himself(doc)
    assert [r["name_ar"] for r in doc["chain_from"]] == ["زرارة بن أعين"]
    assert [r["name_ar"] for r in doc["chain_to"]] == ["محمد بن عيسى"]


def test_a_reviewed_route_row_is_unlinked_or_turned():
    from relations_check import reviewed_routes
    doc = {"person_id": "n001232",
           "narrated_to": [{"name_ar": "عبد الله بن جعفر الحميري", "person_id": "n000597"}],
           "chain_from": [], "chain_to": [], "narrated_from": []}
    reviewed_routes(doc)
    assert not doc["narrated_to"][0].get("person_id")
    assert doc["narrated_to"][0]["name_ar"] == "عبد الله بن جعفر الحميري"
    doc = {"person_id": "n000250", "chain_from": [{"name_ar": "البزوفري", "person_id": "n015384"}],
           "chain_to": [], "narrated_from": [], "narrated_to": []}
    reviewed_routes(doc)
    assert not doc["chain_from"] and doc["chain_to"][0]["person_id"] == "n015384"


def test_a_reviewed_reading_drops_marks_and_links():
    import relations_check
    from relations_check import reviewed_routes
    relations_check.ROUTES = None
    doc = {"person_id": "n001068", "chain_from": [{"name_ar": "إبراهيم بن هاشم", "person_id": "n000034"}],
           "chain_to": [], "narrated_from": [], "narrated_to": []}
    reviewed_routes(doc)
    assert doc["chain_from"][0]["chain_doubt"] is True
    doc = {"person_id": "n001232", "chain_to": [{"name_ar": "إبراهيم بن هاشم", "person_id": "n000034"}],
           "chain_from": [], "narrated_from": [], "narrated_to": []}
    reviewed_routes(doc)
    assert doc["chain_to"] == []
    doc = {"person_id": "n000203", "chain_to": [{"name_ar": "محمد بن عبد الحميد"}],
           "chain_from": [], "narrated_from": [], "narrated_to": []}
    reviewed_routes(doc)
    assert doc["chain_to"][0]["person_id"] == "n000931" and doc["chain_to"][0]["narrations"] == 1


def test_a_bare_abu_basir_in_khoeis_lists_is_yahya():
    """al-Khoei: «أبا بصير عندما أطلق، فالمراد به هو: يحيى بن أبي القاسم»."""
    yahya = {"person_id": "n015052", "slug": "yahya-ibn-al-qasim", "display_ar": "يحيى بن القاسم",
             "display_en": "Yahya ibn al-Qasim"}
    khoei = ["معجم رجال الحديث"]
    doc = {"person_id": "n000183", "chain_to": [], "narrated_from": [], "narrated_to": [],
           "chain_from": [{"name_ar": "أبو بصير", "books_ar": khoei},
                          {"name_ar": "أبي بصير", "books_ar": khoei, "person_id": "n015051"},
                          {"name_ar": "أبو بصير", "books_ar": khoei, "person_id": "n000902"},
                          {"name_ar": "أبو بصير", "books_ar": ["تنقيح المقال"]},
                          {"name_ar": "أبو بصير الأسدي", "books_ar": khoei}]}
    rc.khoei_abu_basir(doc, {"n015052": yahya})
    assert [r.get("person_id") for r in doc["chain_from"]] == [
        "n015052", "n015052", "n000902", None, None]
    assert doc["chain_from"][0]["slug"] == "yahya-ibn-al-qasim"
    # his own page is left alone
    own = {"person_id": "n015052", "chain_from": [{"name_ar": "أبو بصير", "books_ar": khoei}]}
    rc.khoei_abu_basir(own, {"n015052": yahya})
    assert not own["chain_from"][0].get("person_id")


def test_the_extractions_hedges_are_not_names():
    for note in ("al-Shaykh al-Tusi (implied context)", "Abdullah (likely ibn Abbas or similar)",
                 "His brother", "Father"):
        assert rc.not_a_name({"name": note}), note
    for name in ("His son Muhammad", "Kulayb ibn Muawiya", "His father (Sa'id)"):
        assert not rc.not_a_name({"name": name}), name


def _routed(text, display, field, name, **row):
    doc = {"person_id": "n1", "display_ar": display, "entries": [{"text_ar": text}],
           field: [dict({"person_id": "n2", "name_ar": name, "stated": False}, **row)]}
    rc.route_only_rows(doc)
    return [r["name_ar"] for r in doc[field]]


def test_a_route_name_with_a_man_between_is_not_his_pupil():
    # Dāwūd b. al-Ḥuṣayn: the Fihrist route, quoted again by al-Khoei
    text = "داود بن الحصين. له كتاب، ورواه حميد بن زياد، عن القاسم بن إسماعيل القرشي، عنه."
    assert _routed(text, "داود بن الحصين", "chain_to", "حميد بن زياد") == []
    assert _routed(text, "داود بن الحصين", "chain_to", "القاسم بن إسماعيل القرشي") == [
        "القاسم بن إسماعيل القرشي"]


def test_a_teacher_two_links_up_his_own_line_is_not_his_teacher():
    text = "خليفة بن الصباح، روى عن أبيه، عن أبان بن عثمان الأحمر، عن أبي بصير، روى عنه الحسن بن علي."
    assert _routed(text, "خليفة بن الصباح", "chain_from", "أبان بن عثمان الأحمر") == []


def test_a_line_through_his_father_reaches_him():
    # «علي بن إبراهيم، عن أبيه، عن سيف»: «أبيه» is the page's man, so Sayf is beside him,
    # and nothing in the line says otherwise
    text = "روى الشيخ بسنده، عن علي بن إبراهيم، عن أبيه، عن سيف بن عميرة، عن سعد بن طريف. التهذيب"
    assert _routed(text, "إبراهيم بن هاشم", "chain_from", "سيف بن عميرة") == ["سيف بن عميرة"]


def test_a_line_that_never_reaches_him_says_nothing():
    text = "حدثني محمد بن عيسى، عن الحسن بن علي بن يقطين، عن إبراهيم بن أبي البلاد، قال: كنت أقود أبي"
    assert _routed(text, "أبان بن عثمان", "chain_to", "إبراهيم بن أبي البلاد") == ["إبراهيم بن أبي البلاد"]


def test_a_name_in_his_list_keeps_the_row():
    text = "روى عن أبي عبد الله، وروى عنه حميد بن زياد. ورواه حميد بن زياد، عن القاسم، عنه."
    assert _routed(text, "داود بن الحصين", "chain_to", "حميد بن زياد") == ["حميد بن زياد"]


def test_a_row_the_chains_confirm_is_not_read_against_the_entry():
    text = "ورواه حميد بن زياد، عن القاسم بن إسماعيل القرشي، عنه."
    assert _routed(text, "داود بن الحصين", "chain_to", "حميد بن زياد", narrations=3) == ["حميد بن زياد"]


def test_sahabi_before_an_imam_is_his_companion_not_the_prophets():
    from narrator_schema import imam_generations
    assert imam_generations("صحابي الباقر (Companion of al-Baqir)") == {5}
    assert imam_generations("صحابي") == {0}
    assert imam_generations("صحابي، من أصحاب الحسين") == {0, 3}


def test_a_route_row_the_chains_hold_apart_stays_to_be_shown_apart():
    # The chains hold the two together, never side by side: weigh_index_rows will show the
    # row apart with its count, so the route rule must not drop it first.
    text = "داود بن الحصين. له كتاب، ورواه حميد بن زياد، عن القاسم بن إسماعيل القرشي، عنه."
    doc = {"person_id": "n1", "display_ar": "داود بن الحصين", "entries": [{"text_ar": text}],
           "chain_to": [{"person_id": "n2", "name_ar": "حميد بن زياد", "stated": False}]}
    rc.route_only_rows(doc, {"together": {"n2": rc.APART_MARK}})
    assert [r["name_ar"] for r in doc["chain_to"]] == ["حميد بن زياد"]


def test_candidates_a_merge_made_one_man_decide_the_step():
    from restamp_chain_slugs import settle_merged_candidates
    source = {"chain_links": [],
              "chain_people": [{"p": "", "s": 5, "e": 9, "t": "x", "g": "", "o": "several",
                                "c": [{"p": "n1", "g": "a"}, {"p": "n1", "g": "a"}]},
                               {"p": "", "s": 20, "e": 25, "t": "y", "g": "", "o": "several",
                                "c": [{"p": "n2"}, {"p": "n3"}]}]}
    assert settle_merged_candidates(source, {"n1": "a"}) == 1
    first, second = source["chain_people"]
    assert first["p"] == "n1" and "c" not in first and source["chain_links"][0]["p"] == "n1"
    assert second["p"] == "" and len(second["c"]) == 2
