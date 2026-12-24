#!/usr/bin/env python3
"""Which Ḥammād a bare «حماد» in a chain is — read from the books' own chains, then stamped.

The resolver gave every bare «حماد» to Ḥammād b. ʿĪsā: 578 links, not one to Ḥammād b.
ʿUthmān. Where the books write the name in full the two are easy to tell apart: Ibn Abī ʿUmayr
takes from «حماد بن عثمان» 121 times and from «حماد بن عيسى» 5; «حماد بن عيسى» takes from Ḥarīz
235 times and «حماد بن عثمان» never. So a bare «حماد» is scored by the neighbours it actually has
— the man who took from him and the man he took from — against those full-name counts, and moved
only where the evidence is decisive. An Imam beside him is no evidence (both Ḥammāds narrate
from al-Ṣādiq), and a neighbour joined by «و» is a co-narrator, not a teacher or pupil.

Measured before it was allowed to write (2026-12-05): on 50 links labelled by a reader it fixed
28 of the 30 wrong, broke none of the 17 right, and left the 3 undecidable alone; a neutral
reader agreed with 30 of 30 further moves; three parallel narrations naming the man in full all
agreed. It moves about 310 links, all from b. ʿĪsā to b. ʿUthmān.

It writes the man's id and slug in `chain_links` and `chain_people` for the span, and in
`chain_links_en` for the matching English span where the two line up one to one — otherwise the
English is left and the narration is listed. Nothing else in the narration is touched. Every
move is written to the change log; the log is the record and, read backwards, the rollback.

The index is the record of what is served (restamp_chain_slugs.py writes to it the same way),
so this runs on the index, and chain_links_load.py runs it again after any reload.

Usage:
    python3 scripts/narrators/chain_tamyiz.py --es-host http://localhost:9202            # dry run
    python3 scripts/narrators/chain_tamyiz.py --es-host http://localhost:9202 --live --log moves.json
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from isnad_neighbours import _locate, joined  # noqa: E402
from narrator_schema import normalize_arabic  # noqa: E402

HADITH = "rewayaat_hadith"
NARRATORS = "rewayaat_narrators"
ISA, UTHMAN = "n000394", "n000395"
FULL = {"حماد بن عيسي": ISA, "حماد بن عثمان": UTHMAN}
BARE = {"حماد", "وحماد"}

# Every bare name the books share between men, with the men it may be and the full forms that
# name each one alone. A bare span is scored by its neighbours against each man's full-name
# chains, as «حماد» always was. Only a span linked to one of the listed men is ever moved, and
# only to another of them. A man with no full form here (Bundufar is never named in full in
# these books) can only be reached by an OPENING rule.
NAMES = {
    "حماد": {ISA: ["حماد بن عيسي"], UTHMAN: ["حماد بن عثمان"]},
    # al-ʿAṭṭār, al-Kulaynī's and Ibn Qūlawayh's shaykh in Qum, against the two Kufan
    # Muḥammad b. Yaḥyās of al-Ṣādiq's time, whom Aḥmad b. Muḥammad hears from in mid-chain
    # («محمد بن يحيى عن طلحة بن زيد»).
    "محمد بن يحيي": {"n034836": ["محمد بن يحيي العطار"], "n000990": ["محمد بن يحيي الخزاز"],
                      "n000989": ["محمد بن يحيي الخثعمي"]},
    "محمد بن اسماعيل": {"n000919": ["محمد بن اسماعيل بن بزيع"],
                         "n000940": ["محمد بن اسماعيل البرمكي"], "n038633": []},
    "الحلبي": {"n000637": ["عبيد الله بن علي الحلبي", "عبيد الله الحلبي", "عبد الله بن علي الحلبي"],
               "n000910": ["محمد الحلبي", "محمد بن علي الحلبي"],
               "n001224": ["يحيي الحلبي", "يحيي بن عمران الحلبي"],
               "n000267": ["احمد بن عمر الحلبي"], "n007170": ["عمران الحلبي", "عمران بن علي الحلبي"]},
    # al-Washshāʾ is also «الخزاز» and «ابن بنت الياس» (al-Najāshī 79).
    "الحسن بن علي": {"n000093": ["الحسن بن علي الوشاء", "الحسن بن علي الخزاز", "الحسن بن علي بن زياد",
                                  "الحسن بن علي بن بنت الياس"],
                      "n000085": ["الحسن بن علي بن فضال"], "n000086": ["الحسن بن علي بن ابي حمزه"],
                      "n000105": ["الحسن بن علي بن يقطين"],
                      "n036032": ["الحسن بن علي بن عبد الله"],
                      "n000094": ["الحسن بن علي بن النعمان"], "n000155": ["الحسن بن علي بن ابي عثمان"]},
    "احمد بن الحسن": {"n000216": ["احمد بن الحسن بن علي"], "n000202": ["احمد بن الحسن الميثمي"],
                       "n002211": ["احمد بن الحسن القطان"], "n000209": ["احمد بن الحسن القزاز"]},
    "محمد بن جعفر": {"n012256": ["محمد بن جعفر الرزاز", "ابو العباس محمد بن جعفر", "محمد بن جعفر ابو العباس"],
                      # not «الكوفي»: al-Razzāz is Kufan too
                      "n034480": ["محمد بن جعفر الاسدي"],
                      "n001045": ["محمد بن جعفر بن بطه"]},
    "محمد بن الحسن": {"n000974": ["محمد بن الحسن الصفار"],
                       "n001068": ["محمد بن الحسن بن احمد بن الوليد", "محمد بن الحسن بن الوليد"],
                       "n000925": ["محمد بن الحسن بن شمون"]},
    "سهل": {"n000515": ["سهل بن زياد"], "n000518": ["سهل بن احمد"]},
    # Ibn Hāshim is al-Kulaynī's shaykh; mid-chain, «محمد بن سليمان عن علي بن إبراهيم عن عبد الله
    # بن سنان», he is someone older.
    "علي بن ابراهيم": {"n000706": ["علي بن ابراهيم بن هاشم"], "n010245": ["علي بن ابراهيم الجعفري"],
                        "n000713": ["علي بن ابراهيم الهاشمي"]},
    # al-Thaqafī heard al-Bāqir and al-Ṣādiq; «علي بن محمد بن سعد عن محمد بن مسلم عن إسحاق بن
    # موسى» is a later man.
    "محمد بن مسلم": {"n000907": ["محمد بن مسلم الثقفي", "محمد بن مسلم بن رباح"]},
}

# A bare name the rijāl books give to one man in one book's chains beside one neighbour, whatever
# the counts say. al-Khoei on Muḥammad b. Ismāʿīl al-Naysābūrī (Bundufar): «روى عن الفضل بن شاذان،
# وروى عنه محمد بن يعقوب … كثيرة جدا». In al-Kāfī he is the second head al-Kulaynī opens with,
# «أبو علي الأشعري عن محمد بن عبد الجبار، ومحمدُ بن إسماعيل عن الفضل بن شاذان»: the case ending
# makes him the compiler's own shaykh, so he is never Ibn Bazīʿ (al-Jawād's companion) there.
# Keyed (name, compiler of the book, the man he takes from).
RULED = {("محمد بن اسماعيل", "n001052", "n000866"): "n038633"}

# Spans whose printed words name a man the resolver could not have meant: (the folded words a
# span starts with, the man it is wrongly linked to, the man it is, or None to unlink, why).
TEXT_RULES = [
    ("ابيه محمد بن عيسي", "n000922", "n035674",
     "«عن أبيه محمد بن عيسى» is Aḥmad b. Muḥammad b. ʿĪsā's father al-Ashʿarī, not al-Yaqṭīnī"),
    ("ابي علي بن راشد", "n000723", None,
     "«أبو علي بن راشد» is al-Ḥasan b. Rāshid, al-Jawād's agent, not «علي بن أبي راشد»"),
    ("ابو علي بن راشد", "n000723", None,
     "«أبو علي بن راشد» is al-Ḥasan b. Rāshid, al-Jawād's agent, not «علي بن أبي راشد»"),
    ("جعفر بن سلمه", "n000333", None,
     "«جعفر بن سلمة الأهوازي» is not Jaʿfar b. Sulaymān; he has no page here"),
]


# Spans a neighbour shows to be another man than the one linked, where that man has no page
# here or cannot be told apart: (bare name, linked man, the man printed before it — "open:<compiler>"
# for a chain opening that compiler's book, or None for any — the man printed after it or None,
# why). Unlinked.
CONTEXT_RULES = [
    ("احمد بن محمد بن الحسن", "n031678", {"n000974"}, None,
     "al-Ṣaffār (d. 290) cannot take from Ibn al-Walīd's son, a man of the next century; the "
     "edition prints «الصفار عن أحمد بن محمد بن الحسن عن الحسن بن الجهم» (Thawāb 375), whoever he "
     "is (rijāl audit 2026-12-12)"),
    ("محمد بن مسلم", "n000907", {"n000699", "n010709"}, None,
     "al-Kāfī's «علي بن محمد بن سعد عن محمد بن مسلم» is a later man who takes from al-Ḥasan b. "
     "ʿAlī b. al-Nuʿmān and Ibn Ghazwān, not the companion of al-Bāqir (d. 150)"),
    ("محمد بن الحسين", "n000923", {"open:n001052"}, {"n000515"},
     "al-Kāfī's opening «محمد بن الحسين عن سهل بن زياد» is a misprint of «محمد بن الحسن», al-Kulaynī's "
     "shaykh (al-Khoei); Ibn Abī al-Khaṭṭāb is Sahl's teacher, and al-Kulaynī did not hear him"),
    ("محمد بن الحسن", "n001068", {"n001052"}, None,
     "Ibn al-Walīd (d. 343) was al-Kulaynī's contemporary, never his shaykh"),
    ("محمد بن الحسن", "n001068", None, {"n000515"},
     "al-Kulaynī's «علي بن محمد ومحمد بن الحسن عن سهل بن زياد», as al-Ṣadūq and al-Nuʿmānī quote "
     "it: Ibn al-Walīd (d. 343) cannot take from Sahl, and al-Kulaynī's «محمد بن الحسن» here is "
     "not settled (rijāl audit 2026-12-12)"),
    ("محمد بن احمد", "n000966", {"n001405"}, None,
     "«ابن محبوب عن محمد بن أحمد» is a teacher of Ibn Maḥbūb (d. 224); Muḥammad b. Aḥmad b. Yaḥyā "
     "al-Ashʿarī takes from Ibn Maḥbūb's pupils (rijāl audit 2026-12-12)"),
]


# Spans a neighbour shows to be a named other man: (folded name, linked man, the man printed
# after it, the man it is, why).
CONTEXT_MOVES = [
    ("الحسين بن محمد", "n021354", {"open:n001052"}, "n000170",
     "«الحسين بن محمد» opening a chain of al-Kāfī is al-Kulaynī's shaykh al-Ḥusayn b. Muḥammad b. "
     "ʿImrān al-Ashʿarī al-Qummī (al-Najāshī: «له كتاب … عنه محمد بن يعقوب»), not the Kufan "
     "companion of al-Ṣādiq al-Ṭūsī lists, two centuries earlier (rijāl audit 2026-12-12)"),
    ("ابيه محمد بن الحسن", "n000974", {"n000974"}, "n001068",
     "«أحمد بن محمد بن الحسن بن الوليد عن أبيه محمد بن الحسن عن محمد بن الحسن الصفار»: the father "
     "is Ibn al-Walīd, al-Ṣaffār's pupil, not al-Ṣaffār from himself (Amālī al-Mufīd 1; rijāl "
     "audit 2026-12-12)"),
    ("الحارث", "n027760", {"i01"}, "n005885",
     "«أبو إسحاق عن الحارث عن علي» is al-Ḥārith al-Aʿwar, ʿAlī's companion; n027760 is a "
     "companion of al-Ṣādiq in al-Ṭūsī"),
    ("ابان", "n000024", {"n000020"}, "n002004",
     "«أبان عن سليم بن قيس» is Abān b. Abī ʿAyyāsh, who carried Sulaym's book (Ibn Udhayna from "
     "him, from Sulaym); Abān b. ʿUthmān does not take from Sulaym (rijāl audit 2026-12-12)"),
    ("علي", "n000706", {"n000529"}, "n000744",
     "«أحمد بن محمد عن علي عن سيف» is ʿAlī b. al-Ḥakam, Sayf b. ʿAmīra's transmitter; ʿAlī b. "
     "Ibrāhīm is two generations after Sayf (rijāl audit 2026-12-12)"),
]


COMPILERS = {
    "Al-Kāfi": "n001052",
    "Al-Amālī": "n001075", "Al-Khiṣāl": "n001075", "Thawāb al-Aʿmāl wa ʿiqāb al-Aʿmāl": "n001075",
    "Maʿānī al-ʾAkhbār": "n001075", "ʿUyūn akhbār al-Riḍā": "n001075", "Al-Tawḥīd": "n001075",
    "Ṣifāt al-Shīʿa": "n001075", "Faḍaʾil al-Shīʿa": "n001075",
    "Kāmil al-Ziyārāt": "n000339",
    "Kitāb al-Ghayba": "n001093",
    "Kitāb al-Zuhd": "n067140", "Kitāb al-Muʾmin": "n067140",
}
#: The evidence must reach this many full-name chains, and three times the other man's.
#: At 5 the rule moved two «يونس عن حماد» links on five chains' evidence; 10 is the floor.
LEAST, RATIO = 10, 3
_MARKS = re.compile("[ً-ْٰـ]")


def fold(text):
    return " ".join(normalize_arabic(_MARKS.sub("", text or "")).replace("ابن", "بن").split())


def post(host, path, body=None):
    request = urllib.request.Request(host + path,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def chains(host, index=HADITH):
    """Every narration's spans, each knowing whether it is joined to the one before it, and
    the first whether it opens the chain of a compiler (its «before» is then the compiler)."""
    from isnad_neighbours import opens_the_chain
    page = post(host, f"/{index}/_search?scroll=5m",
                {"size": 1000, "_source": ["chain_links", "arabic", "book"],
                 "query": {"exists": {"field": "chain_links"}}})
    while page["hits"]["hits"]:
        for hit in page["hits"]["hits"]:
            spans = [dict(z) for z in sorted(hit["_source"]["chain_links"], key=lambda z: z.get("s", 0))]
            text = hit["_source"].get("arabic") or ""
            for prev, cur in zip(spans, spans[1:]):
                _, end = _locate(text, prev)
                start, _ = _locate(text, cur)
                cur["joined"] = joined(text[end:start]) if start >= end else True
            compiler = COMPILERS.get(hit["_source"].get("book"))
            if spans and compiler:
                start, _ = _locate(text, spans[0])
                if start is not None and start >= 0 and opens_the_chain(text[:start]):
                    spans[0]["compiler"] = compiler
            for span in spans:
                span["book_compiler"] = compiler
            yield hit["_id"], spans
        page = post(host, "/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})


def _ordinary(span):
    return span.get("p") and not span["p"].startswith("i")


def _bare(text):
    """The table's name a span prints bare, or None. «وحماد» is «حماد»."""
    folded = fold(text)
    if folded in NAMES:
        return folded
    if folded.startswith("و") and folded[1:] in NAMES:
        return folded[1:]
    return None


