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
