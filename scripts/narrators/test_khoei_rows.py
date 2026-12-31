"""The rows of an al-Khoei page: one man once, Imams apart, relatives not led to a namesake."""
import unittest

import khoei_relations as K

KHOEI = {"books": ["Muʿjam Rijāl al-Ḥadīth"], "books_ar": ["معجم رجال الحديث"]}


def row(name, **more):
    return {"name": name, "name_ar": name, **KHOEI, **more}


class Rows(unittest.TestCase):
    def test_son_named_twice_is_one_row(self):
        doc = {"display_ar": "والد حماد", "narrated_to": [row("ابنه حماد")], "chain_to": [row("حماد")]}
        self.assertEqual(K.one_row_each(doc), 1)
        self.assertEqual(doc["chain_to"], [])

    def test_father_by_name_and_as_his_father(self):
        doc = {"display_ar": "أحمد بن علي بن يقطين", "narrated_from": [row("أبوه")],
               "chain_from": [row("علي بن يقطين", person_id="n1"), row("علي بن مهزيار")]}
        K.one_row_each(doc)
        self.assertEqual([r["name_ar"] for r in doc["chain_from"]], ["علي بن مهزيار"])
        self.assertEqual(doc["narrated_from"][0]["person_id"], "n1")

    def test_father_stands_in_the_entry_as_abihi(self):
        rows = [{**row("أبوه"), "stated": True}]
        held = lambda name, text: "absent"
        for text in ("بدر: روى عن أبيه، وروى عنه سعد.", "أخوا علي: رويا عن أبيهما، وروى عنهما علي."):
            self.assertEqual(len(K.tested(rows, "from", [text], held, *KHOEI["books"], *KHOEI["books_ar"])), 1)
        self.assertEqual(K.tested(rows, "from", ["بدر: روى عن سعد."], held, *KHOEI["books"], *KHOEI["books_ar"]), [])

    def test_two_brothers_under_one_heading(self):
        self.assertEqual(K.read("أخوا علي بن الحسن: رويا عن أبيهما، وروى عنهما علي بن الحسن أخوهما. التهذيب")[:2],
                         (["أبوه"], ["علي بن الحسن"]))

    def test_a_stated_name_is_added_once(self):
        docs = [{"person_id": "n1", "chain_from": []}]
        item = {"page": "n1", "side": "from", "name": "محمد بن علي", "his": "محمد بن علي", "do": "add"}
        K.rows_corrected(docs, [item])
        K.rows_corrected(docs, [item])
        self.assertEqual([r["name"] for r in docs[0]["chain_from"]], ["محمد بن علي"])

    def test_a_son_his_lineage_proves_keeps_his_page(self):
        docs = [{"person_id": "n1", "display_ar": "زرارة بن أعين", "narrated_to": [row("عبيد ابنه", person_id="n2"),
                                                                                    row("علي ابنه", person_id="n3")]},
                {"person_id": "n2", "display_ar": "عبيد بن زرارة بن أعين الشيباني"},
                {"person_id": "n3", "display_ar": "علي بن إدريس"}]
        K.links_corrected(docs, [])
        self.assertEqual([r.get("person_id") for r in docs[0]["narrated_to"]], ["n2", None])

    def test_one_man_twice_is_one_row(self):
        doc = {"narrated_to": [row("سعد", person_id="n1", narration_ids=["a"], narrations=1)],
               "chain_to": [row("سعد بن عبد الله", person_id="n1", narration_ids=["a", "b"], narrations=2), row("سعد")]}
        self.assertEqual(K.same_man_once(doc, False), 0)
        self.assertEqual(K.same_man_once(doc, True), 1)
        self.assertEqual((doc["narrated_to"][0]["narrations"], len(doc["chain_to"])), (2, 1))

    def test_two_men_stay_two(self):
        doc = {"display_ar": "س", "narrated_to": [row("محمد بن الحسين")], "chain_to": [row("محمد بن الحسن")]}
        self.assertEqual(K.one_row_each(doc), 0)

    def test_relative_is_not_led_to_a_namesake(self):
        docs = [{"person_id": "n9", "narrated_to": [row("ابنه علي", person_id="n2"), row("علي ابنه", person_id="n2"),
                                                    row("علي بن إدريس", person_id="n2")]}, {"person_id": "n2"}]
        self.assertEqual(K.links_corrected(docs, [])["relatives"], 2)
        self.assertEqual(docs[0]["narrated_to"][2]["person_id"], "n2")

    def test_relative_with_his_own_nasab_keeps_the_link(self):
        docs = [{"person_id": "n9", "chain_from": [row("أخيه جعفر بن عيسى بن يقطين", person_id="n2")]}]
        self.assertEqual(K.links_corrected(docs, [])["relatives"], 0)

    def test_imam_is_not_a_teacher_row(self):
        doc = {"entries": [{"text_ar": "س: روى عن أبي عبد الله عليه السلام."}], "chain_from": [row("أبي عبد الله")]}
        self.assertEqual(K.imams_apart(doc), 1)
        self.assertEqual(doc["imams_from"][0]["imam_id"], "i06")

    def test_kunya_alone_is_not_settled(self):
        doc = {"entries": [{"text_ar": "س: روى عن أبي جعفر عليه السلام."}], "chain_from": [row("أبي جعفر")]}
        K.imams_apart(doc)
        self.assertNotIn("imam_id", doc["imams_from"][0])

    def test_the_last_reading_adds_links_and_drops_what_it_names(self):
        him = {"person_id": "n2", "slug": "him", "display_ar": "هو", "display_en": "Him"}
        doc = {"person_id": "n1", "imams_from": [{"name_ar": "جعفر بن محمد الصادق", "imam_id": "i06"}],
               "narrated_from": [{"name_ar": "زيد", "person_id": "n9"}], "chain_from": [{"name_ar": None, "name": "Zayd"}]}
        joined = {"person_id": "n3", "moved_to": "n2"}
        counts = K.last_fixes([doc, him, joined], [
            {"page": "n1", "side": "imams", "name": "جعفر بن محمد الصادق", "do": "drop"},
            {"page": "n1", "side": "from", "name": "زيد", "do": "unlink"},
            {"page": "n1", "side": "from", "name": "Zayd", "do": "drop"},
            {"page": "n1", "side": "to", "name": "الصدوق", "do": "add", "link": "n3"},
            {"page": "n1", "side": "to", "name": "ابن بابويه", "do": "add", "link": "n2"},
            {"page": "n7", "side": "to", "name": "الصدوق", "do": "add"}])
        assert doc["imams_from"] == [] and doc["chain_from"] == []
        assert "person_id" not in doc["narrated_from"][0]
        assert [r["person_id"] for r in doc["chain_to"]] == ["n2"]
        assert counts == {"add": 1, "link": 0, "unlink": 1, "drop": 2, "fold": 0, "name": 0, "move": 0}