def _named_in_full(text):
    """(name, man) where the span names one of the table's men in full."""
    folded = fold(text)
    folded = folded[1:] if folded.startswith("و") and not folded.startswith("وه") else folded
    for name, men in NAMES.items():
        for pid, forms in men.items():
            if any(folded == f or folded.startswith(f + " ") for f in forms):
                return name, pid
    return None


def _before(spans, i):
    """Who took from the span at i: the man before it, or the compiler a chain opens with."""
    span = spans[i]
    if i == 0:
        return "c:" + span["compiler"] if span.get("compiler") else None
    if span.get("joined", True) and _ordinary(spans[i - 1]):
        return spans[i - 1]["p"]
    return None


def _after(spans, i):
    if i + 1 < len(spans) and spans[i + 1].get("joined", True) and _ordinary(spans[i + 1]):
        return spans[i + 1]["p"]
    return None


#: Where the order rules the linked man out, the man left needs this much evidence, and three
#: times the next. The order itself is the main evidence; this only says who the other man is.
REVERSED_LEAST = 3


def _reversed(who, before, after, took_from, taken_by):
    """The full-name chains put him the other way round from here, LEAST times or more, and
    never this way: he takes from the man before him, or is taken from by the man after."""
    if before and took_from[who].get(before, 0) >= LEAST and not taken_by[who].get(before):
        return True
    if after and taken_by[who].get(after, 0) >= LEAST and not took_from[who].get(after):
        return True
    return False


