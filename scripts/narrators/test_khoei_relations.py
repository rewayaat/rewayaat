"""khoei_relations: whom al-Khoei's own sentence says a man narrated from and to."""
import unittest

import khoei_relations as k


class Relations(unittest.TestCase):
    def read(self, text):
        return k.read(text)[:2]

    def test_name_behind_a_colon_or_in_brackets(self):
        self.assertEqual(self.read("سعد: روى عن درست، وروى عنه ابن أخيه: علي بن الحسن الطاطري، ذكره النجاشي.")[1],
                         ["علي بن الحسن الطاطري"])
        self.assertEqual(self.read("يحيى: روى عن زيد، وروى عنه إسحاق بن (محمد النخعي). الكافي")[1],
                         ["إسحاق بن محمد النخعي"])

    def test_list_runs_on_behind_several_imams(self):
        teachers, students = self.read(
            "محمد بن سليمان: وقع بهذا العنوان في إسناد كثير. فقد روى عن الرضا، وأبي جعفر، عليهما السلام، "
            "وعن أبي حمزة، وداود. وسماعة بن مهران. وروى عنه إبراهيم بن هاشم، وبكر بن صالح. الكافي")
        self.assertEqual(teachers, ["الرضا عليه السلام", "أبو جعفر عليه السلام", "أبو حمزة", "داود", "سماعة بن مهران"])
        self.assertEqual(students, ["إبراهيم بن هاشم", "بكر بن صالح"])

    def test_one_of_each_and_the_chain_above_is_not_his(self):
        self.assertEqual(self.read("عمر: روى عن خالد القلانسي، عن أبي عبد الله عليه السلام، وروى عنه "
                                   "عمرو بن عثمان الخزاز. الكافي: الجزء 2، باب الحلم 55، الحديث 9."),
                         (["خالد القلانسي"], ["عمرو بن عثمان الخزاز"]))

    def test_a_list(self):
        self.assertEqual(self.read("علي بن سعيد: فقد روى عن أبي عبد الله عليه السلام، وعن بكير بن أعين "
                                   "وزرارة، وسليمان الجعفري. وروى عنه سهل بن زياد، وهارون بن مسلم."),
                         (["أبو عبد الله عليه السلام", "بكير بن أعين", "زرارة", "سليمان الجعفري"],
                          ["سهل بن زياد", "هارون بن مسلم"]))

    def test_two_imams(self):
        self.assertEqual(self.read("زيد: روى عن أبي جعفر وأبي عبد الله عليهما السلام.")[0],
                         ["أبو جعفر عليه السلام", "أبو عبد الله عليه السلام"])

    def test_a_waw_of_the_name(self):
        self.assertEqual(self.read("زيد: روى عن معاوية بن وهب، وروى عنه أحمد بن وهيب.")[0], ["معاوية بن وهب"])

    def test_nobody_named(self):
        self.assertEqual(self.read("زيد: روى عن رجل، وروى عنه بعض أصحابه."), ([], []))
        self.assertEqual(self.read("زيد: روى عنه ابنه محمد.")[1], ["ابنه محمد"])

    def test_his_discussion_and_differing_copies(self):
        self.assertEqual(self.read("زيد: روى عن بكر. أقول: روى عن خالد بن سعيد."), (["بكر"], []))
        self.assertEqual(self.read("زيد: روى عن علي بن سعد، وفي الوافي عمر بدل علي بن سعد."), ([], []))

    def test_a_quotation_about_another_man(self):
        self.assertEqual(self.read('محمد بن سنان: قال الشيخ: " محمد بن زياد، كوفي، روى عنه محمد بن سنان ".'),
                         ([], []))

    def test_no_comma_and_a_bracketed_blessing(self):
        self.assertEqual(self.read("زيد: روى عن أبي عبد الله (عليه السلام) وروى عنه أبان بن عثمان. الكافي."),
                         (["أبو عبد الله عليه السلام"], ["أبان بن عثمان"]))

    def test_shared_headings_are_left_and_the_index_is_kept_apart(self):
        shared = k.statements("khoei:1", {}, "أحمد: روى عن بكر، وروى عنه سعد. وهو مشترك بين جماعة.")
        self.assertEqual([[(r["value"], r["key"]) for r in side] for side in shared], [[("بكر", None)], [("سعد", None)]])
        rows = k.statements("khoei:1", {}, "زيد: روى عن بكر، وروى عنه علي. وقع بهذا العنوان في إسناد عدة. روى عن خالد.")[0]
        self.assertEqual([(r["value"], r["key"]) for r in rows], [("بكر", "khoei:1"), ("خالد", None)])

    def test_a_servant_of_an_imam_is_not_the_imam(self):
        self.assertEqual(self.read("زيد: روى عن دلهاث مولى الرضا عليه السلام، وروى عنه أبيه علي بن يقطين."),
                         (["دلهاث"], ["علي بن يقطين"]))

    def test_brothers_named_with_their_father_once(self):
        self.assertEqual(self.read("زيد: روى عن الحسين والحسن ابني سعيد، وروى عنه بكر.")[0], [])
        self.assertEqual(self.read("زيد: روى عن بكر، والحسين، والحسن ابني سعيد.")[0], ["بكر"])

    def test_what_his_entry_does_not_bear_out(self):
        text = ["محمد بن الحسين: روى عمن حدثه، عن ربعي بن عبد الله، وروى عنه الحسين بن سعيد. الكافي."]
        self.assertFalse(k.bears_out("الحسين بن سعيد", "from", text))
        self.assertTrue(k.bears_out("الحسين بن سعيد", "to", text))
        text = ["زيد: روى عن أبيه، عن ربعي بن عبد الله، وروى عنه بكر. وروى عن علي بن سعد، وروى عنه خالد."]
        self.assertFalse(k.bears_out("ربعي بن عبد الله", "from", text))
        self.assertTrue(k.bears_out("علي بن سعد", "from", text))

    def test_the_pupils_printed_as_teachers(self):
        self.assertEqual(self.read("عنبسة: روى عن أبي حمزة، وجابر. وروى عن ابن سنان، وابن محبوب."),
                         (["أبو حمزة", "جابر"], []))

    def test_a_link_out_of_time_is_taken_off(self):
        docs = [{"person_id": "a", "entries": [{"book": "khoei"}], "imam_ordinals": [4],
                 "narrated_from": [{"name": "معاوية بن عمار", "person_id": "b"}]},
                {"person_id": "b", "entries": [{"book": "tusi"}], "imam_ordinals": [6]}]
        self.assertEqual(k.unlink_out_of_time(docs), 1)
        self.assertNotIn("person_id", docs[0]["narrated_from"][0])

    def test_a_man_listed_twice_is_one_row(self):
        doc = {"person_id": "a", "entries": [{"book": "khoei", "text_ar": "زيد: روى عن عمارة بن زيد، وروى عنه بكر بن علي."}],
               "narrated_from": [{"name": "عمارة بن زيد", "name_ar": "عمارة بن زيد", "books": ["M"], "books_ar": ["م"]}],
               "chain_from": [{"name": "Imara ibn Zayd", "name_ar": "عمارة ابن زيد", "books": ["T"], "books_ar": ["ت"],
                               "person_id": "p", "narrations": 2},
                              {"name": "بكر بن علي", "name_ar": "بكر بن علي", "books": ["T"], "books_ar": ["ت"]},
                              {"name": "خالد", "name_ar": "خالد", "books": [], "books_ar": [], "person_id": "q"}]}
        k.finish([doc])
        self.assertEqual([r["name"] for r in doc["chain_from"]], ["خالد"])
        self.assertEqual((doc["narrated_from"][0]["books"], doc["narrated_from"][0]["person_id"]), (["M", "T"], "p"))

    def test_two_pages_are_two_men(self):
        self.assertFalse(k._same_row({"name": "محمد بن علي", "person_id": "a"}, {"name": "محمد بن علي", "person_id": "b"}))

    def test_the_father_of_the_man_before_is_not_his_own(self):
        self.assertEqual(k.read("بدر: روى عن بكر، وروى أبو رافع، عن أبيه، عنه. التهذيب")[:2], (["بكر"], ["والد أبي رافع"]))
        self.assertEqual(k.read("بدر: روى عن بكر، وروى عنه أبوه. التهذيب")[:2], (["بكر"], ["أبوه"]))
        self.assertTrue(k.bears_out("والد أحمد", "to", ["بدر: وروى أحمد، عن أبيه، عنه."]))

    def test_a_shared_name_is_said_to_be_shared(self):
        doc = {"display_ar": "معمر", "blurb": "", "entries": [{"book": "khoei", "text_ar":
               "معمر: روى عن أبيه. أقول: معمر هذا مشترك بين جماعة، والتمييز إنما بالراوي والمروي عنه."}]}
        self.assertTrue(k.say_shared(doc))
        self.assertIn("told apart by", doc["blurb"])
        self.assertFalse(k.say_shared({"display_ar": "زيد", "entries": [{"book": "khoei", "text_ar": "زيد: ثقة."}]}))

    def test_a_woman_and_a_pupil_printed_first(self):
        self.assertEqual(k.read("أمامة بنت أبي العاص: روت عن علي عليه السلام، وروت عنها فاطمة بنت علي. الكافي")[:2],
                         (["علي عليه السلام"], ["فاطمة بنت علي"]))
        self.assertEqual(k.read("الحسن بن أبان: روى عن أبي بصير، وروى محمد بن إسحاق، عن عمرو، عنه. الكافي")[1],
                         ["عمرو"])
        self.assertEqual(k.read("يحيى بن بشار: روى الصدوق، عن الحسين بن أحمد رضي الله عنه. العيون")[1], [])
        self.assertEqual(k.read("الحارث: روى عن علي بن زيد، وروى عمرو بن أبي المقدام عمن حدثه عنه. الكافي")[1], [])

    def test_quoted_without_a_chain_is_no_pupil(self):
        self.assertEqual(k.read("عبد الله الصنعاني: روى عن جابر، وروى عنه سلام الجعفي. كامل")[1], ["سلام الجعفي"])
        self.assertEqual(k.read("ابن سيرين: روى عن أبي عبيدة، وروى عنه الصدوق مرسلا. الفقيه")[:2],
                         (["أبو عبيدة"], []))
        self.assertEqual(k.read("ميسر بن حفص: روى عنه الصدوق - قدس سره - مرسلا. الفقيه")[1], [])

    def test_his_father_is_kept(self):
        self.assertEqual(k.read("الحسن بن خفيف: روى عن أبيه، وروى عنه علي بن محمد. الكافي")[:2],
                         (["أبوه"], ["علي بن محمد"]))
        self.assertEqual(k._row_name({"name": "His Father", "name_ar": None}), "أبوه")

    def _man(self, pid, name, text, **lists):
        return dict({"person_id": pid, "slug": pid, "display_ar": name, "display_en": pid, "entries": [
            {"book": "khoei", "heading_ar": name, "text_ar": f"{name}: {text}"}]}, **lists)

    def test_the_word_shared_is_not_always_said_of_him(self):
        self.assertTrue(k.shared_by_many("الحسين بن عبد الله: روى عن أبيه. والحسين بن عبد الله مشترك بين جماعة."))
        self.assertTrue(k.shared_by_many("هاشم: روى عن أبيه. أقول: هاشم هذا، مشترك بين ابن البريد، وابن المثنى."))
        self.assertFalse(k.shared_by_many("جميل بن دراج: ثقة، وله ولمحمد بن حمران كتاب مشترك."))
        self.assertFalse(k.shared_by_many("زرارة بن أعين: أقول: محمد بن حمران مشترك بين الثقة وغير الثقة."))

    def test_named_back(self):
        def row(**more):
            return dict({"name_ar": "إبراهيم بن هاشم", "books_ar": ["معجم رجال الحديث"]}, **more)
        mine = self._man("a", "عثمان بن سعيد", "روى عنه إبراهيم بن هاشم.", narrated_to=[row()])
        his = self._man("b", "إبراهيم بن هاشم", "روى عن عثمان بن سعيد، وعثمان بن عيسى.")
        other = self._man("c", "إبراهيم بن هاشم", "من أصحاب الرضا عليه السلام.")
        k.named_back([mine, his, other])
        self.assertEqual(mine["narrated_to"][0]["person_id"], "b")
        mine["narrated_to"] = [row(person_id="c")]                     # linked to the wrong one
        k.named_back([mine, his, other])
        self.assertEqual(mine["narrated_to"][0]["person_id"], "b")
        mine["narrated_to"] = [row()]                                  # two name him back
        k.named_back([mine, his, self._man("c", "إبراهيم بن هاشم", "روى عن عثمان بن سعيد.")])
        self.assertNotIn("person_id", mine["narrated_to"][0])
        his = self._man("b", "إبراهيم بن هاشم", "روى عن عثمان بن سعيد. وهو مشترك بين جماعة.")
        mine["narrated_to"] = [row(person_id="c")]                     # he calls the name shared
        k.named_back([mine, his, other])
        self.assertNotIn("person_id", mine["narrated_to"][0])

    def test_an_imam_read_by_hand_needs_the_words(self):
        him = self._man("a", "عصان", "ممن أدرك أبا جعفر عليه السلام، وروى عنه.")
        self.assertEqual(k.imams_read([him], [{"page": "a", "imam": "i05", "words": "وروى عنه"}]), 1)
        with self.assertRaises(ValueError):
            k.imams_read([him], [{"page": "a", "imam": "i06", "words": "سمعت الصادق"}])