class ImamsHeard(unittest.TestCase):
    """An Imam al-Khoei lists as the man's own teacher is on the page."""

    @staticmethod
    def page(text, *ids, exceptions=()):
        import khoei_relations
        doc = {"person_id": "n1", "entries": [{"book": "khoei", "text_ar": text}],
               "imams_from": [{"imam_id": i, "name_ar": i} for i in ids]}
        khoei_relations.imams_heard([doc], exceptions)
        return [(r["name_ar"], r.get("imam_id")) for r in doc["imams_from"]][len(ids):]

    def test_a_shared_kunya_stays_as_a_name(self):
        self.assertEqual([("أبو جعفر", None)], self.page(
            "أبو خالد: روى عن أبي جعفر، وأبي عبد الله عليهما السلام، وعن حمران.", "i06"))

    def test_a_kunya_already_told_is_not_repeated(self):
        self.assertEqual([], self.page("فلان: روى عن أبي جعفر عليه السلام.", "i05"))

    def test_an_imam_heard_through_another_is_not_his_teacher(self):
        self.assertEqual([], self.page("فلان: روى عن رجل، عن أبي عبد الله عليه السلام، وروى عنه حماد."))
        self.assertEqual([], self.page("فلان: روى عن أبي عبد الله عليه السلام مرفوعا."))

    def test_an_entry_read_by_hand_wins(self):
        text = "فلان: روى عن الصادق عليه السلام."
        self.assertEqual([], self.page(text, exceptions=[{"page": "n1", "name": "الصادق"}]))
        self.assertEqual(["i10"], [i for _, i in self.page(
            text, exceptions=[{"page": "n1", "name": "الصادق", "imam": "i10"}])])

    def test_a_title_of_one_imam_leads_to_him(self):
        self.assertEqual(["i08"], [i for _, i in self.page("فلان: روى عن أبي الحسن الثاني عليه السلام.")])