#: How many links a man must stand above the one he takes from here, in his usual place, before
#: the generations rule it out. al-ʿAṭṭār stands five links from the Imam; Ṭalḥa b. Zayd and
#: Ghiyāth b. Ibrāhīm, companions of al-Ṣādiq, one; so «محمد بن يحيى عن طلحة» is not al-ʿAṭṭār.
GENERATIONS = 3
#: A usual place needs this many chains to be read.
LEAST_PLACES = 5


def places(all_chains):
    """Each man's usual distance from the Imam: his median place, counted back from the Imam
    who closes a chain, stopping at a «و» parallel. A named-in-full form is read by the man it
    names, so a candidate's place does not depend on how his bare name was linked."""
    import statistics
    by_man, by_form = defaultdict(list), defaultdict(list)
    for _, spans in all_chains:
        if not spans or not (spans[-1].get("p") or "").startswith("i"):
            continue
        depth = 0
        for j in range(len(spans) - 2, -1, -1):
            if not spans[j + 1].get("joined", True):
                break
            depth += 1
            if _ordinary(spans[j]):
                by_man[spans[j]["p"]].append(depth)
            named = _named_in_full(spans[j].get("t"))
            if named:
                by_form[named[1]].append(depth)

    def median(table):
        return {who: statistics.median(d) for who, d in table.items() if len(d) >= LEAST_PLACES}
    return median(by_man), median(by_form)