class EveryPageTest(unittest.TestCase):
    def test_an_imam_in_english_goes_with_the_imams(self):
        doc = {"narrated_from": [{"name": "al-Reza", "books": ["Al-Fihrist"]}, {"name": "Ali ibn Musa"}],
               "chain_to": [{"name": "Imam Ali (as his scribe)"}]}
        self.assertEqual(k.imams_in_english([doc]), 2)
        self.assertEqual([r["name"] for r in doc["narrated_from"]], ["Ali ibn Musa"])
        self.assertEqual([r["imam_id"] for r in doc["imams_from"]], ["i08"])
        self.assertEqual(doc["chain_to"], [])

    def test_the_second_abu_jafar_is_al_jawad_and_one_of_the_two_is_nobody(self):
        doc = {"chain_from": [{"name": "Abu Ja'far the Second (Imam al-Taqiy)"}, {"name": "Abu al-Hasan the First (AS)"},
                              {"name": "Abu al-Hasan the Third"}, {"name": "Ahadahuma (One of the two Imams)"},
                              {"name": "Amir al-Mu'minin"}, {"name": "Abu Ja'far al-'Awwar"}]}
        self.assertEqual(k.imams_in_english([doc]), 5)
        self.assertEqual([r["name"] for r in doc["chain_from"]], ["Abu Ja'far al-'Awwar"])
        self.assertEqual([r["imam_id"] for r in doc["imams_from"]], ["i09", "i07", "i10"])

    def test_a_name_twice_in_a_list_is_one_row(self):
        doc = {"chain_to": [{"name_ar": "ابن أذينة", "books": ["A"]}, {"name_ar": "ابن أذينة", "books": ["B"]},
                            {"name_ar": "ابن أذينة", "person_id": "n1"}, {"name_ar": "أحمد"}, {"name_ar": "أحمد"}]}
        self.assertEqual(k.one_name_once([doc]), 1)
        self.assertEqual(doc["chain_to"][0]["books"], ["A", "B"])
        self.assertEqual(len(doc["chain_to"]), 4)

    def test_a_full_name_twice_on_one_side_is_one_row_led_to_the_man(self):
        doc = {"narrated_from": [{"name_ar": "أخيه علي بن مهزيار", "books": ["A"]}],
               "chain_from": [{"name_ar": "علي بن مهزيار", "person_id": "n1", "books": ["B"]},
                              {"name_ar": "يونس بن عبد الرحمان"}, {"name_ar": "يونس بن عبد الرحمن", "person_id": "n2"},
                              {"name_ar": "الدهقان"}, {"name_ar": "الدهقان", "person_id": "n3"},
                              {"name_ar": "حماد بن زياد", "person_id": "n4"},
                              {"name_ar": "حماد بن زياد", "person_id": "n5"}, {"name_ar": "حماد بن زياد"}]}
        self.assertEqual(k.one_full_name_once([doc]), 2)
        self.assertEqual(doc["narrated_from"], [{"name_ar": "علي بن مهزيار", "person_id": "n1", "books": ["A", "B"]}])
        self.assertEqual([r.get("person_id") for r in doc["chain_from"]], ["n2", None, "n3", "n4", "n5", None])

    def test_an_imam_in_full_is_led_to_him_and_a_kunya_is_not(self):
        doc = {"imams_from": [{"name_ar": "النبي صلّى اللّه عليه و آله و سلّم"}, {"name_ar": "أبي جعفر (عليه السلام)"},
                              {"name_ar": "أبو جعفر عليه السلام"}, {"name_ar": "الرضا علي بن موسى عليه السلام"},
                              {"name_ar": "رجل من أصحاب رسول الله"}]}
        k.imam_rows([doc])
        self.assertEqual([r.get("imam_id") or r["name_ar"] for r in doc["imams_from"]],
                         ["i00", "أبو جعفر", "i08", "رجل من أصحاب رسول الله"])

    def test_a_father_in_two_cases_is_one_row_unless_led_to_two_men(self):
        doc = {"chain_from": [{"name_ar": "أبيه", "books": ["A"]}, {"name_ar": "أبوه", "books": ["B"], "person_id": "n1"},
                              {"name_ar": "أبيه", "person_id": "n2"}]}
        self.assertEqual(k.one_father([doc]), 1)
        self.assertEqual([(r["name_ar"], r["person_id"]) for r in doc["chain_from"]], [("أبوه", "n1"), ("أبوه", "n2")])
        self.assertEqual(doc["chain_from"][0]["books"], ["A", "B"])

    def test_a_row_is_moved_to_the_side_the_book_puts_it_on(self):
        doc = {"person_id": "n1", "entries": [], "chain_from": [], "chain_to": [{"name": "x", "name_ar": "محمد بن العيص"}]}
        k.last_fixes([doc], [{"page": "n1", "side": "to", "name": "محمد بن العيص", "do": "move"}])
        self.assertEqual(([], ["محمد بن العيص"]), (doc["chain_to"], [r["name_ar"] for r in doc["chain_from"]]))

    def test_a_sons_name_is_not_among_his_fathers(self):
        page = {"person_id": "n1", "names_ar": ["المستنير", "محمد ابنه"], "also_named": {"names": [{"ar": "محمد ابنه"}], "variant": []}}
        self.assertEqual(1, k.relatives_names_off([page], [{"page": "n1", "name": "محمد ابنه"}]))
        self.assertEqual((["المستنير"], {"names": [], "variant": []}), (page["names_ar"], page["also_named"]))

    def test_a_row_under_two_mens_names_is_two_rows(self):
        his = {"person_id": "n2", "slug": "s2", "display_ar": "رفاعة بن موسى"}
        page = {"person_id": "n1", "narrated_from": [], "chain_from": [
            {"name_ar": "رفاعة", "spellings_ar": ["رفاعة", "الرفاعي"], "person_id": "n3", "books_ar": ["ب"]}]}
        item = {"page": "n1", "side": "from", "name": "رفاعة", "stays": "الرفاعي", "link": "n2"}
        self.assertEqual(1, k.two_men_apart([page, his], [item]))
        self.assertEqual([("الرفاعي", "n3"), ("رفاعة", "n2")],
                         [(r["name_ar"], r["person_id"]) for r in page["chain_from"]])
        self.assertEqual(0, k.two_men_apart([page, his], [item]))

    def test_names_an_older_page_lacked_come_as_he_gives_them(self):
        missed = {"khoei:7": {"from": [["حريز", True], ["زرارة بن أعين", False]]}}
        teachers, pupils = k.names_missed("khoei:7", missed)
        self.assertEqual([("حريز", "khoei:7"), ("زرارة بن أعين", None)], [(t["value"], t["key"]) for t in teachers])
        self.assertEqual([], pupils)
        self.assertEqual(([], []), k.names_missed("khoei:8", missed))

    def test_a_row_another_book_also_gives_is_left_when_one_book_was_read(self):
        doc = {"person_id": "n1", "chain_to": [{"name_ar": "حماد", "books_ar": ["تنقيح المقال"]},
                                               {"name_ar": "أبان", "books_ar": ["رجال النجاشي", "تنقيح المقال"]}]}
        k.last_fixes([doc], [{"page": "n1", "side": "to", "name": n, "do": "drop"} for n in ("حماد", "أبان")], "تنقيح المقال")
        self.assertEqual(["أبان"], [r["name_ar"] for r in doc["chain_to"]])

    def test_a_bare_name_that_begins_two_men_is_neither(self):
        doc = {"person_id": "n1", "entries": [{"book": "khoei"}], "chain_from": [
            {"name": "عبد الله", "name_ar": "عبد الله", "person_id": "n9", "spellings_ar": ["عبد الله", "عبد الله بن أحمد النهيكي"]},
            {"name": "عبد الله بن سنان", "name_ar": "عبد الله بن سنان", "person_id": "n8"}]}
        self.assertEqual(1, k.bare_names_apart([doc]))
        self.assertEqual([("عبد الله بن أحمد النهيكي", "n9"), ("عبد الله بن سنان", "n8"), ("عبد الله", None)],
                         [(r["name_ar"], r.get("person_id")) for r in doc["chain_from"]])

    def test_the_tanqihs_second_row_for_a_man_is_joined_to_the_first(self):
        rows = lambda: {"chain_to": [{"name_ar": "الصدوق", "person_id": "n1", "books_ar": ["معجم رجال الحديث"]},
                                     {"name_ar": "الشيخ الصدوق", "person_id": "n1", "books_ar": ["تنقيح المقال"]}]}
        doc, older = {**rows(), "entries": [{"book": "khoei"}]}, {**rows(), "entries": [{"book": "najashi"}]}
        self.assertEqual(k.tanqih_row_joined([doc, older]), 1)
        self.assertEqual(doc["chain_to"][0]["books_ar"], ["معجم رجال الحديث", "تنقيح المقال"])
        self.assertEqual(len(older["chain_to"]), 2)

    def test_an_imams_title_goes_with_the_imams(self):
        doc = {"person_id": "n1", "chain_from": [{"name_ar": "صاحب الدار"}]}
        k.last_fixes([doc], [{"page": "n1", "side": "from", "name": "صاحب الدار", "do": "drop"},
                             {"page": "n1", "side": "imams", "name": "صاحب الدار عليه السلام", "do": "add"}])
        self.assertEqual(doc["chain_from"], [])
        self.assertEqual([r["name_ar"] for r in doc["imams_from"]], ["صاحب الدار"])

    def test_a_name_stands_in_its_own_case_and_on_one_row(self):
        doc = {"person_id": "n1", "entries": [{"book": "khoei"}], "chain_from": [
            {"name_ar": "أبي بصير"}, {"name_ar": "أبي بن كعب"}, {"name_ar": "أبيه محمد"},
            {"name_ar": "الحسن بن زيد", "spellings_ar": ["الحسن بن زيد", "الحسين بن زيد", "أبو عبد الله عليه السلام"]},
            {"name_ar": "الحسين بن زيد"}]}
        k.names_tidied([doc])
        self.assertEqual([r["name_ar"] for r in doc["chain_from"][:3]], ["أبو بصير", "أبي بن كعب", "أبوه محمد"])
        self.assertEqual(doc["chain_from"][3]["spellings_ar"], ["الحسن بن زيد"])