class Passages(unittest.TestCase):
    def test_another_mans_words_are_taken_off_but_no_page_is_emptied(self):
        docs = [{"person_id": "a", "entries": [{"source_key": "x:1"}, {"source_key": "x:2"}]},
                {"person_id": "b", "entries": [{"source_key": "x:3"}]}]
        self.assertEqual(K.passages_off(docs, [{"entry": "x:1"}, {"entry": "x:3"}]), 1)
        self.assertEqual([[e["source_key"] for e in d["entries"]] for d in docs], [["x:2"], ["x:3"]])


class KunyasAndEnglish(unittest.TestCase):
    def page(self, text, rows, book="najashi"):
        return {"person_id": "n1", "entries": [{"book": book, "source_key": book + ":1", "text_ar": text}],
                "narrated_from": rows}

    def test_the_kunya_with_the_blessing_is_the_imam(self):
        doc = self.page("سعيد بن يسار روى عن أبي عبد الله وأبي الحسن عليهما السلام، ثقة.",
                        [{"name": "أبي الحسن", "name_ar": "أبي الحسن", "person_id": "n2", "books_ar": ["رجال النجاشي"]}])
        self.assertEqual(K.kunyas_of_imams([doc]), 1)
        self.assertEqual(doc["narrated_from"], [])
        self.assertEqual([(r["name_ar"], r.get("imam_id"), r["books_ar"]) for r in doc["imams_from"]],
                         [("أبو الحسن", None, ["رجال النجاشي"])])

    def test_the_kunya_without_it_stays_a_man(self):
        doc = self.page("فلان روى عن أبي الحسن، وروى عنه حماد.", [{"name": "أبي الحسن", "name_ar": "أبي الحسن"}])
        self.assertEqual(K.kunyas_of_imams([doc]), 0)
        self.assertEqual(len(doc["narrated_from"]), 1)

    def test_a_row_of_two_imams_is_two_and_a_client_is_a_man(self):
        doc = {"person_id": "n1", "imams_from": [{"name_ar": "موسى والرضا عليهما السلام"}, {"name_ar": "رجل عن فلان"},
                                                 {"name_ar": "معتب مولى الصادق"}]}
        K.imam_rows_put_right([doc], {"موسى والرضا عليهما السلام": {"imams": ["i07", "i08"]},
                                      "رجل عن فلان": {"drop": True}, "معتب مولى الصادق": {"man": True}})
        self.assertEqual([r["imam_id"] for r in doc["imams_from"]], ["i07", "i08"])
        self.assertEqual([(r["name_ar"], r["kind"]) for r in doc["chain_from"]], [("معتب مولى الصادق", "person")])

    def test_an_english_name_is_given_its_arabic_or_goes(self):
        doc = self.page("", [{"name": "Hisham al-Saydani"}, {"name": "Husayn bin Sa'id"},
                             {"name": "الحسين بن سعيد", "name_ar": "الحسين بن سعيد"}])
        counts = K.arabic_given([doc], [
            {"entry": "najashi:1", "side": "from", "name": "Hisham al-Saydani", "ar": "هشام الصيدناني"},
            {"entry": "najashi:1", "side": "from", "name": "Husayn bin Sa'id", "ar": "الحسين بن سعيد"}])
        self.assertEqual(counts, {"given": 1, "already there": 1})
        self.assertEqual([r["name_ar"] for r in doc["narrated_from"]], ["هشام الصيدناني", "الحسين بن سعيد"])