#: A man does not take from someone who usually stands this many links further from the Imam
#: than he does: al-Thaqafī, one link from al-Ṣādiq, «عن إسحاق بن موسى» three links out.
YOUNGER = 2


def _too_late(who, after, place_of, place_of_form):
    """He usually stands GENERATIONS or more links above the man he takes from here, or that
    man usually stands YOUNGER or more links further out than he does. His own place is read
    from the chains naming him in full, or where those are too few, from his linked spans."""
    mine = place_of_form.get(who, place_of.get(who))
    his = place_of.get(after)
    return mine is not None and his is not None and (mine - his >= GENERATIONS
                                                     or his - mine >= YOUNGER)


def _too_early(who, before, place_of, place_of_form):
    """The man who takes from him here usually stands YOUNGER or more links nearer the Imam:
    al-ʿAṭṭār (5) cannot have taught ʿAlī b. al-Ḥakam or al-Faḍl b. Shādhān (3)."""
    if not before or before.startswith("c:"):
        return False
    mine = place_of_form.get(who, place_of.get(who))
    his = place_of.get(before)
    return mine is not None and his is not None and mine - his >= YOUNGER


#: How many chains must already give him this very place before they outweigh the order. A
#: few misread chains vouch for themselves: five al-Kāfī chains print a later «محمد بن مسلم»
#: under ʿAlī b. Muḥammad b. Saʿd, and all five were linked to the companion of al-Bāqir.
TRUSTED = 10


def profiles(all_chains):
    """Whom each listed man takes from and is taken from by, where the books name him in full."""
    took_from, taken_by = defaultdict(Counter), defaultdict(Counter)
    for _, spans in all_chains:
        for i, span in enumerate(spans):
            named = _named_in_full(span.get("t"))
            if not named:
                continue
            who = named[1]
            after, before = _after(spans, i), _before(spans, i)
            if after:
                took_from[who][after] += 1
            if before:
                taken_by[who][before] += 1
    return took_from, taken_by


