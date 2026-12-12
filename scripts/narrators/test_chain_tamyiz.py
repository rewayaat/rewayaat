"""Which Ḥammād a bare «حماد» is, from the full-name chains — and only where that is decisive."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import chain_tamyiz as tz  # noqa: E402

IBN_ABI_UMAYR, HALABI, HARIZ, IBRAHIM = "n000912", "n000921", "n000399", "n000034"


def span(t, p, joined=True, s=0):
    return {"t": t, "p": p, "s": s, "e": s + 1, "joined": joined}


def corpus(extra):
    # the books' own full-name chains: Ibn Abī ʿUmayr ← b. ʿUthmān ← al-Ḥalabī (12 times),
    # Ibrāhīm b. Hāshim ← b. ʿĪsā ← Ḥarīz (12 times)
    out = [(f"u{i}", [span("ابن أبي عمير", IBN_ABI_UMAYR, s=0), span("حماد بن عثمان", tz.UTHMAN, s=1),
                      span("الحلبي", HALABI, s=2)]) for i in range(12)]
    out += [(f"i{i}", [span("إبراهيم بن هاشم", IBRAHIM, s=0), span("حماد بن عيسى", tz.ISA, s=1),
                       span("حريز", HARIZ, s=2)]) for i in range(12)]
    return out + extra


def test_ibn_abi_umayr_from_a_bare_hammad_from_al_halabi_is_ibn_uthman():
    chain = ("x", [span("ابن أبي عمير", IBN_ABI_UMAYR, s=0), span("حماد", tz.ISA, s=1),
                   span("الحلبي", HALABI, s=2)])
    planned, _ = tz.moves(corpus([chain]))
    assert [(m["narration"], m["new"]) for m in planned] == [("x", tz.UTHMAN)]


def test_a_bare_hammad_from_hariz_stays_ibn_isa():
    chain = ("y", [span("إبراهيم بن هاشم", IBRAHIM, s=0), span("حماد", tz.ISA, s=1), span("حريز", HARIZ, s=2)])
    planned, kept = tz.moves(corpus([chain]))
    assert planned == [] and kept["evidence agrees with the link"] == 1


def test_a_co_narrator_joined_by_wa_is_no_evidence():
    """«ابن أبي عمير وحماد عن معاوية»: Ibn Abī ʿUmayr is not Ḥammād's pupil here."""
    chain = ("z", [span("ابن أبي عمير", IBN_ABI_UMAYR, s=0), span("حماد", tz.ISA, joined=False, s=1),
                   span("معاوية", "n001121", s=2)])
    planned, kept = tz.moves(corpus([chain]))
    assert planned == [] and kept["undecided, left as it is"] == 1


def test_thin_evidence_moves_nothing():
    thin = [(f"t{i}", [span("يونس", "n001232", s=0), span("حماد بن عثمان", tz.UTHMAN, s=1)]) for i in range(5)]
    chain = ("w", [span("يونس", "n001232", s=0), span("حماد", tz.ISA, s=1)])
    planned, _ = tz.moves(corpus(thin + [chain]))
    assert planned == []


def test_a_man_the_generations_rule_out_is_unlinked_when_no_one_else_is_decisive():
    """«إبراهيم بن هاشم عن محمد بن يحيى عن طلحة بن زيد»: al-ʿAṭṭār stands five links from the
    Imam, Ṭalḥa one; the two Kufans are both possible and neither is decisive."""
    attar, khazzaz, khathami, talha, imam = "n034836", "n000990", "n000989", "n000574", "i06"
    full = [(f"a{i}", [span("محمد بن يحيى العطار", attar, s=0)] +
             [span("x", f"n9{j}", s=j + 1) for j in range(4)] + [span("الصادق", imam, s=9)])
            for i in range(6)]
    full += [(f"k{i}", [span("محمد بن يحيى الخزاز", khazzaz, s=0), span("طلحة", talha, s=1),
                        span("الصادق", imam, s=2)]) for i in range(6)]
    full += [(f"t{i}", [span("محمد بن يحيى الخثعمي", khathami, s=0), span("طلحة بن زيد", talha, s=1),
                        span("الصادق", imam, s=2)]) for i in range(6)]
    chain = ("q", [span("إبراهيم", IBRAHIM, s=0), span("محمد بن يحيى", attar, s=1),
                   span("طلحة بن زيد", talha, s=2), span("الصادق", imam, s=3)])
    planned, _ = tz.moves(full + [chain])
    assert [(m["narration"], m["old"], m["new"]) for m in planned] == [("q", attar, None)]