class ReadsOn(unittest.TestCase):
    """Whole lists lost to a remark, a title or a misplaced stop."""

    def test_reads_on_after_a_remark(self):
        text = ("السندي: روى عن أبان، وروى عنه حماد. الكافي: الحديث 1. أقول: في بعض النسخ السدوسي بدل السندي. "
                "وروى عن الفضيل بن يسار، وروى عنه علي بن الحسن بن فضال. التهذيب: الحديث 9.")
        teachers, students, _ = k.read(text)
        self.assertIn("الفضيل بن يسار", teachers)
        self.assertIn("علي بن الحسن بن فضال", students)

    def test_a_remark_about_another_man_stays_out(self):
        text = ("سعد: روى عن أبان، وروى عنه حماد. أقول: هو غير سعد بن علي، فقد روى عنه النجاشي بواسطتين. "
                "وروى عنه سلمة على ما تقدم.")
        teachers, students, _ = k.read(text)
        self.assertEqual((teachers, students), (["أبان"], ["حماد"]))

    def test_the_faqih_among_the_imams_does_not_end_the_list(self):
        text = ("سليمان بن جعفر: وقع بهذا العنوان في إسناد جملة من الروايات. فقد روى عن أبي عبد الله، والفقيه، "
                "وأبي الحسن الرضا، عليهم السلام. وعن إسحاق صاحب الحيتان، وهشام بن سالم. وروى عنه بكر بن صالح.")
        self.assertIn("هشام بن سالم", k.read(text)[0])

    def test_stops_the_print_misplaced(self):
        text = ("الفضل: وقع بهذا العنوان في إسناد جملة من الروايات تبلغ تسعة عشر موردا فقد روى عن حماد بن عيسى، "
                "وصفوان. وروى عنه: أبان بن عثمان، وموسى بن بكر.")
        self.assertEqual(k.read(text)[:2], (["حماد بن عيسى", "صفوان"], ["أبان بن عثمان", "موسى بن بكر"]))