# Each Imam's name as a chain of the Imams prints it, son to father: «حدثنا علي بن موسى الرضا
# قال حدثنا موسى بن جعفر قال حدثنا جعفر بن محمد قال حدثنا محمد بن علي».
IMAM_NAMES = {"i01": "علي بن ابي طالب", "i03": "الحسين بن علي", "i04": "علي بن الحسين",
              "i05": "محمد بن علي", "i06": "جعفر بن محمد", "i07": "موسي بن جعفر",
              "i08": "علي بن موسي", "i09": "محمد بن علي", "i10": "علي بن محمد",
              "i11": "الحسن بن علي"}


def _is_imam(pid):
    return bool(pid) and pid.startswith("i") and pid[1:].isdigit()


def imam_moves(all_chains):
    """The line of the Imams, read right. An Imam's name printed after his son was linked to a
    namesake — al-Kāẓim to Mūsā b. Jaʿfar b. Wahb al-Baghdādī, al-Bāqir to Muḥammad b. ʿAlī b.
    Maḥbūb — which gave al-Riḍā and al-Ṣādiq a teacher each. It is the father. And a span
    linked to an Imam that then narrates from an ordinary man is not the Imam: «عن أبي عبد الله
    عن عبد الرحمن بن محمد», «عن الحسين بن علي عن إسحاق بن عمار». Unlinked: who he is, the
    chain does not say."""
    import imams as roster
    out = []
    for hid, spans in all_chains:
        now = [span.get("p") for span in spans]
        for i, span in enumerate(spans):
            if i == 0 or not span.get("joined", True) or _is_imam(now[i]):
                continue
            son = now[i - 1]
            father = roster.FATHER_OF.get(son) if _is_imam(son) else None
            name = IMAM_NAMES.get(father)
            folded = fold(span.get("t"))
            if folded.startswith("ابيه "):
                folded = folded[len("ابيه "):]
            if name and (folded == name or folded.startswith(name + " ")):
                out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                            "name": name, "old": now[i], "new": father, "before": son, "after": None,
                            "evidence": {"rule": "the father, printed after his son in the line of the Imams"}})
                now[i] = father
        # From the end back, so that «عن أبي عبد الله عن أبيه عن أحمد بن النضر» loses both:
        # the man taken for an Imam is himself an ordinary man to the span before him.
        ordinary = [bool(p) and not _is_imam(p) for p in now]
        for i in range(len(spans) - 2, -1, -1):
            span, nxt = spans[i], spans[i + 1]
            if _is_imam(now[i]) and ordinary[i + 1] and nxt.get("joined", True):
                out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                            "name": fold(span.get("t")), "old": now[i], "new": None,
                            "before": None, "after": now[i + 1],
                            "evidence": {"rule": "narrates from an ordinary man, so not the Imam"}})
                ordinary[i] = True
    return out


#: Single chains read one by one, where the name's place in that chain settles who he is and no
#: rule over the name could say so without catching others: (narration, linked man, new man or
#: None to unlink, why). Every row checked against the chain's text.
_ASHARI = ("al-Kulaynī's shaykh al-Ḥusayn b. Muḥammad al-Ashʿarī, in parallel with his other "
           "shaykhs or heading the chain, not the Kufan companion of al-Ṣādiq (rijāl audit 2026-12-12)")
_NOT_KUFAN = ("a man of the late third century or after by his place in the chain; the Kufan "
              "companion of al-Ṣādiq cannot stand here, and the name alone does not say who does "
              "(rijāl audit 2026-12-12)")
NARRATION_MOVES = [
    ("Al-Kafi-Volume-1-Kulayni:912", "n021354", "n000170", _ASHARI),
    ("Al-Kafi-Volume-1-Kulayni:737", "n021354", "n000170", _ASHARI),
    ("Al-Kafi-Volume-8-Kulayni:576", "n021354", "n000170", _ASHARI),
    ("Al-Kafi-Volume-4-Kulayni:729", "n021354", "n000170", _ASHARI),
    ("Al-Kafi-Volume-4-Kulayni:732", "n021354", "n000170", _ASHARI),
    ("Al-Kafi-Volume-4-Kulayni:737", "n021354", "n000170", _ASHARI),
    ("Al-Kafi-Volume-2-Kulayni:700", "n021354", "n000170",
     "«عنه» heads the chain and points back to the one before it, headed by «الحسين بن محمد», "
     "al-Kulaynī's shaykh al-Ashʿarī (rijāl audit 2026-12-12)"),
    ("Al-Kafi-Volume-2-Kulayni:2089", "n021354", None,
     "«حميد بن زياد عن الحسين بن محمد»: Ḥumayd (d. 310) cannot hear a companion of al-Ṣādiq; his "
     "shaykh is most likely Ibn Samāʿa, «الحسن بن محمد» (rijāl audit 2026-12-12)"),
    ("Al-Kafi-Volume-2-Kulayni:1862", "n021354", None,
     "«حميد بن زياد عن الحسين بن محمد»: as Kāfī 2:2089 (rijāl audit 2026-12-12)"),
    ("Al-Kafi-Volume-5-Kulayni:126", "n021354", None,
     "«حميد بن زياد عن الحسين بن محمد»: as Kāfī 2:2089 (rijāl audit 2026-12-12)"),
    ("Al-Khisal-Saduq:489", "n021354", None, _NOT_KUFAN),
    ("Kitab-al-Ghayba-Numani:44", "n021354", None, _NOT_KUFAN),
    ("Al-Amali-Mufid:49", "n021354", None, _NOT_KUFAN),
    ("Uyun-akhbar-al-Rida-Volume-1-Saduq:202", "n021354", None, _NOT_KUFAN),
    ("Thawab-al-Amal-wa-iqab-al-Amal-Saduq:548", "n021354", None, _NOT_KUFAN),
]