def test_a_context_rule_unlinks_the_kafi_opening_misprint_and_spares_others():
    import chain_tamyiz as tz
    def chain(hid, first_compiler):
        return (hid, [{"s": 0, "e": 5, "t": "مُحَمَّدُ بْنُ الْحُسَيْنِ", "p": "n000923",
                       "book_compiler": "n001052", "compiler": first_compiler},
                      {"s": 9, "e": 15, "t": "سَهْلِ بْنِ زِيَادٍ", "p": "n000515", "book_compiler": "n001052"}])
    planned, _ = tz.moves([chain("k:1", "n001052")])
    assert [(m["old"], m["new"]) for m in planned] == [("n000923", None)]
    later = ("k:2", [{"s": 0, "e": 5, "t": "سَهْلُ بْنُ زِيَادٍ", "p": "n000515", "book_compiler": "n001052"},
                     {"s": 9, "e": 15, "t": "مُحَمَّدِ بْنِ الْحُسَيْنِ", "p": "n000923", "book_compiler": "n001052"}])
    planned, _ = tz.moves([later])
    assert not [m for m in planned if m["old"] == "n000923"]


def test_the_line_of_the_imams_and_a_man_taken_for_an_imam():
    import chain_tamyiz as tz
    line = ("k:1", [{"s": 0, "e": 3, "t": "علي بن موسى الرضا", "p": "i08"},
                    {"s": 9, "e": 12, "t": "موسى بن جعفر", "p": "n001101"},
                    {"s": 19, "e": 22, "t": "جعفر بن محمد", "p": "i06"},
                    {"s": 29, "e": 32, "t": "محمد بن علي", "p": "n000967"}])
    kafi = ("k:2", [{"s": 0, "e": 3, "t": "أَبِي عَبْدِ اللهِ", "p": "i06"},
                    {"s": 9, "e": 12, "t": "عَبْدِ الرَّحْمَنِ بْنِ مُحَمَّدٍ", "p": "n037869"}])
    planned = tz.imam_moves([line, kafi])
    assert sorted((m["narration"], m["old"], m["new"]) for m in planned) == [
        ("k:1", "n000967", "i05"), ("k:1", "n001101", "i07"), ("k:2", "i06", None)]


def test_his_father_prefixed_and_two_men_taken_for_imams():
    import chain_tamyiz as tz
    line = ("k:3", [{"s": 0, "e": 3, "t": "أبيه جعفر بن محمد", "p": "i06"},
                    {"s": 9, "e": 12, "t": "أبيه محمد بن علي", "p": "n000967"}])
    two = ("k:4", [{"s": 0, "e": 3, "t": "أبي عبد الله", "p": "i06"},
                   {"s": 9, "e": 12, "t": "أبيه", "p": "i05"},
                   {"s": 19, "e": 22, "t": "أحمد بن النضر", "p": "n000266"}])
    planned = tz.imam_moves([line, two])
    assert sorted((m["narration"], m["old"], m["new"]) for m in planned) == [
        ("k:3", "n000967", "i05"), ("k:4", "i05", None), ("k:4", "i06", None)]


def test_a_chain_head_anhu_goes_to_the_man_who_narrates_from_the_next():
    """«علي بن إبراهيم عن أبيه …» then «عنه عن صفوان»: Ibrāhīm b. Hāshim, al-Khoei's rule."""
    ali, safwan = "n000706", "n000250"
    chains = [(f"x:{i}", [span("إبراهيم بن هاشم", IBRAHIM, s=0), span("صفوان", safwan, s=1)])
              for i in range(6)]
    chains += [("Kafi:1", [span("علي بن إبراهيم", ali, s=0), span("أبيه", IBRAHIM, s=1),
                           span("ابن أبي عمير", IBN_ABI_UMAYR, s=2)]),
               ("Kafi:2", [span("عنه", ali, s=0), span("صفوان", safwan, s=1)])]
    moved = tz.anhu_moves(chains)
    assert [(m["narration"], m["old"], m["new"]) for m in moved] == [("Kafi:2", ali, IBRAHIM)]


def test_anhu_is_not_judged_past_an_unlinked_name():
    """«عنه عن أبيه عن حماد» (Kāfī 2:318): the man after «عنه» is not the next linked one."""
    ali = "n000706"
    chains = [(f"x:{i}", [span("ابن محبوب", "n001405", s=0), span("حماد", tz.ISA, s=1)])
              for i in range(6)]
    chains += [("Kafi:1", [span("علي بن إبراهيم", ali, s=0), span("ابن محبوب", "n001405", s=1)]),
               ("Kafi:2", [span("عنه", ali, s=0), span("حماد", tz.ISA, joined=False, s=1)])]
    assert tz.anhu_moves(chains) == []