class OneRowAMan(unittest.TestCase):

    @staticmethod
    def rows(narrated, chain):
        import khoei_relations
        make = lambda l: [{"name": n, "name_ar": n, "person_id": p, "books_ar": [b]} for n, p, b in l]
        doc = {"person_id": "n1", "narrated_to": make(narrated), "chain_to": make(chain)}
        khoei_relations.one_row_a_man([doc])
        return [(r["name_ar"], r.get("person_id"), r["books_ar"]) for f in ("narrated_to", "chain_to") for r in doc[f]]

    def test_one_page_is_one_row_with_both_books(self):
        self.assertEqual([("الحسن بن محبوب", "n2", ["a", "b"])], self.rows(
            [("الحسن بن محبوب", "n2", "a")], [("ابن محبوب", "n2", "b")]))

    def test_a_full_name_without_a_link_joins_the_linked_one(self):
        self.assertEqual([("المفضل بن عمر", "n2", ["a", "b"])], self.rows(
            [("المفضل بن عمر", None, "a")], [("المفضل بن عمر", "n2", "b")]))

    def test_a_bare_kunya_is_not_joined_to_a_linked_one(self):
        self.assertEqual(2, len(self.rows([("أبو بصير", None, "a")], [("أبو بصير", "n2", "b")])))

    def test_one_name_led_to_two_men_stays_two(self):
        self.assertEqual(3, len(self.rows(
            [("محمد بن عجلان", None, "a")], [("محمد بن عجلان", "n2", "b"), ("محمد بن عجلان", "n3", "b")])))


class RelativesOnce(unittest.TestCase):
    ITEM = {"page": "n1", "side": "from", "name": "أبوه", "do": "link", "link": "n2",
            "why": "a relative named by kinship: by the lineage"}

    def test_said_by_a_book_as_his_father_and_seen_in_chains_by_name(self):
        father = {"person_id": "n2", "display_ar": "إبراهيم بن هاشم"}
        doc = {"person_id": "n1", "display_ar": "علي بن إبراهيم بن هاشم",
               "narrated_from": [row("أبوه", person_id="n2", stated=True, books_ar=["رجال النجاشي"])],
               "chain_from": [row("إبراهيم بن هاشم", person_id="n2", stated=False), row("صالح بن السندي", person_id="n3")]}
        self.assertEqual(1, K.relatives_once([doc, father], [self.ITEM]))
        self.assertEqual([("إبراهيم بن هاشم", True, ["معجم رجال الحديث", "رجال النجاشي"])],
                         [(r["name_ar"], r["stated"], r["books_ar"]) for r in doc["narrated_from"]])
        self.assertEqual(["صالح بن السندي"], [r["name_ar"] for r in doc["chain_from"]])

    def test_listed_once_stays_as_it_is(self):
        doc = {"person_id": "n1", "display_ar": "أحمد", "chain_from": [row("أبوه", person_id="n2")]}
        self.assertEqual(0, K.relatives_once([doc, {"person_id": "n2", "display_ar": "محمد"}], [self.ITEM]))
        self.assertEqual(["أبوه"], [r["name_ar"] for r in doc["chain_from"]])


class PageNamedByEntry(unittest.TestCase):
    def test_a_fix_finds_a_page_by_one_of_its_entries(self):
        page = {"person_id": "n77600", "entries": [{"source_key": "khoei:32244"}],
                "chain_to": [{"name": "عبد الله بن مسكان", "name_ar": "عبد الله بن مسكان"}]}
        K.last_fixes([page], [{"page": "khoei:32244", "side": "to", "name": "عبد الله بن مسكان", "do": "drop"}])
        self.assertEqual([], page["chain_to"])


class OthersNames(unittest.TestCase):
    def test_a_name_of_another_page_no_entry_of_his_gives(self):
        entry = lambda head, text: {"heading_ar": head, "text_ar": text}
        safatij = {"person_id": "n1", "display_ar": "إسحاق بن عبد الله", "display_en": "Ishaq ibn Abd Allah",
                   "names_ar": ["إسحاق بن عبد الله", "إسحاق بن عبد الله بن الحارث", "إسحاق بن عبد الله الكوفي",
                                "إسحاق بن عبد الله أبو السفاتج"],
                   "names_en": ["Ishaq ibn Abd Allah ibn al-Harith", "Abu al-Safatij"],
                   "entries": [entry("إسحاق بن عبد الله", "إسحاق بن عبد الله، أبو السفاتج الكوفي.")]}
        harith = {"person_id": "n2", "display_ar": "إسحاق بن عبد الله بن الحارث",
                  "display_en": "Ishaq ibn Abd Allah ibn al-Harith", "names_ar": ["إسحاق بن عبد الله بن الحارث"],
                  "entries": [entry("إسحاق بن عبد الله بن الحارث", "إسحاق بن عبد الله بن الحارث.")]}
        self.assertEqual(1, K.others_names_off([safatij, harith]))
        self.assertEqual(["إسحاق بن عبد الله", "إسحاق بن عبد الله الكوفي", "إسحاق بن عبد الله أبو السفاتج"],
                         safatij["names_ar"])
        self.assertEqual(["Abu al-Safatij"], safatij["names_en"])
        self.assertEqual(["إسحاق بن عبد الله بن الحارث"], harith["names_ar"])


