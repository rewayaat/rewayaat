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


def test_a_man_named_again_outweighs_a_later_together():
    chain = ("حدثنا سعد عن أبان بن أبي عياش عن سليم بن قيس الهلالي، وحدثنا محمد بن الحسن عن الصفار "
             "عن يعقوب بن يزيد وإبراهيم بن هاشم جميعا عن أبان بن أبي عياش عن سليم بن قيس الهلالي")
    got = cs.read(chain, [], "Al-Khiṣāl", cs.Evidence())
    assert got["same"] == [[2, 8]] and got["to"][5] == [7] and got["to"][6] == [7]


def test_a_restarted_route_is_complete_before_it():
    got = cs.read("عن أبي عن سعد عن العلاء بن رزين. ورويته عن محمد بن الحسن عن الصفار عن صفوان", [], "", cs.Evidence())
    assert got["to"] == [[1], [2], [], [4], [5], []] and got["closed"] == [2] and not got["unclear"]


def test_a_genitive_can_belong_to_a_man_further_up():
    # al-Kulayni took from both the idda and Ali; the genitive does not put Ali beside Sahl.
    chain = "محمد بن يعقوب عن محمد بن إسماعيل عن الفضل بن شاذان وأبي علي الأشعري عن محمد بن عبد الجبار جميعا عن صفوان بن يحيى عن حماد"
    known = seen(("~محمد بن يعقوب", "~ابي علي الاشعري"))
    got = cs.read(chain, [], "Tahdhīb al-Aḥkām", known)
    assert got["to"] == [[1, 3], [2], [5], [4], [5], [6], []]
    assert cs.read(chain, [], "Tahdhīb al-Aḥkām", cs.Evidence())["unclear"]


def test_more_than_one_is_not_a_name():
    got = cs.read("سعد عن ابن أبي عمير عن غير واحد عن أبي عبد الله", [], "", cs.Evidence())
    assert got["form"] == "single" and len(got["steps"]) == 4


def test_ali_after_a_blessing_is_still_a_man():
    got = cs.read("سَهْلٌ عَنْ أَبِي عَبْدِ الله (عَلَيْهِ السَّلام) وَعَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ يُونُسَ", [], "", cs.Evidence())
    assert len(got["steps"]) == 4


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


def test_a_chain_that_ends_on_three_men():
    got = cs.read("حماد عن حريز عن زرارة وبكير ومحمد بن مسلم", [], "", cs.Evidence())
    assert got["to"] == [[1], [2, 3, 4], [], [], []] and got["form"] == "branched"


def test_his_father_is_not_the_other_mans():
    chain = "سهل بن زياد وعلي بن إبراهيم عن أبيه عن ابن محبوب عن علي بن رئاب"
    got = cs.read(chain, [], "Al-Kāfi", seen(("~سهل بن زياد", "~ابن محبوب")))
    assert got["to"] == [[3], [2], [3], [4], []] and not got["unclear"]
    assert cs.read(chain, [], "Al-Kāfi", cs.Evidence())["unclear"] == [0]


def test_their_father_is_the_father_of_both():
    got = cs.read("سعد عن يوسف بن محمد وعلي بن محمد عن أبويهما عن الحسن بن علي", [], "", cs.Evidence())
    assert got["to"] == [[1, 2], [3], [3], [4], []] and not got["unclear"]


def test_one_shaykh_in_two_routes_keeps_each_routes_teacher():
    chain = ("عن أبي عن سعد بن عبد الله والحميري جميعا عن أحمد بن محمد بن عيسى عن العلاء بن رزين. "
             "ورويته عن أبي عن سعد بن عبد الله عن صفوان بن يحيى عن العلاء بن رزين")
    got = cs.read(chain, [], "", cs.Evidence())
    assert got["to"] == [[1, 2], [3], [3], [4], [], [6], [7], [8], []]
    assert got["same"] == [[4, 8]]


def test_a_longer_nasab_is_not_the_same_man():
    assert not cs.one_man({"t": "أحمد بن محمد", "k": "name"}, {"t": "أحمد بن محمد بن أبي نصر", "k": "name"})
    assert cs.one_man({"t": "سلام بن عبد الله", "k": "name"}, {"t": "سلام بن عبد الله الهاشمي", "k": "name"})


