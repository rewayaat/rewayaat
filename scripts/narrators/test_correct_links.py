"""Tests for correct_links.py."""
import copy

from correct_links import apply_all


def link(person, start, **more):
    return {"p": person, "g": f"slug-{person}", "s": start, "e": start + 3, "t": "x", **more}


def narration(arabic, english):
    return {"chain_links": [link(p, s) for p, s in arabic],
            "chain_people": [link(p, s, k="name", o="chosen") for p, s in arabic],
            "chain_links_en": [link(p, s) for p, s in english]}


def people(source, field="chain_links"):
    return [entry["p"] for entry in source[field]]


def test_a_link_moves_in_all_three_fields():
    sources = {"a:1": narration([("n1", 0), ("n2", 9)], [("n1", 0), ("n2", 12)])}
    assert apply_all([{"from": "n1", "to": "n3", "slug": "three", "ids": ["a:1"]}], sources) == ["a:1"]
    for field in sources["a:1"]:
        assert people(sources["a:1"], field) == ["n3", "n2"]
        assert sources["a:1"][field][0]["g"] == "three"


def test_an_unlinked_name_stays_in_the_chain_without_a_page():
    sources = {"a:1": narration([("n1", 0), ("n2", 9)], [("n1", 0), ("n2", 12)])}
    apply_all([{"from": "n1", "to": None, "ids": ["a:1"]}], sources)
    assert people(sources["a:1"]) == people(sources["a:1"], "chain_links_en") == ["n2"]
    first = sources["a:1"]["chain_people"][0]
    assert (first["p"], first["g"], first["o"], first["t"]) == ("", "", "none", "x")


def test_two_corrections_in_one_narration_both_hold():
    sources = {"a:1": narration([("n1", 0), ("n2", 9)], [("n1", 0), ("n2", 12)])}
    items = [{"from": "n1", "to": "n3", "slug": "three", "ids": ["a:1"]}, {"from": "n2", "to": None, "ids": ["a:1"]}]
    assert apply_all(items, sources) == ["a:1"]
    assert people(sources["a:1"]) == ["n3"]
    assert apply_all(items, sources) == []


def test_a_man_named_twice_needs_a_place():
    sources = {"a:1": narration([("n1", 0), ("n2", 9), ("n1", 20)], [("n1", 0), ("n2", 12), ("n1", 30)])}
    item = {"from": "n1", "to": "n3", "slug": "three", "ids": ["a:1"]}
    try:
        apply_all([item], copy.deepcopy(sources))
    except SystemExit:
        pass
    else:
        raise AssertionError("a man named twice was corrected without saying which")
    apply_all([{**item, "at": {"a:1": 20}}], sources)
    for field in sources["a:1"]:
        assert people(sources["a:1"], field) == ["n1", "n2", "n3"]


def test_english_that_names_him_another_number_of_times_loses_his_links():
    sources = {"a:1": narration([("n1", 0), ("n1", 20)], [("n1", 0)])}
    apply_all([{"from": "n1", "to": "n3", "slug": "three", "ids": ["a:1"], "at": {"a:1": 20}}], sources)
    assert people(sources["a:1"]) == ["n1", "n3"]
    assert people(sources["a:1"], "chain_links_en") == []


def test_a_link_moved_to_an_imam_is_marked_as_one():
    sources = {"a:1": narration([("n1", 0)], [("n1", 0)])}
    sources["a:1"]["chain_people"][0]["k"] = "name"
    apply_all([{"from": "n1", "to": "i08", "slug": "ali-al-rida", "ids": ["a:1"]}], sources)
    assert sources["a:1"]["chain_people"][0]["k"] == "imam"
    assert "k" not in sources["a:1"]["chain_links"][0]