class ANameTakenOffIsOffEverywhere(unittest.TestCase):
    def test_the_printed_list_and_the_search_follow(self):
        doc = {"person_id": "n1", "display_ar": "سمرة بن جندب", "names_ar": ["سمرة بن جندب", "ابن جندب"],
               "also_named": {"names": [{"ar": "هذا الصحابي النذل السفاك"}, {"ar": "ابن جندب"}],
                              "variant": [{"ar": "سمرة بن جندل"}]},
               "normalized_ar": ["ابن جندب", "سمرة بن جندل", "هذا الصحابي النذل السفاك"]}
        held = {"n1": ["سمرة بن جندب", "ابن جندب", "هذا الصحابي النذل السفاك", "سمرة بن جندل"]}
        self.assertEqual(K.names_off_everywhere([doc], held), 1)
        self.assertEqual([n["ar"] for n in doc["also_named"]["names"]], ["ابن جندب"])
        self.assertEqual(doc["normalized_ar"], ["ابن جندب", "سمرة بن جندل"])

    def test_a_name_awaiting_approval_stays(self):
        doc = {"person_id": "n1", "display_ar": "دينار", "names_ar": ["دينار"],
               "also_named": {"names": [{"ar": "دينار بن عمرو"}]}}
        held, waiting = {"n1": ["دينار", "دينار بن عمرو"]}, [{"page": "n1", "name": "دينار بن عمرو"}]
        self.assertEqual(K.names_off_everywhere([doc], held, waiting), 0)


class RemarksAreNoNames(unittest.TestCase):
    def test_a_remark_or_a_spelling_note_goes_and_the_names_stay(self):
        page = {"person_id": "n1", "display_ar": "سمرة بن جندب", "names_ar": [
            "سمرة بن جندب", "هذا الصحابي النذل السفاك", "الحسن-مكبّرا", "أحمد بن هلال العبرتائي الضعيف",
            "سفيان الثوري ليس", "ثقة الإسلام", "عيسى الضعيف", "هود بن قالون", "المتقدمين", "سمرة الفزاري"]}
        self.assertEqual(4, K.remarks_off([page, {"person_id": "n2", "moved_to": "n1"}]))
        self.assertEqual(["سمرة بن جندب", "ثقة الإسلام", "عيسى الضعيف", "هود بن قالون", "المتقدمين",
                          "سمرة الفزاري"], page["names_ar"])

    def test_the_lineage_before_a_remark_stays(self):
        page = {"person_id": "n1", "display_ar": "سليمان بن هارون",
                "names_ar": ["سليمان بن هارون", "سليمان بن هارون النخعي أبو داود يقال"]}
        self.assertEqual(1, K.remarks_off([page]))
        self.assertEqual(["سليمان بن هارون", "سليمان بن هارون النخعي أبو داود"], page["names_ar"])

    def test_the_heading_of_the_page_is_never_taken_off(self):
        page = {"person_id": "n1", "display_ar": "بشير النبال كان", "names_ar": ["بشير النبال كان"]}
        self.assertEqual(0, K.remarks_off([page]))


class JoinedEntriesBringTheirNames(unittest.TestCase):
    def test_every_entry_joined_since_the_release_is_listed(self):
        """An entry of al-Khoei put on an older book's page and not listed loses its teachers and pupils."""
        listed = K.joined_entries()
        for key in ("khoei:25995", "khoei:28268"):      # al-Talʿukbarī's man; Ibn Abī Laylā and his son
            self.assertIn(key, listed)


if __name__ == "__main__":
    unittest.main()