class ListsRunOn(unittest.TestCase):
    """The great shared headings, whose lists had broken off half way."""

    INDEX = "فلان: وقع بهذا العنوان في إسناد كثير من الروايات. فقد روى عن {}. وروى عنه {}. اختلاف الكتب"

    def both(self, teachers, pupils):
        return k.read(self.INDEX.format(teachers, pupils))[:2]

    def test_a_man_whose_name_opens_like_a_stop_word(self):
        said = self.both("عمرو بن شمر، وعنبسة، وفيض بن المختار، وقدامة بن زائدة، ومحمد بن عطية", "أبان، وعدي بن حجر، والوشاء")
        self.assertEqual(said[0], ["عمرو بن شمر", "عنبسة", "فيض بن المختار", "قدامة بن زائدة", "محمد بن عطية"])
        self.assertEqual(said[1], ["أبان", "عدي بن حجر", "الوشاء"])

    def test_a_pupil_who_heard_through_his_father(self):
        said = self.both("زرارة، وأبان", "أبو جعفر، عن أبيه، وأبو جميلة، والقاسم بن يحيى، عن جده عنه، ومالك")
        self.assertEqual(said[1], ["والد أبي جعفر", "أبو جميلة", "جد القاسم بن يحيى", "مالك"])

    def test_a_stray_comma_and_a_nephew(self):
        said = self.both("زرارة، وأبان", "الحسن، والحسين، بن سعيد، وعمر بن علي، ابن أخيه، وموسى بن القاسم")
        self.assertEqual(said[1], ["الحسن", "الحسين بن سعيد", "عمر بن علي", "موسى بن القاسم"])

    def test_an_index_behind_a_stray_quotation_mark_and_with_counts(self):
        text = ('فلان: قال النجاشي: " ثقة، له كتاب. أقول: طريقه صحيح. طبقته في الحديث وقع بعنوان فلان بن فلان في إسناد كثير من الروايات، '
                'تبلغ تسعين موردا. فقد روى عن أبي جميلة - ورواياته عنه تبلغ ستين موردا -، وعثمان بن عيسى، (ورواياته عنه تبلغ مائة '
                'موردا)، والعلاء بن رزين. وروى عنه أحمد بن محمد. وأيوب بن نوح، وسعد، عن عدة من أصحابه، عنه، والبرقي. اختلاف الكتب روى الشيخ بسنده، عن زيد.')
        said = k.read(text)[:2]
        self.assertEqual(said[0], ["أبو جميلة", "عثمان بن عيسى", "العلاء بن رزين"])
        self.assertEqual(said[1], ["أحمد بن محمد", "أيوب بن نوح", "البرقي"])

    def test_his_pupils_where_the_print_lost_the_ha(self):
        said = k.read(self.INDEX.format("زرارة، وأبان، وأخيه", "ابن فضال، والوشاء").replace("عنه", "عن"))[:2]
        self.assertEqual(said[1], ["ابن فضال", "الوشاء"])

    def test_the_pupils_open_behind_a_comma(self):
        said = k.read(self.INDEX.format("زرارة، وأبان", "حريز، وحماد").replace(". وروى عنه", "، وروى عنه"))[:2]
        self.assertEqual(said, (["زرارة", "أبان"], ["حريز", "حماد"]))

    def test_one_chain_still_ends_at_the_man_above(self):
        self.assertEqual(k.read("فلان: روى عن أحمد، عن أبيه، وروى عنه محمد بن يحيى.")[:2], (["أحمد"], ["محمد بن يحيى"]))

    def test_man_keeps_his_name_when_an_imams_kunya_was_folded_into_his_row(self):
        text = "ابن سنان: روى عن أبي الحسن عليه السلام، وعن معاوية بن عمار، وروى عنه يونس. الكافي"
        doc = {"entries": [{"book": "khoei", "text_ar": text}], "chain_from": [
            {"name": "أبو الحسن", "name_ar": "أبو الحسن", "person_id": "n1", "books_ar": ["معجم رجال الحديث"],
             "spellings_ar": ["أبي الحسن", "معاوية بن عمار"]}]}
        k.imams_apart(doc)
        self.assertEqual([(r["name_ar"], r["person_id"]) for r in doc["chain_from"]], [("معاوية بن عمار", "n1")])


if __name__ == "__main__":
    unittest.main()
