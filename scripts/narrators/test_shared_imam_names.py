"""A kunya two Imams share is settled by a quoted scholar or left as the book has it."""
import shared_imam_names as s

ROSTER = [{"person_id": f"i{n:02d}", "display_en": f"Imam {n}", "display_ar": f"إمام {n}", "slug": f"imam-{n}"}
          for n in range(13)]
NAMES = [str(n) for n in range(13)]


def man(*imams, extra=()):
    rows = [{"name": f"Imam {n}", "name_ar": f"إمام {n}", "kind": "imam", "imam_id": f"i{n:02d}",
             "slug": f"imam-{n}", "books": ["B"], "books_ar": ["ب"]} for n in imams]
    return {"person_id": "n1", "entries": [{"source_key": "khoei:1", "text_ar": "روى عن الرضا عليه السلام"}],
            "imam_ordinals": [6], "life": {}, "imams_from": rows + list(extra)}


def run(doc, **item):
    s.apply([doc, *ROSTER], NAMES, NAMES, {"n1": {"source_keys": ["khoei:1"], "imams": [], **item}})
    return [(r.get("imam_id"), r["name"]) for r in doc["imams_from"]]


def test_the_scholars_imam_takes_the_row_and_the_strip():
    doc = man(6, 5)
    assert run(doc, shared=[5], imams=[9]) == [("i06", "Imam 6"), ("i09", "Imam 9")]
    assert doc["imam_ordinals"] == [6, 9] and doc["life"]["imams"] == ["6", "9"]


def test_nobody_says_so_no_imam_is_linked():
    doc = man(6, 7, 8)
    assert run(doc, shared=[7, 8]) == [("i06", "Imam 6"), (None, "Abū al-Ḥasan")]
    assert doc["imams_from"][1]["which_unsaid"] and doc["imam_ordinals"] == [6]


def test_a_row_still_in_the_kunya_joins_the_imam_named():
    bare = {"name": "أبو الحسن عليه السلام", "name_ar": "أبو الحسن عليه السلام", "kind": "imam", "books": ["C"]}
    doc = man(7, extra=[bare])
    assert run(doc, shared=[7, 8], imams=[8]) == [("i08", "Imam 8")]
    assert doc["imams_from"][0]["books"] == ["B", "C"]


def test_two_imams_named_leaves_the_row_in_the_books_words():
    doc = man(7)
    assert run(doc, shared=[7], imams=[7, 8]) == [(None, "Abū al-Ḥasan")]
    assert doc["imam_ordinals"] == [6, 7, 8]


def test_a_man_who_is_no_imam():
    doc = man(5)
    assert run(doc, shared=[5], not_an_imam={"name": "a man of Kufa", "name_ar": "رجل"}) == [(None, "a man of Kufa")]


def test_a_quotation_that_is_not_in_the_book_stops_the_build():
    quote = {"source_key": "khoei:1", "quote_ar": "روى عن الباقر"}
    try:
        run(man(5), shared=[5], imams=[5], quotes=[quote])
    except SystemExit:
        return
    raise AssertionError("the build went on")


def test_an_imam_the_entry_also_names_in_full_stays_beside_the_kunya():
    doc = man(7, 8)
    doc["imams_from"][1]["_by_his_words"] = True
    assert run(doc, shared=[7], named_too=[8]) == [(None, "Abū al-Ḥasan"), ("i08", "Imam 8")]
    assert doc["imams_from"][0]["which_unsaid"] and doc["imam_ordinals"] == [6, 8]


def bare(*names):
    return [{"name": n, "name_ar": n, "kind": "imam", "books": ["C"], "books_ar": ["ج"]} for n in names]


def run_two(doc, lines, **item):
    s.apply_two([doc, *ROSTER], NAMES, NAMES, {"n1": {"source_keys": ["khoei:1"], "lines": lines, **item}})
    return [(r.get("imam_id"), r["name"], r.get("name_shared")) for r in doc["imams_from"]]


def test_two_the_named_imam_joins_his_own_row_and_the_others_stay():
    doc = man(6, 7, 8, extra=bare("أبو الحسن", "أبو جعفر"))
    assert run_two(doc, {"أبو الحسن": 7, "أبو جعفر": "shared"}, quotes=[{"quote_ar": "ق"}]) == [
        ("i06", "Imam 6", None), ("i07", "Imam 7", None), ("i08", "Imam 8", None), (None, "أبو جعفر", True)]
    assert doc["imams_from"][1]["books"] == ["B", "C"] and doc["imam_ordinals"] == [6, 7]
    assert doc["imam_quotes"] == [{"quote_ar": "ق"}]


def test_two_only_the_bare_line_comes_off():
    doc = man(5, extra=bare("أبو جعفر", "أبو جعفر الثاني"))
    assert run_two(doc, {"أبو جعفر": "remove"}) == [("i05", "Imam 5", None), (None, "أبو جعفر الثاني", None)]
    assert doc["imam_ordinals"] == [6]


def test_two_an_unchecked_line_is_left_as_it_was():
    doc = man(6, extra=bare("أبو جعفر"))
    before = [dict(r) for r in doc["imams_from"]]
    run_two(doc, {"أبو جعفر": "unchecked"})
    assert doc["imams_from"] == before


def test_two_a_wrong_link_moves_and_the_entry_is_no_longer_placed():
    doc = man(9, extra=bare("أبو جعفر"))
    doc["entries"][0].update(under_imams=["al-Jawād"], generation="Companion of al-Jawad")
    assert run_two(doc, {"أبو جعفر": 5}, relink={"i09": "i05"}, not_placed=["khoei:1"]) == [("i05", "Imam 5", None)]
    assert doc["entries"][0]["under_imams"] == [] and doc["entries"][0]["generation"] is None
