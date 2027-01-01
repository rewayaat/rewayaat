"""The change to the served pages: only what the chains changed, and nothing put on them since lost."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "branching"))

from pages_patch import patch  # noqa: E402


def row(pid, name=None, books=(), **more):
    return {"person_id": pid, "name_ar": name or pid, "books": list(books), "slug": pid, **more}


def test_a_new_row_goes_on_and_a_correction_made_live_stays():
    live = {"chain_to": [row("a", slug="put-right"), row("live-only")], "chain_count": 12}
    change = patch(live, {"chain_to": [row("a")], "chain_count": 10},
                   {"chain_to": [row("a", narrations=3), row("b")], "chain_count": 11}, {"a": {"slug": "put-right"}})
    assert [r["person_id"] for r in change["chain_to"]] == ["a", "live-only", "b"]
    assert change["chain_to"][0]["slug"] == "put-right" and change["chain_to"][0]["narrations"] == 3
    assert change["chain_count"] == 13 and change["chain_only_count"] == 3


def test_a_row_the_books_print_keeps_its_link():
    linked, bare = row("a", "عمران بن موسى", ["Najashi"]), {"name_ar": "عمران بن موسى", "books": ["Najashi"]}
    assert patch({"narrated_to": [linked]}, {"narrated_to": [linked]}, {"narrated_to": [bare]}, {}) == {}


def test_a_bare_name_now_known_is_replaced():
    bare = {"name_ar": "صفوان", "books": ["Khoei"]}
    change = patch({"chain_to": [bare]}, {"chain_to": [bare]}, {"chain_to": [row("s", "صفوان", ["Khoei"])]}, {})
    assert [r["person_id"] for r in change["chain_to"]] == ["s"]


def test_a_difference_that_is_not_ours_changes_nothing():
    assert patch({"chain_to": [row("x")]}, {"chain_to": [row("a")]}, {"chain_to": [row("a")]}, {}) == {}