ANHU = {"عنه", "وعنه"}
#: A chain-head «عنه» moves only where the man it is linked to has at most ANHU_HELD full-name
#: chains with the next man, and the other head of the chain before has ANHU_LEAST and five
#: times as many.
ANHU_HELD, ANHU_LEAST = 1, 5


def _previous(hid):
    book, _, number = hid.rpartition(":")
    return f"{book}:{int(number) - 1}" if number.isdigit() else None


def anhu_moves(all_chains):
    """A chain opening «عنه» goes to the head of the chain before it who narrates from the man
    after it: al-Khoei's own rule. The pronoun's first reading is the man at the head of the
    previous chain, but where that man «لم تثبت روايته» from the next and the other does, it is
    the other: «وعنه عن محمد بن الحسين، وهذا الضمير يرجع إلى سهل بن زياد، فإن علي بن محمد لم
    تثبت روايته عن محمد بن الحسين»; «فالمرجح رجوع الضمير إلى الحسين بن سعيد … لكثرة روايته عن
    فضالة». al-Kulaynī suspends a chain on the one before it, so after «علي بن إبراهيم عن أبيه»
    a «عنه عن صفوان» is Ibrāhīm b. Hāshim. Evidence is the chains that print both men in
    full, never another «عنه» (rijāl audit 2026-12-12)."""
    by_hid, pairs = {}, Counter()
    for hid, spans in all_chains:
        by_hid[hid] = spans
        for a, b in zip(spans, spans[1:]):
            if fold(a.get("t")) in ANHU or fold(b.get("t")) in ANHU:
                continue
            if a.get("p") and b.get("p") and b.get("joined", True):
                pairs[(a["p"], b["p"])] += 1
    out = []
    for hid, spans in all_chains:
        # the man after «عنه» must follow it directly: «عنه عن أبيه عن حماد» has an unlinked
        # «أبيه» between, and judging «عنه» by Ḥammād moved ʿAlī b. Ibrāhīm off a chain that is
        # his (Kāfī 2:318)
        if (len(spans) < 2 or fold(spans[0].get("t")) not in ANHU
                or not spans[1].get("joined", True)):
            continue
        linked, after = spans[0].get("p"), spans[1].get("p")
        before = by_hid.get(_previous(hid)) or []
        heads = [s["p"] for s in before[:2] if s.get("p") and not s["p"].startswith("i")]
        if not (linked and after) or linked not in heads:
            continue
        held = pairs[(linked, after)]
        if held > ANHU_HELD:
            continue
        other = max((h for h in heads if h != linked), key=lambda h: pairs[(h, after)],
                    default=None)
        if not other or pairs[(other, after)] < max(ANHU_LEAST, 5 * held):
            continue
        out.append({"narration": hid, "s": spans[0]["s"], "e": spans[0]["e"],
                    "text": spans[0].get("t"), "name": fold(spans[0].get("t")), "old": linked,
                    "new": other, "before": None, "after": after,
                    "evidence": {"rule": "chain-head «عنه» (al-Khoei)", "linked_with_next": held,
                                 "other_with_next": pairs[(other, after)]}})
    return out