def test_the_man_beside_a_pointer():
    for name in ("وأحمد", "وعلي بن عبد الله", "وأبوعروبة", "وأحمدبن إدريس", "والشيخ أبو بكر"):
        got = cs.read(f"عنه {name} جميعا عن ابن محبوب عن هشام بن سالم", [], "", cs.Evidence())
        assert got["to"] == [[2], [2], [3], []], name
        assert not got["steps"][1]["t"].startswith("و")


def test_a_blessing_with_his_family_is_not_ali():
    got = cs.read("سهل عن زيد عن النبي صلى الله عليه وعلى آله وسلم", [], "", cs.Evidence())
    assert len(got["steps"]) == 3


def test_and_he_had_told_me():
    got = cs.read("حدثنا محمد بن همام قال حدثني جعفر بن محمد عن محمد بن الحسين وقد حدثني عبد الله بن جعفر "
                  "عن أحمد بن محمد قالا جميعا حدثنا محمد بن سنان", [], "", cs.Evidence())
    assert got["to"] == [[1], [2], [5], [4], [5], []]


def test_the_question_is_not_a_man():
    got = cs.read("زرارة عن أبي عبد الله (عليه السلام) في البئر يبول فيها الصبي أو يصب فيها خمر", [], "", cs.Evidence())
    assert got["form"] == "single" and len(got["steps"]) == 2


def test_what_was_asked_is_not_part_of_the_chain():
    got = cs.read("و سأل محمد بن مسلم أبا جعفر عليه السلام : عن الرجل يؤذن و هو يمشي أو هو على ظهر الدابة",
                  [], "", cs.Evidence())
    assert got["form"] == "single" and len(got["steps"]) == 1
    got = cs.read("زرارة وبكير عن أبي عبد الله (عليه السلام) في علي وأبي بكر", [], "", cs.Evidence())
    assert got["to"] == [[2], [2], []] and len(got["text"]) == 2


def test_through_a_man_or_not():
    chain = "محمد بن يحيى عن علي بن الحسن أو عن رجل عن علي بن الحسن عن عمرو بن سعيد"
    got = cs.read(chain, [], "", cs.Evidence())
    assert got["to"] == [[1, 2], [4], [3], [4], []] and got["same"] == [[1, 3]]


def test_he_told_me_from_another():
    chain = "أخبرني الشيخ عن أبي جعفر عن يونس بن يعقوب وأخبرني عن أبي القاسم عن محمد بن يعقوب عن يونس بن يعقوب"
    got = cs.read(chain, [], "", cs.Evidence())
    assert got["to"][0] == [1, 3] and got["same"] == [[2, 5]]


def test_whose_uncle():
    chain = "أخبرنا الحسن بن عبد الله قال حدثنا الحسين بن شاكر قال حدثنا إسحاق بن حمزة وعمي قالا حدثنا عيسى بن موسى"
    assert cs.read(chain, [], "", cs.Evidence())["unclear"]


def test_a_by_name_is_not_a_second_man():
    got = cs.read("حدثنا علي بن محمد بن الحسن المعروف بابن مقبرة القزويني قال حدثنا سعد بن عبد الله", [], "", cs.Evidence())
    assert got["to"] == [[1], []] and got["form"] == "single"
    got = cs.read("الحسن بن علي عن داود بن أبي يزيد و هو داود بن فرقد عن زرارة", [], "", cs.Evidence())
    assert got["to"] == [[1], [2], []] and len(got["aka"]) == 1


def test_words_that_are_no_man_go_and_a_one_word_man_stays():
    chain = "علي عن أبيه عن هشيم وزاد فيه"
    people = [{"s": chain.index(w), "e": chain.index(w) + len(w), "t": w} for w in ("علي", "أبيه", "هشيم", "زاد فيه")]
    got = cs.read(chain, people, "", cs.Evidence())
    assert [s["t"] for s in got["steps"]] == ["علي", "أبيه", "هشيم"] and got["form"] == "single"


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
