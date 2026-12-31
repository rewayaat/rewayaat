"""Who took from whom in a chain that splits. Every case is a printed chain."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import chain_shape as cs  # noqa: E402

with open(os.path.join(HERE, "chain_shape_cases.json")) as handle:
    CASES = json.load(handle)


def read(name, evidence=None):
    case = CASES[name]
    return cs.read(case["chain"], case["people"], case["book"], evidence or cs.Evidence())


def names(result):
    return [cs.cm.bare(step["t"].split()[0]) for step in result["steps"]]


def seen(*pairs):
    evidence = cs.Evidence()
    for upper, lower in pairs:
        evidence.pairs[upper, lower] += 5
    return evidence


def test_three_pairs_in_a_row():
    assert read("faqih_5_238")["to"] == [[2, 3], [2, 3], [4, 5], [4, 5], [6], [6], []]


def test_two_routes_the_text_joins():
    got = read("kafi_5_1732")                      # «جميعا عن صفوان بن يحيى»
    assert got["to"][:4] == [[1], [4], [3], [4]] and not got["unclear"]


def test_two_routes_joined_on_evidence():
    # Ahmad b. Muhammad is known to take from Ibn Mahbub.
    got = read("kafi_2_12", seen(("n000220", "n001405")))
    assert got["to"] == [[1], [4], [3], [4], [5], [6], []]
    assert not got["unclear"]


def test_with_no_evidence_the_join_is_left_open():
    got = read("kafi_2_12")
    assert got["to"] == [[1], [], [3], [4], [5], [6], []]
    assert got["unclear"] == [1]


def test_a_route_that_repeats_a_man_follows_him():
    # Ibn Abi Umayr stands in both routes; Safwan is beside him in the second.
    got = read("kafi_4_1879", seen(("n000912", "n001121")))
    assert got["to"][:3] == [[1], [2], [7]]
    assert got["to"][3:7] == [[4], [5, 6], [7], [7]]


def test_a_man_printed_twice_does_not_narrate_from_himself():
    chain = "علي بن إبراهيم عن أبيه عن ابن أبي عمير ومحمد بن يحيى عن أحمد بن محمد جميعا عن ابن أبي عمير عن حماد"
    got = cs.read(chain.replace("ومحمد", "ومحمدُ"), [], "Al-Kāfi", cs.Evidence())
    assert got["same"] == [[2, 5]]
    assert got["to"] == [[1], [2], [6], [4], [5], [6], []]


def test_the_men_after_mithluhu_are_another_chain():
    got = cs.read("علي عن أبيه عن محمد بن علي مثله. علي بن إبراهيم عن أبيه عن حماد", [], "", cs.Evidence())
    assert got["to"] == [[1], [2], [], [4], [5], []] and got["closed"] == [2]


def test_two_men_stored_as_one_step_are_parted():
    got = read("istibsar_4_94", seen(("n067140", "~فضالة")))
    assert names(got) == ["عنه", "صفوان", "فضالة", "العلا", "محمد"]
    assert got["to"] == [[1, 2], [3], [3], [4], []]


def test_a_nisba_can_be_the_second_man():
    got = read("istibsar_4_457")
    assert got["to"][3] == [4, 5] and got["to"][4] == [6] and got["to"][5] == [6]


def test_and_others_is_a_step_beside_him():
    got = read("kafi_4_403")
    assert names(got)[:2] == ["محمد", "غيره"]
    assert got["to"][0] == [2] and got["to"][1] == [2]


def test_or_is_not_a_second_route():
    got = read("kafi_5_937")
    assert got["alt"] == [[4, 5]]
    assert got["to"][3] == [4, 5] and got["to"][4] == [6] and got["to"][5] == [6]


def test_brothers_share_the_step():
    got = read("numani_226")
    assert got["to"][1] == [2, 3] and got["to"][2] == [4] and got["to"][3] == [4]


def test_a_chain_that_ends_on_two_men():
    got = read("tahdhib_3_771")
    assert got["to"][-3:] == [[len(got["to"]) - 2, len(got["to"]) - 1], [], []]


def test_three_of_the_compilers_own_sources():
    got = read("kamil_690")
    assert got["to"][:3] == [[3], [3], [3]]


def test_a_straight_chain_is_not_branched():
    case = CASES["kafi_5_1732"]
    got = cs.read("محمد بن يحيى عن أحمد بن محمد عن ابن محبوب", [], case["book"], cs.Evidence())
    assert got["to"] == [[1], [2], []] and got["form"] == "single"


def test_every_shape_is_valid():
    for name in CASES:
        assert cs.faults(read(name)) == [], name