def moves(all_chains):
    """Every bare name the evidence decisively gives to another of the men it may be."""
    took_from, taken_by = profiles(all_chains)
    place_of, place_of_form = places(all_chains)
    out, kept = [], Counter()
    for hid, spans in all_chains:
        for i, span in enumerate(spans):
            folded = fold(span.get("t"))
            one = next((r for r in NARRATION_MOVES if r[0] == hid and span.get("p") == r[1]), None)
            if one:
                out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                            "name": folded, "old": span["p"], "new": one[2],
                            "before": None, "after": None, "evidence": {"rule": one[3]}})
                continue
            rule = next((r for r in TEXT_RULES
                         if (folded == r[0] or folded.startswith(r[0] + " ")) and span.get("p") == r[1]),
                        None)
            if rule:
                out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                            "name": rule[0], "old": span["p"], "new": rule[2],
                            "before": None, "after": None, "evidence": {"rule": rule[3]}})
                continue
            name = _bare(span.get("t"))
            before, after = _before(spans, i), _after(spans, i)
            opening = f"open:{span.get('book_compiler')}" if i == 0 else None
            context = next((r for r in CONTEXT_RULES if (r[0] == name or folded == r[0])
                            and span.get("p") == r[1]
                            and (r[2] is None or before in r[2] or opening in r[2])
                            and (r[3] is None or after in r[3])), None)
            printed_next = (spans[i + 1].get("p") if i + 1 < len(spans)
                            and spans[i + 1].get("joined", True) else None)
            shift = next((r for r in CONTEXT_MOVES if folded == r[0] and span.get("p") == r[1]
                          and (printed_next in r[2] or (opening and opening in r[2]))), None)
            if shift:
                out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                            "name": folded, "old": span["p"], "new": shift[3], "before": before,
                            "after": after, "evidence": {"rule": shift[4]}})
                continue
            if context:
                out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                            "name": name or folded, "old": span["p"], "new": None, "before": before,
                            "after": after, "evidence": {"rule": context[4]}})
                continue
            men = NAMES.get(name)
            if not men or span.get("p") not in men:
                continue
            # The order is read against printed men only. The first name is the compiler's own
            # shaykh — al-ʿAṭṭār opening «محمد بن يحيى عن أحمد بن محمد بن أبي نصر» is al-ʿAṭṭār
            # with a link dropped after him — and a compiler's shaykh's usual place is a poor
            # guide (Ibn al-Mutawakkil heads al-Ṣadūq's chains, yet measures 2).
            # A first name that does not open the compiler's chain is a suspended one (taʿlīq,
            # «عنه عن علي بن الحكم»): a printed man, whose place is read like any other.
            pupil_here = before if i >= 2 or (
                i == 1 and spans[0].get("book_compiler") and not spans[0].get("compiler")) else None
            ruling = i >= 1
            ruled = RULED.get((name, span.get("book_compiler"), after))
            if ruled:
                if ruled == span["p"]:
                    kept["evidence agrees with the link"] += 1
                else:
                    out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                                "name": name, "old": span["p"], "new": ruled, "before": before,
                                "after": after, "evidence": {"ruled": f"{span.get('book_compiler')} / {after}"}})
                continue
            score = {who: taken_by[who].get(before, 0) + took_from[who].get(after, 0) for who in men}
            ranked = sorted(score, key=lambda who: (-score[who], who != span["p"]))
            best = ranked[0]
            second = score[ranked[1]] if len(ranked) > 1 else 0
            if not (score[best] >= LEAST and score[best] >= RATIO * max(second, 1)):
                # The order rules the linked man out: he is the pupil of the man who stands here
                # as his pupil — al-ʿAṭṭār after Aḥmad b. Muḥammad b. ʿĪsā, whom he hears from.
                # Then the one man left who is seen in that place takes it, on thinner evidence.
                left = [w for w in men if not _reversed(w, before, after, took_from, taken_by)
                        and not _too_late(w, after, place_of, place_of_form)
                        and not _too_early(w, pupil_here, place_of, place_of_form)]
                # A man the evidence speaks for in this very place is not ruled out by it: the
                # neighbour that would rule him out may itself be the misread name (al-ʿAṭṭār
                # opening al-Kulaynī's chain, before an «أحمد بن محمد» linked to the wrong Aḥmad).
                if score.get(span["p"], 0) >= TRUSTED:
                    left = list(men)
                if not ruling:
                    left = list(men)
                if span["p"] not in left and not left and (
                        _too_late(span["p"], after, place_of, place_of_form)
                        or _too_early(span["p"], pupil_here, place_of, place_of_form)):
                    # the only man the name can be cannot have stood here
                    out.append({"narration": hid, "s": span["s"], "e": span["e"],
                                "text": span.get("t"), "name": name, "old": span["p"],
                                "new": None, "before": before, "after": after,
                                "evidence": {"ruled out": span["p"], "left": []}})
                    continue
                if span["p"] not in left and left:
                    ranked = sorted(left, key=lambda who: -score[who])
                    best = ranked[0]
                    second = score[ranked[1]] if len(ranked) > 1 else 0
                    if score[best] >= REVERSED_LEAST and score[best] >= RATIO * max(second, 1):
                        out.append({"narration": hid, "s": span["s"], "e": span["e"],
                                    "text": span.get("t"), "name": name, "old": span["p"],
                                    "new": best, "before": before, "after": after,
                                    "evidence": {**{w: c for w, c in score.items() if c},
                                                 "order rules out": span["p"]}})
                        continue
                    # He is ruled out, and the men left cannot be told apart: the name is printed
                    # without a link rather than tied to a man who cannot have stood there.
                    out.append({"narration": hid, "s": span["s"], "e": span["e"],
                                "text": span.get("t"), "name": name, "old": span["p"],
                                "new": None, "before": before, "after": after,
                                "evidence": {**{w: c for w, c in score.items() if c},
                                             "ruled out": span["p"], "left": left}})
                    continue
                kept["undecided, left as it is"] += 1
            elif best == span["p"]:
                kept["evidence agrees with the link"] += 1
            elif (took_from[best].get(after, 0) < REVERSED_LEAST and (not before or before.startswith("c:"))
                  and taken_by[span["p"]].get(before)):
                # Only the compiler speaks for him, and the linked man is the compiler's shaykh
                # too. al-Kulaynī heard both al-Asadī and al-Razzāz; that the name opens his chain
                # tells his shaykhs apart from older or later men (Sahl b. Aḥmad), not from each
                # other. A teacher or a pupil must say it.
                kept["only the compiler speaks for the other man, left as it is"] += 1
            else:
                out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                            "name": name, "old": span["p"], "new": best, "before": before,
                            "after": after, "evidence": {w: c for w, c in score.items() if c}})
    done = {(m["narration"], m["s"]) for m in out}
    out += [m for m in imam_moves(all_chains) if (m["narration"], m["s"]) not in done]
    done |= {(m["narration"], m["s"]) for m in out}
    out += [m for m in anhu_moves(all_chains) if (m["narration"], m["s"]) not in done]
    return out, kept


