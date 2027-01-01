"""What the served chains add to a man's isnād lists, and how each row is counted.

Two rules are under test, and they differ because the evidence differs. A pairing a rijālī
index already prints is counted whichever way round the corpus has it and however few
times — the index is the support. A pairing no index names is counted only in the
direction the chains give it, and only once the corpus repeats it.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import isnad_neighbours  # noqa: E402
from index_people import attach_served  # noqa: E402


def table_for(*narrations):
    """Build the neighbour table off a stand-in corpus: each narration is a chain of ids."""
    def served(host, index):
        for chain in narrations:
            book, chain = chain if isinstance(chain[1], tuple) else (None, chain)
            yield [{"s": n, "p": who, "book": book} for n, who in enumerate(chain)]
    reading = isnad_neighbours._chains
    isnad_neighbours._chains = served
    try:
        table, _ = isnad_neighbours.build("http://es")
    finally:
        isnad_neighbours._chains = reading
    return table


def book_row(name, pid, book="Khoei"):
    return {"name": name, "name_ar": name, "person_id": pid, "slug": pid,
            "books": [book], "books_ar": [book], "kind": "chain",
            "stated": False, "unsaid": False}


def man(pid):
    return {"person_id": pid, "slug": pid, "display_en": pid, "display_ar": pid}


def test_beside_holds_a_pairing_the_corpus_has_only_once():
    table = table_for(("a", "b"))
    assert table["a"]["after"] == {}          # the floor holds for the direction
    assert table["a"]["beside"] == {"b": 1}   # and not for the pairing itself


def test_beside_counts_both_directions_as_one_pairing():
    table = table_for(("a", "b"), ("a", "b"), ("b", "a"))
    # Two one way and one the other is no direction at all: neither list prints him.
    assert table["a"]["after"] == {} and table["a"]["before"] == {}
    assert table["a"]["beside"] == {"b": 3}  # three chains stand them together, all the same


def test_the_imams_are_left_out_of_beside_too():
    table = table_for(("a", "i06"), ("a", "i06"), ("a", "b"))
    assert table["a"]["beside"] == {"b": 1}
    assert "i06" not in table["a"]["after"]


def test_a_book_row_takes_the_count_the_other_way_round():
    """The books put ʿAlī b. al-Ḥasan above Aḥmad; the corpus has him below, 51 times."""
    table = table_for(*[("a", "b")] * 51)
    doc = {"person_id": "b", "chain_from": [book_row("A", "a")], "chain_to": []}
    marked, placed = attach_served(doc, table["b"], {"a": man("a")})
    assert (marked, placed) == (1, 0)
    assert doc["chain_from"][0]["narrations"] == 51
    assert doc["chain_to"] == []              # not printed a second time


def test_a_book_row_takes_a_single_narration():
    table = table_for(("a", "b"))
    doc = {"person_id": "a", "chain_to": [book_row("B", "b")], "chain_from": []}
    marked, placed = attach_served(doc, table["a"], {"b": man("b")})
    assert (marked, placed) == (1, 0)
    assert doc["chain_to"][0]["narrations"] == 1


def test_a_man_no_book_names_still_needs_the_corpus_to_repeat_him():
    table = table_for(("a", "b"), ("a", "c"), ("a", "c"))
    doc = {"person_id": "a", "chain_from": [], "chain_to": []}
    marked, placed = attach_served(doc, table["a"], {"b": man("b"), "c": man("c")})
    assert (marked, placed) == (0, 1)
    # «a» is printed first, so «c» is the man he took from: a teacher, not a student.
    assert [(r["person_id"], r["narrations"]) for r in doc["chain_from"]] == [("c", 2)]
    assert doc["chain_to"] == []


def test_a_man_only_a_book_names_keeps_no_count_at_all():
    table = table_for(("a", "b"), ("a", "b"))
    doc = {"person_id": "a", "chain_from": [book_row("Z", "z")], "chain_to": []}
    marked, placed = attach_served(doc, table["a"], {"b": man("b"), "z": man("z")})
    assert "narrations" not in doc["chain_from"][0]
    assert placed == 1 and marked == 0


def test_the_headline_count_is_taken_again_after_the_corpus_rows_land():
    table = table_for(("a", "b"), ("a", "b"))
    doc = {"person_id": "a", "chain_from": [book_row("Z", "z")], "chain_to": [],
           "chain_only_count": 1}
    attach_served(doc, table["a"], {"b": man("b"), "z": man("z")})
    assert doc["chain_only_count"] == 2


def test_a_man_a_book_places_elsewhere_is_not_added_to_the_chains():
    """He is already named as a teacher; the isnād list does not print him again, and the
    book's row is where the chains' count goes (Ṣafwān's al-Ḥusayn b. Saʿīd, 2026-12-12)."""
    table = table_for(("a", "b"), ("a", "b"))
    doc = {"person_id": "a", "narrated_from": [book_row("B", "b")],
           "chain_from": [], "chain_to": []}
    marked, placed = attach_served(doc, table["a"], {"b": man("b")})
    assert (marked, placed) == (1, 0)
    assert doc["chain_from"] == [] and doc["chain_to"] == []
    assert doc["narrated_from"][0]["narrations"] == 2


def test_the_man_printed_after_him_is_his_teacher():
    """Ḥammād b. ʿĪsā is printed before Ḥarīz in every chain they share: Ḥarīz is his teacher."""
    table = table_for(*[("student", "hammad", "hariz")] * 3)
    doc = {"person_id": "hammad", "chain_from": [], "chain_to": []}
    attach_served(doc, table["hammad"], {"hariz": man("hariz"), "student": man("student")})
    assert [r["person_id"] for r in doc["chain_from"]] == ["hariz"]
    assert [r["person_id"] for r in doc["chain_to"]] == ["student"]


def joined_chain(*links):
    """A served chain whose spans say, each, whether the words before them join them on."""
    return [{"s": n, "p": who, "joined": glue} for n, (who, glue) in enumerate(links)]


def table_of(*narrations):
    def served(host, index):
        yield from narrations
    reading = isnad_neighbours._chains
    isnad_neighbours._chains = served
    try:
        table, _ = isnad_neighbours.build("http://es")
    finally:
        isnad_neighbours._chains = reading
    return table


def test_only_a_word_of_transmission_joins_two_men():
    joined = isnad_neighbours.joined
    for gap in ["عن", "، عن", "جميعاً عن", "، قَالَ: حَدَّثَنَا", "رضي الله عنه قال: حدثنا",
                "(رحمه الله)، قال: حدثنا", "رضي الله عنهما قالا حدثنا", ""]:
        assert joined(gap), gap
    # «و» joins two men who took from the same teacher, or two whole chains; the rest put a
    # man we could not name between them.
    for gap in ["، وَ", "وعن", "عن أحمد بن محمد عن", "عَنْ بَعْضِ أَصْحَابِهِ، عَنْ",
                "عمن ذكره عن", "عن رجل عن", "رفعه إلى", "عن أبيه عن"]:
        assert not joined(gap), gap


def test_parallel_chains_joined_by_wa_are_not_a_teacher_and_pupil():
    """«علي بن إبراهيم عن أبيه، ومحمد بن إسماعيل عن الفضل جميعاً عن ابن أبي عمير»."""
    # Ids are not to start with «i»: that prefix is the fourteen's.
    chain = joined_chain(("n_ali", True), ("n_father", True), ("n_ismail", False),
                         ("n_fadl", True), ("n_umayr", True))
    table = table_of(chain, chain)
    assert "n_ismail" not in table["n_father"]["after"]
    assert table["n_fadl"]["after"] == {"n_umayr": 2}
    assert table["n_ali"]["after"] == {"n_father": 2}


def test_a_pair_held_both_ways_round_is_printed_only_when_one_way_dominates():
    even = [joined_chain(("a", True), ("b", True))] * 3 + [joined_chain(("b", True), ("a", True))] * 2
    table = table_of(*even)
    assert "b" not in table["a"]["after"] and "b" not in table["a"]["before"]
    assert table["a"]["beside"] == {"b": 5}       # the pairing itself still counted
    lopsided = [joined_chain(("a", True), ("b", True))] * 6 + [joined_chain(("b", True), ("a", True))] * 2
    table = table_of(*lopsided)
    assert table["a"]["after"] == {"b": 6} and "b" not in table["a"]["before"]


def test_a_chain_al_istibsar_repeats_is_one_witness_to_the_direction():
    again = ("Al-Istibṣār", ("b", "a"))
    table = table_for(("a", "b"), ("a", "b"), ("a", "b"), ("b", "a"), again)
    assert table["a"]["after"] == {"b": 3} and table["b"]["before"] == {"a": 3}
    assert table["a"]["beside"] == {"b": 5}              # counted on the page all the same
    assert table["a"]["ahead_of"] == {"b": 3} and table["a"]["behind"] == {"b": 1}


def test_one_chain_and_its_repeat_are_not_two():
    table = table_for(("a", "b"), ("Al-Istibṣār", ("a", "b")))
    assert table["a"]["after"] == {} and table["a"]["beside"] == {"b": 2}


def test_a_pair_only_al_istibsar_holds_is_read_from_it():
    line = ("Al-Istibṣār", ("a", "b"))
    table = table_for(line, line)
    assert table["a"]["after"] == {"b": 2} and table["a"]["ahead_of"] == {"b": 2}


def split_chain(text, names, to, **shape):
    """A narration as the index holds it, and its links, from printed names and who took from whom."""
    people, at = [], 0
    for pid, name in names:
        at = text.index(name, at)
        people.append({"p": pid, "t": name, "s": at, "e": at + len(name)})
        at += len(name)
    source = {"arabic": text, "chain_people": people,
              "chain_shape": {"at": [p["s"] for p in people], "to": to, **shape}}
    return source, [dict(p) for p in people if p["p"]]


TWO_ROUTES = ("محمد بن يحيى عن أحمد بن محمد وعلي بن إبراهيم عن أبيه جميعا عن ابن محبوب عن هشام",
              [("yahya", "محمد بن يحيى"), ("ahmad", "أحمد بن محمد"), ("ali", "علي بن إبراهيم"),
               ("father", "أبيه"), ("mahbub", "ابن محبوب"), ("hisham", "هشام")],
              [[1], [4], [3], [4], [5], []])


def test_a_chain_that_splits_is_read_by_its_joins():
    steps, heads = isnad_neighbours.joins(*split_chain(*TWO_ROUTES))
    assert steps == [(0, 1), (1, 4), (2, 3), (3, 4), (4, 5)]
    assert heads == [2]                       # al-Kulaynī heard ʿAlī b. Ibrāhīm himself


def test_a_teacher_shared_by_two_routes_is_counted_for_both():
    source, links = split_chain(*TWO_ROUTES)
    links[0]["joins"] = isnad_neighbours.joins(source, links)
    reading, isnad_neighbours._chains = isnad_neighbours._chains, lambda h, i: [links, links]
    for n, link in enumerate(links):
        link["h"] = "one"
    try:
        table, _ = isnad_neighbours.build("http://es")
    finally:
        isnad_neighbours._chains = reading
    assert table["ahmad"]["after"] == {"mahbub": 2}
    assert table["father"]["after"] == {"mahbub": 2}
    assert "ali" not in table["ahmad"]["beside"]
    assert table["mahbub"]["before"] == {"ahmad": 2, "father": 2}


def test_joins_the_text_leaves_open_are_not_used():
    assert isnad_neighbours.joins(*split_chain(*TWO_ROUTES, unclear=[1])) is None


def test_a_shape_made_for_other_steps_is_not_used():
    source, links = split_chain(*TWO_ROUTES)
    source["chain_people"] = source["chain_people"][:4]
    assert isnad_neighbours.joins(source, links) is None


def test_a_raised_report_is_no_step():
    text = "محمد بن يحيى وعلي بن إبراهيم رفعه عن هشام"
    steps, _ = isnad_neighbours.joins(*split_chain(
        text, [("yahya", "محمد بن يحيى"), ("ali", "علي بن إبراهيم"), ("hisham", "هشام")], [[2], [2], []]))
    assert steps == []


def test_one_man_from_two_teachers():
    text = "ابن محبوب عن هشام وجميل عن زرارة"
    steps, heads = isnad_neighbours.joins(*split_chain(
        text, [("mahbub", "ابن محبوب"), ("hisham", "هشام"), ("jamil", "جميل"), ("zurara", "زرارة")],
        [[1, 2], [3], [3], []]))
    assert steps == [(0, 1), (0, 2), (1, 3), (2, 3)] and heads == []


def test_a_chain_printed_after_the_narration_is_read_by_itself():
    """«… عن هشام عن أبي بصير قال … . أحمد عن هشام عن أبي بصير مثله»: Abū Baṣīr took nothing from Aḥmad."""
    text = "علي عن هشام عن بصير قال كذا. أحمد عن هشام عن بصير مثله"
    source, links = split_chain(text, [("ali", "علي"), ("hisham", "هشام"), ("basir", "بصير")], [[1], [2], []])
    people = source["chain_people"]
    after, later = split_chain(text[text.index("أحمد"):], [("ahmad", "أحمد"), ("hisham", "هشام"), ("basir", "بصير")], [])
    for man in later:
        man.update(s=man["s"] + text.index("أحمد"), e=man["e"] + text.index("أحمد"))
    source = {"arabic": text, "chain_people": people, "chain_links": links + later, "chain_more": [{"people": later}]}
    halves = isnad_neighbours.parts(source)
    assert [[man["p"] for man in own] for _, own in halves] == [["ali", "hisham", "basir"], ["ahmad", "hisham", "basir"]]
    counted, chains = set(), [isnad_neighbours._spans(*half, "one") for half in halves]
    for chain in chains:
        chain[0]["counted"] = counted
    reading, isnad_neighbours._chains = isnad_neighbours._chains, lambda h, i: chains
    try:
        table, _ = isnad_neighbours.build("http://es", least=1)
    finally:
        isnad_neighbours._chains = reading
    assert table["hisham"]["before"] == {"ali": 1, "ahmad": 1}
    assert table["hisham"]["after"] == {"basir": 1}        # one narration, one witness
    assert "ahmad" not in table["basir"].get("after", {})