def slug(host, pid, index=None):
    index = index or NARRATORS
    return post(host, f"/{index}/_doc/{pid}?_source_includes=slug")["_source"].get("slug", "")


def apply(host, planned, index=HADITH, live=False):
    """Stamp the moves on the narrations. Returns (narrations written, English left, failures)."""
    slugs = {pid: slug(host, pid) for pid in {m["new"] for m in planned} | {m["old"] for m in planned}
             if pid}
    by_narration = defaultdict(list)
    for move in planned:
        by_narration[move["narration"]].append(move)
    lines, english_left, written = [], [], 0
    for hid, its in by_narration.items():
        doc = post(host, f"/{index}/_doc/{urllib.request.quote(hid)}?_source_includes="
                         "chain_links,chain_people,chain_links_en")["_source"]
        at = {(m["s"], m["e"]): m for m in its}
        # The old man's Arabic spans as they stand, before anything is changed: the English
        # pairs off with these one to one, or is left alone.
        arabic_of_old = sorted(((z["s"], z["e"]) for z in doc.get("chain_links") or []
                                if z.get("p") in {m["old"] for m in its}))
        changed = {}
        for field in ("chain_links", "chain_people"):
            spans = doc.get(field) or []
            kept_spans = []
            for span in spans:
                move = at.get((span.get("s"), span.get("e")))
                if move and span.get("p") == move["old"]:
                    if move["new"] is None:
                        continue        # unlinked: the name stays in the text, without a link
                    span["p"], span["g"] = move["new"], slugs[move["new"]]
                kept_spans.append(span)
            changed[field] = kept_spans
        english = doc.get("chain_links_en") or []
        english_of_old = sorted((z for z in english if z.get("p") in {m["old"] for m in its}),
                                key=lambda z: z["s"])
        if english_of_old and len(english_of_old) == len(arabic_of_old):
            dropped = set()
            for key, span in zip(arabic_of_old, english_of_old):
                move = at.get(key)
                if move and move["new"] is None:
                    dropped.add(id(span))
                elif move:
                    span["p"], span["g"] = move["new"], slugs[move["new"]]
            changed["chain_links_en"] = [z for z in english if id(z) not in dropped]
        elif english_of_old:
            english_left.append(hid)
        lines += [{"update": {"_index": index, "_id": hid}}, {"doc": changed}]
        written += 1
    failures = 0
    if live and lines:
        for start in range(0, len(lines), 400):
            payload = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines[start:start + 400])
            request = urllib.request.Request(host + "/_bulk", data=payload.encode(),
                                             headers={"Content-Type": "application/x-ndjson"})
            with urllib.request.urlopen(request) as response:
                answer = json.load(response)
            errors = [item["update"] for item in answer.get("items", [])
                      if item.get("update", {}).get("error")]
            failures += len(errors)
            for error in errors[:3]:
                print("  failed:", error.get("_id"), json.dumps(error.get("error"))[:300])
        post(host, f"/{index}/_refresh")
    return written, english_left, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--es-host", default="http://localhost:9200")
    parser.add_argument("--index", default=HADITH)
    parser.add_argument("--live", action="store_true", help="write the moves (default: dry run)")
    parser.add_argument("--log", default="chain_tamyiz_moves.json", help="the change log")
    args = parser.parse_args()
    all_chains = list(chains(args.es_host, args.index))
    planned, kept = moves(all_chains)
    with open(args.log, "w") as handle:
        json.dump(planned, handle, ensure_ascii=False, indent=0)
    print(f"{len(planned)} links to move;", dict(kept), "->", args.log)
    print("moves:", dict(Counter((m["name"], m["old"], m["new"]) for m in planned)))
    written, english_left, failures = apply(args.es_host, planned, args.index, live=args.live)
    print(f"{written} narrations {'written' if args.live else 'would be written'}; "
          f"English left where it does not pair off: {len(english_left)}"
          + (f"; {failures} failed" if failures else ""))
    if not args.live:
        print("dry run — nothing written; pass --live")


if __name__ == "__main__":
    main()
