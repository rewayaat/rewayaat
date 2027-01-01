#!/usr/bin/env python3
"""Build the narrator index from the people the decision record derives.

A narrator page shows what the Rijal books say about one man, and every line of it has to be
traceable: this is the stage where a verdict stops being a field on a merged profile and becomes
«al-Najashi, page 183, in these words». So each document carries, beside the person's names, one
`entries` record per source entry — the book, its author, the page, the heading as that book
writes it, the book's own words — and each verdict, generation and city points back at the entry
it was read from by its source key.

Only people holding an entry are indexed. The others are names in a chain with no entry anywhere
in the eight books (10,296 of them), and a page for such a name would say nothing but the name.
`--all` indexes them too, for a search that wants to say «this name appears, and nothing is
written about him».

The document id is the permanent person id, so a page's URL survives a rebuild: when two people
become one the loser redirects (identity.py's registry), and this loads the winner.

Usage:
    python3 scripts/narrators/index_people.py --dry-run          # build, write nothing
    python3 scripts/narrators/index_people.py --dry-run --show n000515
    python3 scripts/narrators/index_people.py --live
    python3 scripts/narrators/index_people.py --live --es-host http://HOST:9200
"""

import argparse
from collections import Counter, defaultdict
import glob
import json
import os
from pathlib import Path
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_people import MAIN_BOOKS, is_entry, not_entries, unnamed_subjects  # noqa: E402
from grade_evidence import (NO_VERDICT, SAID_OF_ANOTHER, own_words,  # noqa: E402
                            passage_grade, shown)
import imams  # noqa: E402
import imams_said  # noqa: E402
import shared_imam_names  # noqa: E402
IMAM_ROSTER = imams   # the module: a local named «imams» in document() is a set
import relation_evidence  # noqa: E402
import relations_join  # noqa: E402
import isnad_neighbours  # noqa: E402
import relations_check  # noqa: E402
import entry_grade  # noqa: E402
import madhhab  # noqa: E402
import nameless_en  # noqa: E402
import distinct_names  # noqa: E402
import heading_fixes  # noqa: E402
from narrator_schema import (imam_generations, is_reasoned, normalize_arabic,  # noqa: E402
                             normalize_english, says_no_imam)
import title_notes  # noqa: E402
import transliterate  # noqa: E402
import field_check  # noqa: E402
import arabic_years  # noqa: E402
import khoei_headings  # noqa: E402
import khoei_relations  # noqa: E402
import lineage  # noqa: E402

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
TMP = os.path.join(REPO, "tmp")
# the same table the page's band is drawn from, read rather than copied
CHRONOLOGY = os.path.join(REPO, "src", "main", "resources", "data", "chronology.json")
IDENTITY = os.path.join(TMP, "narrators_identity")
NORMALIZED = os.path.join(TMP, "narrators_normalized")
INDEX = "rewayaat_narrators"
BATCH = 300

# how a book is named on the page, and the order the books are shown in: the four early works
# first, as the tradition reads them, then the later collections
# slug, English title, English author, Arabic title, Arabic author. The Arabic is not a
# transliteration of the English: it is what the book is called, which is what an Arabic
# reader is looking for.
BOOKS = [
    ("najashi", "Rijāl al-Najāshī", "Aḥmad b. ʿAlī al-Najāshī (d. 450)",
     "رجال النجاشي", "أحمد بن علي النجاشي (ت ٤٥٠)"),
    ("fihrist", "Al-Fihrist", "Muḥammad b. al-Ḥasan al-Ṭūsī (d. 460)",
     "الفهرست", "محمد بن الحسن الطوسي (ت ٤٦٠)"),
    ("tusi", "Rijāl al-Ṭūsī", "Muḥammad b. al-Ḥasan al-Ṭūsī (d. 460)",
     "رجال الطوسي", "محمد بن الحسن الطوسي (ت ٤٦٠)"),
    ("kashshi", "Ikhtiyār Maʿrifat al-Rijāl", "Muḥammad b. ʿUmar al-Kashshī (4th c.)",
     "اختيار معرفة الرجال", "محمد بن عمر الكشي (القرن الرابع)"),
    ("duafa", "Kitāb al-Ḍuʿafāʾ", "Aḥmad b. al-Ḥusayn al-Ghaḍāʾirī (5th c.)",
     "كتاب الضعفاء", "أحمد بن الحسين الغضائري (القرن الخامس)"),
    ("ardabili", "Jāmiʿ al-Ruwāt", "Muḥammad b. ʿAlī al-Ardabīlī (d. 1101)",
     "جامع الرواة", "محمد بن علي الأردبيلي (ت ١١٠١)"),
    ("khoei", "Muʿjam Rijāl al-Ḥadīth", "Abū al-Qāsim al-Khoei (d. 1413)",
     "معجم رجال الحديث", "أبو القاسم الخوئي (ت ١٤١٣)"),
    ("mamaqani", "Tanqīḥ al-Maqāl", "ʿAbd Allāh al-Māmaqānī (d. 1351)",
     "تنقيح المقال", "عبد الله المامقاني (ت ١٣٥١)"),
]
BOOK_ORDER = {slug: n for n, (slug, *_rest) in enumerate(BOOKS)}
BOOK_TITLE = {slug: title for slug, title, _a, _ta, _aa in BOOKS}
BOOK_AUTHOR = {slug: author for slug, _t, author, _ta, _aa in BOOKS}
BOOK_TITLE_AR = {slug: title for slug, _t, _a, title, _aa in BOOKS}
BOOK_AUTHOR_AR = {slug: author for slug, _t, _a, _ta, author in BOOKS}
# Ibn al-Ghada'iri's book is shown under his name with Khoei's doubt beside it: Khoei held that
# «الكتاب المنسوب إلى ابن الغضائري لم يثبت», the book ascribed to him is not established as his.
# grades the phase 1 extraction read from a book's silence rather than from a verdict. They are
# kept on the entry, where «unknown» is honest, and left out of the verdicts a page leads with,
# where it would read as though the book had said it.
UNSTATED = {"not_assessed", "majhul", "assessed", "unknown (majhul)", None}
# how a grade is said on the page, and whether it speaks for or against the man
GRADE_WORDS = {"thiqa": ("thiqa — trustworthy", "for"), "saduq": ("ṣadūq — truthful", "for"),
               "hasan": ("ḥasan — good", "for"), "qawi": ("qawī — strong", "for"),
               "mukhtalaf_fih": ("disputed", "mixed"), "daif": ("ḍaʿīf — weak", "against"),
               "very_weak": ("very weak", "against"), "kadhdhab": ("a liar", "against"),
               "non_existent": ("no such narrator", "mixed"), "muhmal": ("passed over", "mixed")}
# The same verdicts in the words the books themselves use. An Arabic page saying «thiqa —
# trustworthy» would be transliterating a word its reader already has.
GRADE_WORDS_AR = {"thiqa": "ثقة", "saduq": "صدوق", "hasan": "حسن", "qawi": "قوي",
                  "mukhtalaf_fih": "مختلف فيه", "daif": "ضعيف", "very_weak": "ضعيف جدا",
                  "kadhdhab": "كذاب", "non_existent": "لا وجود له", "muhmal": "مهمل"}
# the Imams, in order, as a page names them

#: Imam ordinals a reading may skip between two of the Imams it names: al-Ṣādiq and al-Riḍā
#: (one between) is a long life; al-Ṣādiq and al-Jawād (two) is a misreading.
PROSE_IMAM_GAP = 2

#: positions whose «quoting» list lost books that grade the man the other way, by how many
RELAYS_DROPPED = Counter()

IMAM_NAMES = ["the Prophet", "ʿAlī", "al-Ḥasan", "al-Ḥusayn", "al-Sajjād", "al-Bāqir",
              "al-Ṣādiq", "al-Kāẓim", "al-Riḍā", "al-Jawād", "al-Hādī", "al-ʿAskarī",
              "the Mahdī"]
IMAM_NAMES_AR = ["النبي", "علي", "الحسن", "الحسين", "السجاد", "الباقر", "الصادق", "الكاظم",
                 "الرضا", "الجواد", "الهادي", "العسكري", "المهدي"]
# The rijālīs who wrote within reach of the men they assess. A verdict of theirs is a
# testimony; a verdict of al-Ardabīlī's or al-Khoei's is usually a reading of one.
EARLY_BOOKS = {"najashi", "fihrist", "tusi", "kashshi"}
# The compilers. Their books are indispensable and their own judgements are positions the
# field argues with — al-Khoei's tawthīq through Kāmil al-Ziyārāt is cited in every seminary
# — but their entries are built by quoting the early rijālīs first and adjudicating after.
# «قال النجاشي: ثقة» inside the Muʿjam is al-Najāshī's testimony, not a second one, and a
# page that counts it twice reports a consensus that does not exist.
LATE_BOOKS = {"ardabili", "khoei", "mamaqani"}
RELAYED = {"النجاشي": "najashi", "الفهرست": "fihrist", "رجال الشيخ": "tusi",
           "الكشي": "kashshi", "ابن الغضائري": "duafa", "الغضائري": "duafa",
           "ابن الغضائرى": "duafa"}
BOOK_NOTE = {"duafa": "The ascription of this book to Ibn al-Ghaḍāʾirī is disputed; al-Khoei "
                      "held it unproven («الكتاب المنسوب إلى ابن الغضائري… لم يثبت»)."}


# Which printed edition a page number belongs to, where the record knows. It knows for exactly
# five books, and only because their pages were read from an OpenITI digitisation whose header
# names the edition it was typed from (#META# 040.EdEDITOR, 041.EdNUMBER, 045.EdYEAR; for
# al-Najāshī the Shamela record line «المحقق … الناشر … الطبعة»). The page numbers on a
# printed entry are that digitisation's own page markers, so they are that edition's pages and
# nobody else's. Nothing is added to what the headers say: al-Najāshī's header leaves the
# edition number and year empty and so does this table. Jāmiʿ al-Ruwāt's header is NODATA in
# every edition field, and Māmaqānī and the Ḍuʿafāʾ were read by agents from files that name
# none, so those three carry no edition at all, and a page citing them cannot be placed in a
# printed copy from what this record holds. The same goes for any entry of a listed book that
# was not read from the digitisation (is_printed_entry false): its page came from somewhere
# unrecorded, and it is given no edition rather than a borrowed one.
EDITIONS = {
    "najashi": {"en": "ed. Mūsā al-Shubayrī al-Zanjānī, Muʾassasat al-Nashr al-Islāmī (Qom); "
                      "edition number and year not stated in the source",
                "ar": "تحقيق السيد موسى الشبيري الزنجاني، مؤسسة النشر الإسلامي (قم)؛ "
                      "رقم الطبعة وسنتها غير مذكورين في المصدر",
                "file": "najashi_rijal.txt"},
    "fihrist": {"en": "ed. Jawād al-Qayyūmī, 1st edition, Shaʿbān 1417 AH",
                "ar": "تحقيق الشيخ جواد القيومي، الطبعة الأولى، شعبان المعظم ١٤١٧",
                "file": "fihrist_pri.mARkdown"},
    "tusi": {"en": "ed. Jawād al-Qayyūmī al-Iṣfahānī, 1st edition, Ramaḍān 1415 AH",
             "ar": "تحقيق جواد القيومي الإصفهاني، الطبعة الأولى، رمضان المبارك ١٤١٥",
             "file": "tusi_rijal_pri.mARkdown"},
    "kashshi": {"en": "ed. Mahdī al-Rijāʾī (taḥqīq), with Mīr Dāmād al-Astarābādī "
                      "(taṣḥīḥ and taʿlīq), 1404 AH; edition number not stated",
                "ar": "تصحيح وتعليق: مير داماد الأسترابادي / تحقيق: السيد مهدي الرجائي، ١٤٠٤",
                "file": "kashshi_pri.mARkdown"},
    "khoei": {"en": "5th edition, 1413 AH / 1992 CE; editor and publisher not stated in the source",
              "ar": "الطبعة الخامسة، ١٤١٣ هـ / ١٩٩٢ م",
              "file": "khoei_mujam.txt"},
}
ENTRY_NUMBER = re.compile(r"printed entry (\d+)")
ENTRY_VOLUME = re.compile(r"الجزء (\d+)")


def slugify(name):
    """«Sahl ibn Ziyād» -> «sahl-ibn-ziyad», for a URL that says who it is about.

    The permanent id stays the authority — it survives two people becoming one — so the slug
    is only the readable half of the URL and nothing resolves by it.
    """
    folded = unicodedata.normalize("NFKD", name or "")
    plain = "".join(c for c in folded if not unicodedata.combining(c)).lower()
    # an apostrophe stands for a letter, not a word break: «Saʿīd» is sa'id, not «sa-id»
    plain = re.sub(r"['’ʿʾ`ʻ]", "", plain)
    return re.sub(r"(^-|-$)", "", re.sub(r"[^a-z0-9]+", "-", plain))[:60]


# An isnad names things that are not men. «أحدهما عليهما السلام» — «one of the two of them» —
# stands for either al-Baqir or al-Sadiq and is a convention, not a person; «بعض أصحابنا» is
# «some of our companions». Listed among a man's teachers they read as names, and 331 of them
# were.
CHAIN_FORMULA = ("أحدهما", "بعض أصحابنا", "بعض أصحابه", "بعض رجاله", "غير واحد",
                 "عدة من أصحابنا", "عمن حدثه", "من حدثه", "Subject of the entry",
                 # the same conventions where the extraction rendered them in English
                 "some of his companions", "some of our companions", "a number of our",
                 "one of our companions", "one of them", "a group of", "several of",
                 "someone who", "a man from", "unnamed")
# The Imams are transmitted from by everybody, so listing them beside a man's own masters
# buries the ones that identify him. True, and shown apart.
# Only an explicit signal counts. «أبو عبد الله» alone is one of the commonest kunyahs there
# is, and marking every man who carries it as an Imam would be worse than the problem — so a
# bare kunyah stays a person even where the Imam is probably meant, and the book's own words
# stand.
IMAM_MARK = re.compile(
    r"عليه السلام|عليهما السلام|عليهم السلام|\(ع\)|\(عج\)|صلى الله عليه"
    r"|الصادق|الباقر|الكاظم|الرضا|الجواد|الهادي|العسكري|السجاد|المهدي|زين العابدين"
    r"|رسول الله|النبي"
    r"|al-Sadiq|al-Baqir|al-Kazim|al-Rida|al-Jawad|al-Hadi|al-Askari|al-Sajjad|al-Mahdi"
    r"|the Prophet|Messenger of Allah", re.I)


def relation_kind(name):
    """What a name in a chain actually is: a man, an Imam, or a convention standing for one."""
    folded = name.casefold()
    if any(f.casefold() in folded for f in CHAIN_FORMULA):
        return "formula"
    if IMAM_MARK.search(name):
        return "imam"
    if len(name.split()) == 1:
        # «الفضيل» alone is a real reference and not an identification: it is whoever the
        # chain's reader already knows. Kept, and marked, because dropping it would hide a
        # link the book does make.
        return "bare"
    return "person"


# The corpus transliterates its own names. Two in five relation names are stored in Latin
# script — "Safwan ibn Yahya" beside «صفوان بن يحيى» — because phase 1 wrote whichever the
# passage gave it, and the two never met: al-Hakam b. Hakim listed Safwan as a stated pupil
# under the Latin spelling and again, as a separate man, under the Arabic one in the chain
# indexes. Every profile carries its own heading in both scripts, and its aliases in both, so
# the books supply the mapping themselves: 44,269 forms, 92.6% of them pointing at a single
# Arabic name, resolving 73.2% of the Latin relation names. What it cannot resolve is left as
# it stands rather than transliterated back by guess — and most of that remainder is the Imams,
# «Abu Abdullah (al-Sadiq)», which are marked as Imams and shown on their own line anyway.
TRANSLITERATED = {}
ARABIC_RANGE = re.compile(r"[\u0600-\u06ff]")


def fold_english(value):
    """A Latin name reduced to what two spellings of it share: «Abu 'Abd Allah» ~ «Abu Abdallah»."""
    folded = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode()
    folded = folded.lower().replace("'", "").replace("`", "").replace("-", " ")
    folded = re.sub(r"\b(?:ibn|bin|b)\b", "ibn", folded)
    folded = re.sub(r"\bal\s+", "al", folded)
    return " ".join(folded.split())


def learn_transliterations(profiles):
    """Build the English-to-Arabic map from the headings and aliases the books print."""
    seen = defaultdict(Counter)
    for profile in profiles.values():
        couples = [(profile.get("primary_arabic_name"), profile.get("primary_english_name"))]
        arabic, english = profile.get("arabic_aliases") or [], profile.get("english_aliases") or []
        if len(arabic) == len(english):
            couples.extend(zip(arabic, english))
        for one, other in couples:
            if not (isinstance(one, str) and isinstance(other, str)):
                continue
            if ARABIC_RANGE.search(one) and not ARABIC_RANGE.search(other):
                seen[fold_english(other)][one.strip()] += 1
    TRANSLITERATED.clear()
    for form, holders in seen.items():
        # an English form two different men answer to is no use for joining them
        arabic, support = holders.most_common(1)[0]
        if len(holders) > 1 and support <= sum(holders.values()) / 2:
            continue
        # One heading pair is not a transliteration, it is a coincidence: a profile may hold
        # an English name and an Arabic name that are not the same words. «kayssan» came out
        # as «سعد بن أبي سعد المقبري» that way, «al-Sadiq» as «جعفر بن علي بن أبي طالب» —
        # the wrong Ja'far, printed on an Arabic page as his teacher. A second heading
        # agreeing, or a name long enough that a single coincidence is unlikely, is the bar.
        if support < 2 and len(form.split()) < 3:
            continue
        TRANSLITERATED[form] = arabic
    return len(TRANSLITERATED)


# Words that stand in the prose around a heading and never inside a man's filing name. An
# extraction that ran on past the name leaves them in it: «الحسين بن عثمان بن شريك العامري
# الوحيدي ثقة» ends in a verdict, and one heading runs to 360 words of al-Ardabīlī on who is
# called Abū Jaʿfar. A long name is not the fault — «سلامة بن محمد بن إسماعيل بن عبد الله بن
# موسى بن أبي الاكرم» is thirteen words of genuine lineage — so the cut is made at the prose
# and never at a length.
PROSE = re.compile(r'(?:كنية|المعروف|يعرف|يكنى|قدوة|سيدنا|مولانا|رحمه|رضي|قدس|عداده|وهو|'
                   r'وكان|قال|ذكره|روى|صاحب|المشايخ|ثقة|ضعيف|مجهول|عالم|فقيه|نزيل|أسند|'
                   # A citation: al-Ardabīlī follows a name with the places it stands in a
                   # chain, «يحيى بن حبيب في الكافي عدة من أصحابنا عن سهل بن زياد…», and
                   # al-Kashshī with the report itself, «واصل قال الكشي…».
                   r'في|وفي|وفى|عن|عنه|عنهم|عنهما|جميعا|رفعه|حدثني|حدثنا|أخبرنا|أخبرني|اخبرنا|'
                   r'سمعت|سمع|يروى|يروي|عدة|تقدم|يأتي|يأتى|كما|نسخة|وأخرى|كتاب|له|به|إلى|الى|'
                   # What a book says about the man after naming him: who he is, whose brother,
                   # where he lived, what his school was.
                   r'هو|هما|انه|أنه|وقيل|قيل|ويقال|وكانه|اسمه|واسمه|لقبه|ذكر|ذكرناه|صرح|عده|'
                   r'وصفه|كذا|أخو|اخو|أخت|ختن|ابنه|عم|رسوله|من|الذي|قد|لم|لا|غير|أو|سكن|'
                   r'انتقل|ساكن|الساكن|المقيم|يستفاد|رجل|وجه|شهد|طعن|مختلط|متكلم|تابعي|أصله|'
                   r'واقفي|فطحي|عامي|قاضي|وثقه|وضعفه|ضعفه|غال|غالي|كأنه|كانه|وكيل|سيد|ممن|يطعن|وبعض|صحب|واخذ|وأخذ|أخذ|'
                   r'ملقب|الملقب|استثناه|شيخنا|بحلة|بكسر|بفتح|بضم|واسكان|وإسكان|باني|وأخوه|الشيح|واسم|'
                   # A note on spelling: «الجيني بالجيم والنون».
                   r'بال(?:جيم|حاء|خاء|زاي|راء|نون|واو|عين|غين|باء|تاء|ثاء|سين|شين|صاد|ضاد|طاء|ظاء|فاء|قاف|كاف|لام|ميم|هاء|ياء|دال|ذال|معجمة|مهملة)|'
                   # The later books' praise: «… التفرشي السيد الاجل جليل القدر رفيع الشأن».
                   r'الشيخ|شيخ|السيد|الامام|الإمام|جليل|الجليل|الاجل|الأجل|فاضل|عظيم|ورع|'
                   r'متبحر|مصنف|أستاذ|استاذ|"|؟|'
                   # al-Kashshī's chapter heads go on past the man: «حماد بن عيسى الجهني البصري
                   # ودعوة أبى الحسن», «علي بن يقطين واخوته», «جميل بن دراج وغيره».
                   r'ودعوة|وابنه|وابنيه|واخوته|وإخوته|أخويه|اخويه|وولده|وغيره|وذكر)')
# Marks of the printed page and of the digital edition, which sit inside a name without being
# part of it: a line-break hyphen («… بن عبد الله - الكوفي»), OpenITI's milestones and page
# markers. Dropped from a name, never cut at.
ARTIFACT = re.compile(r'(?:-|–|ms\d+|PageV\w+|\(|\))')
# Words after which «صالح» is the man's piety and not his name: «… الحسنى صالح ورع».
PRAISE_AFTER = {"ورع", "فاضل", "محدث", "فقيه", "عالم", "ثقة", "دين"}
# A citation names a second man before the cut: «سوادة القطان الحسن بن علي بن فضال عنه عن أبي
# الحسن» is Sawāda, and then al-Ḥasan b. Faḍḍāl, who reports from him.
CITATION = {"عن", "عنه", "جميعا", "رفعه"}
# Where a cut may leave a single word. A one-word ism is a name — «واصل», «عيثمة» — when
# what follows is a citation or a report; when it is «أخو آدم» or «صاحب الحيتان», the phrase
# is how the books tell this Yaḥyā or this Isḥāq from every other, and it stays.
ONE_WORD_OK = CITATION | {"في", "وفي", "وفى", "قال", "اسمه", "واسمه", "هو", "وهو", "الذي",
                          "ويقال", "وقيل", "حدثني", "تقدم", "نسخة", "سمع", "يروى", "يروي", "من",
                          "بكسر", "بفتح", "بضم"}
AFTER_NASAB = ("بن", "ابن", "أبي", "أبو", "ابو")
# The list as it stood before 2026-11-06. The names it already cut were given a heading by
# the rule below and reviewed; a name only the wider list cuts is handled differently, so
# this is kept to tell the two apart. See document().
EARLIER_PROSE = re.compile(r'(?:كنية|المعروف|يعرف|يكنى|قدوة|سيدنا|مولانا|رحمه|رضي|قدس|عداده|'
                           r'وهو|وكان|قال|ذكره|روى|صاحب|المشايخ|ثقة|ضعيف|مجهول|عالم|فقيه|'
                           r'نزيل|أسند)')


def cut_by_earlier_list(heading):
    words = (heading or "").split()
    for position, word in enumerate(words):
        if position and words[position - 1] in AFTER_NASAB:
            continue
        if EARLIER_PROSE.fullmatch(word.strip('،,.:()')):
            return len(' '.join(words[:position]).strip(' -،,').split()) >= 2
    return False


# A heading that describes a group, a topic or a relation instead of naming a man. Al-Kashshī
# sets his sections off with these and the extraction read eight of them as narrators: «اخوة
# زرارة» is «the brothers of Zurāra», and its own text says so — «في اخوة زرارة حمران وبكير
# وعبد الملك وعبد الرحمن بني أعين». Transliterating it into «Akhua Zurarah» made a chapter
# heading look even more like a man. They are not published; the defect belongs to the
# extraction and is recorded there.
NOT_A_MAN = re.compile(r'^(?:في\s|باب\s|ذكر\s|[اأإ]خوة\s|بنو\s|بني\s|آل\s|من\s(?:روى|لم)|'
                       r'ما\s|[اأ]صحاب\s|فيمن\s|تسمية\s|من\s(?:اسمه|كنيته)\s)')


# «عبد» means «servant of» and never stands alone: a kunya ending there has been cut off
# mid-name. 133 of them print «أبو عبد» where the entry reads «أبو عبد الله» or «أبو عبد
# الرحمن», and the field audit called every one it met contradicted. Completed from a name
# the man himself carries where one extends it, and otherwise dropped, because half a kunya
# claims a man is called something nobody calls him.
HANGING = ("عبد", "ابو", "أبو", "ابي", "أبي", "ابا", "أبا", "ام", "أم", "ابن")


KUNYA_WORD = re.compile(r"^(?:أبو|أبا|أبي|ابو|ابا|ابي|أم|ام)$")
KUNYA_COMPOUND = {"عبد", "عبيد"}


def kunyas_only(kunya):
    """The kunyas in a recorded kunya, without the words that ran on after it.

    242 kunyas and names had run on into the entry: Ismāʿīl b. Mihrān's read «أبا يعقوب ثقة
    معتمد علي», Ibn Faḍḍāl's «أبا محمد قريب الامر (صه». A kunya is «أبو» and one name, two
    when the name is «عبد» or «عبيد» and its complement; «أبا محمد وأبا الحكم» is two.
    """
    out = []
    for part in re.split(r"\s+و(?=أب|اب|أم)", (kunya or "").strip()):
        words = re.sub(r"[^ء-يً-ْ\s]", " ", part).split()
        if len(words) < 2 or not KUNYA_WORD.match(normalize_arabic(words[0])):
            continue
        size = 3 if normalize_arabic(words[1]) in KUNYA_COMPOUND and len(words) > 2 else 2
        out.append(" ".join(words[:size]))
    return out


def whole_kunya(kunya, names):
    tokens = normalize_arabic(kunya).split()
    if not tokens or tokens[-1] not in HANGING:
        return kunya
    for name in sorted(names, key=len, reverse=True):
        folded = normalize_arabic(name).split()
        for start in range(len(folded) - len(tokens) + 1):
            if folded[start:start + len(tokens)] == tokens and len(folded) > start + len(tokens):
                return ' '.join(name.split()[start:start + len(tokens) + 1])
    return ""


# The Imams as an English generation sentence names them, and as Arabic writes them.
IMAM_EN_AR = {}
for _imam in imams.ROSTER:
    _short = _imam["name_en"].replace("Imam ", "").strip()
    # The laqab alone: a chapter heading says «أصحاب الصادق», never «أصحاب جعفر بن محمد
    # الصادق». The last word of the roster name is that laqab for the Imams, and the
    # Prophet and Fāṭima keep their own.
    _ar = _imam["name_ar"].split()[-1]
    for _form in {_short, _short.replace("al-", "al"), _short.split()[-1]}:
        if _form:
            IMAM_EN_AR[_form.lower()] = _ar
IMAM_EN_AR["the prophet"] = "النبي"
IMAM_EN_AR["prophet"] = "النبي"


def generation_ar(value):
    """«Companion of al-Baqir and al-Sadiq» as «من أصحاب الباقر والصادق»."""
    found = []
    lowered = (value or "").lower()
    for form, arabic in sorted(IMAM_EN_AR.items(), key=lambda kv: -len(kv[0])):
        if form in lowered and arabic not in found:
            found.append(arabic)
    if not found:
        return None
    return "من أصحاب " + " و".join(found)


def _tidy(words):
    """The page's marks taken out, and a reading in quotation marks — «أحمر " أحمد " بن
    معاوية», the edition's variant for one word — dropped whole."""
    kept, quoted = [], None
    words = list(words)
    # An aside set off by dashes — «علي بن أبي حمزة - واسم أبي حمزة سالم - البطائني» — is
    # dropped whole when it opens on prose, so the nisba after it is not cut off with it. A
    # dash before a name («… بن علي بن - الحسين») is a line break, and only it goes.
    i = 0
    while i < len(words):
        if words[i] in ("-", "–") and i + 1 < len(words) and PROSE.fullmatch(words[i + 1]):
            close = next((j for j in range(i + 2, min(len(words), i + 12))
                          if words[j] in ("-", "–")), None)
            if close is not None:
                del words[i:close + 1]
                continue
        i += 1
    for word in words:
        if word == '"':
            if quoted is None:
                quoted = []
            else:
                quoted = None
            continue
        if quoted is not None:
            quoted.append(word)
            continue
        if not ARTIFACT.fullmatch(word):
            kept.append(word)
    if quoted is not None:          # an opening mark never closed is not a variant
        kept += ['"'] + quoted
    # «و» alone is the salutation's «عليه و آله» inside a name, and only a stray at its end.
    while kept and kept[-1] in ("بن", "ابن", "بنت", "و"):
        kept.pop()
    return kept


def _second_man(words, after):
    """Where the man who reports from the subject starts, in a citation's opening words.

    «after» is what follows the cut. The text after «عن» often repeats the subject's own name
    («يحيى الحذا زكريا الخزاز عن يحيى الحذا»), and then that is where he ends. Otherwise the
    reporter is the last name that opens a new man: an ism with «بن» after it, a «عبد …» with
    «بن» after it, or a kunya, none of them following a «بن» that would make it a father's name.
    """
    folded = [normalize_arabic(w) for w in words]
    echo = []
    for word in after[1:]:
        if PROSE.fullmatch(word.strip('،,.:')):
            break
        echo.append(normalize_arabic(word))
    echoed = bool(echo) and 0 < len(echo) < len(folded) and folded[:len(echo)] == echo
    starts = []
    for i in range(1, len(words)):
        word, before = folded[i], folded[i - 1]
        if before in {"بن", "ابن", "بنت", "ابو", "ابي", "ابا", "ام", "عبد"} or word.startswith("و"):
            continue
        nxt = folded[i + 1] if i + 1 < len(words) else ""
        third = folded[i + 2] if i + 2 < len(words) else ""
        # A nisba closes a name and does not open one: in «شرحبيل الكندي ابن مسكان» the
        # second man is «ابن مسكان», and «الكندي» is the first man's.
        nisba = word.startswith("ال") and word.endswith(("ي", "ى"))
        if word == "ابن" and before.startswith("ال") and before.endswith(("ي", "ى")):
            starts.append(i)
        elif not nisba and (nxt in {"بن", "ابن"} or (word == "عبد" and third in {"بن", "ابن"})
                            or word in {"ابو", "ابي"}):
            starts.append(i)
    # The echo is the stronger evidence only where it ends on a man's beginning: «علي بن عبد
    # الله البجلي عمرو بن سعيد عن علي بن عبد الله» echoes three words of a five-word name.
    if echoed and (len(echo) in starts or not starts):
        return len(echo)
    return starts[-1] if starts else None


def name_only(heading):
    """A heading with the prose cut off it, or the heading unchanged when it carries none.

    The printed page's own marks are taken out either way, so a heading carrying one is not
    a clean heading."""
    if not heading:
        return heading
    words = _tidy(heading.split())
    for position, word in enumerate(words):
        if position and words[position - 1] in AFTER_NASAB + ("عبد",):
            continue   # «محمد بن المعروف», «عبد الجليل»: a name, not a name and a remark
        bare = word.strip('،,.:')
        if bare == "صالح":
            if position + 1 < len(words) and words[position + 1] in PRAISE_AFTER:
                bare = "PRAISE"
            else:
                continue
        if bare != "PRAISE" and not PROSE.fullmatch(bare):
            continue
        kept = words[:position]
        # «عنه» followed by a name is «… and so-and-so reports from him»: the man before it
        # is the subject. Followed by the chain or nothing, the man before it is the reporter.
        reporter_after = (bare == "عنه" and position + 1 < len(words)
                          and not PROSE.fullmatch(words[position + 1].strip('،,.:')))
        if bare in CITATION and not reporter_after:
            second = _second_man(kept, words[position:])
            if second:
                kept = kept[:second]
        while kept and kept[-1] in ("بن", "ابن", "بنت", "و"):
            kept.pop()
        cut = ' '.join(kept).strip(' -،,')
        if not cut or (len(cut.split()) == 1 and (cut in HANGING or bare not in ONE_WORD_OK)):
            return ' '.join(words)
        return cut
    return ' '.join(words)


# A page name and a genealogy are not the same thing. Al-Najāshī opens his entry on Ibn
# Adhinah with twenty-five generations back to ʿAdnān, because an entry's first line is
# where a book establishes who it is talking about; every citation after it, al-Najāshī's
# own included, writes «عمر بن أذينة». Taking the anchor entry's opening line as the man's
# name put the whole nasab in the page's heading, in its slug, and in every chain list that
# names him. So: where the anchor's name runs past a nasab's length, the page takes the
# fullest heading a book actually files him under that still fits, and prints the long form
# once in the body under his other names.
NASAB_IS_LONG = 7      # «a bn b bn c bn d» is seven words — a name; eight is a lineage
HEADING_IS_ENOUGH = 3  # «عمر بن أذينة»: his own name and one link, at the very least

# A heading the books themselves call a copyist's slip, set right by hand because no rule can
# tell which slip a book is flagging. Each entry here needs two things and gets neither from a
# machine: a rijālī saying in so many words that the form is corrupt, and the form he says is
# right. Only a name one of this man's own books heads him under is accepted (the guard below),
# so this corrects which heading wins, never invents one.
#
# A majority rule was measured instead and refused. Taking the form most of a man's own entries
# open with would move 374 headings, and what it moves them to is often worse: «محمد بن عبيد
# الله بن أبي رافع» becomes «محمد بن عبيد», a name cut in the middle of his father's. 183 pages
# carry a book flagging a slip somewhere in the entry, but most of those flags are about a date
# or a chain, not the heading, so the class wants reading, not a pattern.
HEADING_CORRECTED = {
    # Jāmiʿ al-Ruwāt: «في كتب الرجال الحسن بن حمزة بغير توسط محمد، وهو الموافق لما في كتب
    # النسب، والظاهر أن توسطه سهو، ولعل منشأه أن كنيته أبو محمد فصحّف ابن محمد» — the rijāl
    # books have him without «محمد» in the middle, which agrees with the genealogies, and the
    # insertion is apparently a slip from his kunya Abū Muḥammad. al-Khoei says the same of the
    # same form: «الظاهر وقوع السهو في نسخة الرجال... من جهة إضافة جملة (ابن محمد)». al-Najāshī
    # and al-Fihrist both head him without it; Rijāl al-Ṭūsī, which carries the slip, was the
    # anchor, so the slip was the page's name.
    "n000164": "الحسن بن حمزة العلوي الطبري",
    # al-Khoei: «محمد بن الحسن البرناني ... ولا شك في أنه من غلط النسخة، والصحيح محمد بن الحسن
    # البراثي» — al-Kashshī's shaykh, whom al-Ṭūsī's copy heads «البرناني». His own Khoei
    # entry is headed «محمد بن الحسن البراثي».
    "n012308": "محمد بن الحسن البراثي",
    # al-Ardabīlī heads him by his kunya, «أبو على الأشعري اسمه محمد بن عيسى بن عبد الله بن سعد»;
    # al-Khoei by his name. The kunya alone hid the father of Aḥmad b. Muḥammad b. ʿĪsā, whose
    # «والد أبي جعفر» entry was filed under al-Yaqṭīnī for want of a page that said who he was.
    "n035674": "محمد بن عيسى بن عبد الله الأشعري",
    # al-Najāshī heads him «هاشم», al-Kashshī «هشام». al-Khoei on al-Najāshī's entry: «والظاهر
    # أن ما في الكشي من أن اسمه هشام هو الصحيح، فإن الموجود في الروايات وفي مشيخة الفقيه: هشام بن
    # إبراهيم، وأما هاشم بن إبراهيم العباسي ... فلم نجد له ولا رواية واحدة». The chains here agree
    # (two «هشام», no «هاشم»). The reviewed merge of 2026-12-11 left al-Najāshī's anchor heading.
    "n001193": "هشام بن إبراهيم العباسي",
    # Ṭūsī, al-Ardabīlī and twenty-two chains print «عبد الله بن الحسن المؤدب»; the merged
    # page kept that heading but took its English from al-Khoei's «الحسين» entry.
    "n024247": "عبد الله بن الحسن المؤدب",
    # Not a slip but a heading cut short: al-Kashshī's line is «في إبراهيم بن عبد الحميد
    # الصنعاني», and the extraction kept «ابراهيم بن عبد الحميد», which is also al-Asadī's
    # page. al-Khoei heads him «إبراهيم بن عبد الحميد الصنعاني».
    "n077383": "إبراهيم بن عبد الحميد الصنعاني",
}


def _nasab_links(name):
    """The names in a nasab, with the «بن» and the prose words between them dropped."""
    return [normalize_arabic(word) for word in name.split()
            if word not in NOT_A_NAME_WORD and normalize_arabic(word)]


def short_heading(long_name, headings):
    """The fullest heading among «headings» that names the man without reciting his line.

    A candidate has to be his: it opens on the same ism, and every name in it is a name the
    long form carries, so «ابن أذينة البصري» — which adds a nisba the nasab never had — is
    not silently promoted over what the books print. Nothing qualifying means the long form
    stays: a nasab cut at a point no book cuts it is a name we invented.
    """
    words = long_name.split() if long_name else []
    if len(words) <= NASAB_IS_LONG:
        return long_name
    mine = _nasab_links(long_name)
    if not mine:
        return long_name
    best = None
    for heading in sorted(set(headings), key=lambda h: (-len(h.split()), h)):
        parts = heading.split()
        if not HEADING_IS_ENOUGH <= len(parts) <= NASAB_IS_LONG:
            continue
        if name_only(heading) != heading:
            continue
        links = _nasab_links(heading)
        if not links or links[0] != mine[0] or not set(links) <= set(mine):
            continue
        best = heading
        break
    return best or long_name


# Al-Khoei sets a man's nisba apart from his name with a colon of its own: «عمرو بن شمر: اليماني:
# يرفع الحديث إلى علي». The extraction took the first colon for the end of the heading, so 478
# pages drawn from his book alone were headed by the bare name. For 143 of them that bare name
# is also another man's page, and the Yamānī who narrates «raised to ʿAlī» sat under the same
# heading as ʿAmr b. Shimr al-Juʿfī, read by a reviewer as a duplicate of him. The nisba is
# the book's own way of telling the two apart, so the heading carries it.
KHOEI_NISBA = re.compile(r'([^:]{2,80}):\s*((?:ال\S+[\s،]*){1,3}):')
NOT_A_NISBA = {"الشيخ"}  # an honorific: «إبراهيم بن سليمان القطيفي: الشيخ: فاضل»


def khoei_nisba(entry):
    """The nisba al-Khoei prints after the heading of «entry», as a list of words, or []."""
    if entry.get("book") != "khoei" or not entry.get("heading_ar"):
        return []
    found = KHOEI_NISBA.match(khoei_headings.opening(entry["heading_ar"], entry.get("text_ar") or ""))
    if not found or normalize_arabic(found.group(1)) != normalize_arabic(entry["heading_ar"]):
        return []
    words = [w.strip(".،,") for w in found.group(2).replace("،", " ").split()]
    if "المذهب" in words:   # «العلوي، الزيدي المذهب»: his doctrine, not where he is from
        words = words[:max(words.index("المذهب") - 1, 0)]
    return [w for w in words if w and w not in NOT_A_NISBA]


# He also breaks a long name across the colon: «علي بن إبراهيم: ابن مهزيار: روى الشيخ…». The
# heading line ends at the first colon, so 821 entries were filed under the opening words alone:
# seven men — Ibn Mahziyār, al-Ṭāliqānī, Ibn al-Muʿallā, a son of Imam al-Kāẓim's son — each had
# a page headed «علي بن إبراهيم», and a search for the name returned seven cards no reader could
# tell apart. The words after the colon are the rest of his name, so the heading carries them.
KHOEI_LINEAGE = re.compile(r'([^:]{2,80}):\s*(ابن\s[^:،.\n]{1,200}?)\s*(?:[:،.]|$)')
# «ابن أخي أبي ذر», «ابن عم علي بن الحكم»: how he is related to somebody, which the books use to
# tell him apart and the heading keeps — but as «ابن», since it is not a link in his own line.
RELATION_WORDS = re.compile(r'^ابن\s+(?:أخي|أخيه|اخي|أخ|أخت|اخت|أخته|عم|عمه|خال|خاله|بنت|ابنة|امرأة|'
                            r'امراة|أم|زوجة)(?:\s|$)')
HONORIFIC = re.compile(r'\s*[-(]*\s*(?:عليهما|عليهم|عليه)\s+السلام\s*[-)]*'
                       r'|\s*[-(]*\s*(?:رحمه|رحمهما|رضي)\s+الله(?:\s+عنه)?\s*[-)]*'
                       r'|\s*[-(]*\s*(?:قدس\s+سره|رضوان\s+الله\s+عليهما?)\s*[-)]*')


def khoei_lineage(entry):
    """«entry»'s heading with the rest of the name al-Khoei prints after its colon, or None."""
    if entry.get("book") != "khoei" or not entry.get("heading_ar"):
        return None
    found = KHOEI_LINEAGE.match(khoei_headings.opening(entry["heading_ar"], entry.get("text_ar") or ""))
    if not found or normalize_arabic(found.group(1)) != normalize_arabic(entry["heading_ar"]):
        return None
    rest = HONORIFIC.sub(" ", found.group(2))
    rest = re.sub(r"\s*\([^)]*\)", "", rest)       # «حورا (حوزا) (حواد)»: the variant readings
    rest = re.sub(r"\s+-\s+.*$", "", rest)          # «- رضي الدين -»: an aside, and what follows
    rest = " ".join(rest.split())
    if not RELATION_WORDS.match(rest):
        rest = "بن" + rest[len("ابن"):]
    whole = name_only(found.group(1).strip() + " " + rest)
    # Cut back to the opening words, the colon was only a colon: «X: ابن فلان روى عنه…»
    if not whole or normalize_arabic(whole) == normalize_arabic(entry["heading_ar"]):
        return None
    return whole


def tell_apart_shared_headings(documents):
    """Lengthen a shortened heading that other pages share, along the man's own lineage.

    The page is headed by the name the books cite him by (short_heading), which is what a
    reader knows him as — but when that name is also another man's heading, the cards in a
    search are indistinguishable. Al-Jawwānī, whose lineage in al-Najāshī runs eighteen words
    to ʿAlī, was headed «علي بن إبراهيم» beside four other men headed exactly so. His heading
    is lengthened link by link along that lineage, the book's own words, until no other page
    holds it, and no further than a name's length. A page whose heading is all the books give
    him is left alone: there is nothing of his to add. Returns how many were lengthened.
    """
    live = [d for d in documents if not d.get("moved_to") and d.get("display_ar")]
    taken = Counter(normalize_arabic(d["display_ar"]) for d in live)
    lengthened = 0
    for doc in sorted(live, key=lambda d: d["person_id"]):
        heading, nasab = doc["display_ar"], doc.get("nasab_ar")
        if not nasab or taken[normalize_arabic(heading)] < 2:
            continue
        words = nasab.split()
        if normalize_arabic(" ".join(words[:len(heading.split())])) != normalize_arabic(heading):
            continue
        better = None
        for k in range(len(heading.split()) + 1, min(len(words), NASAB_IS_LONG) + 1):
            # whole links only: it ends where the next «بن» begins, or where the lineage does —
            # not inside «رأس المذري» or «عبد الله»
            if words[k - 1] in FILLER_WORDS or (k < len(words) and words[k] not in ("بن", "ابن")):
                continue
            candidate = " ".join(words[:k])
            if name_only(candidate) != candidate:
                break
            if not taken[normalize_arabic(candidate)]:
                better = candidate
                break
        if not better:
            continue
        taken[normalize_arabic(heading)] -= 1
        taken[normalize_arabic(better)] += 1
        old_en = doc.get("display_en") or ""
        english, made = english_for_heading(better, doc.get("names_en") or [], TRANSLITERATION)
        english = transliterate.respell(better, english)
        english, _ = transliterate.checked_english(better, english, doc.get("names_en") or [],
                                                   TRANSLITERATION)
        english = english_heading_tidy(english)
        doc["display_ar"], doc["display_en"], doc["display_en_made"] = better, english, made
        doc["slug"] = slugify(english or "")
        if better == nasab:
            doc["nasab_ar"] = None
        # the blurb opens on his name
        if old_en and english and (doc.get("blurb") or "").startswith(old_en):
            doc["blurb"] = english + doc["blurb"][len(old_en):]
        if (doc.get("blurb_ar") or "").startswith(heading):
            doc["blurb_ar"] = better + doc["blurb_ar"][len(heading):]
        lengthened += 1
    return lengthened


# A heading may not stop on a word that needs the next one: «… بن» is half a link, and «… بن
# عبد» half of «عبد الله».
FILLER_WORDS = {"بن", "ابن", "بنت", "عبد", "عبيد", "أبي", "ابي", "أبو", "ابو", "أبا", "ابا", "أم", "ذي",
                "ذو"}


# The name of a book is not the name of its author. Ḥammād b. ʿĪsā's «مسائل التلميذ» («the
# student's questions») gave him the alias «التلميذ», listed on his page beside his kunya.
TITLE_WORD_BEFORE = re.compile(r'(?:كتاب|كتابه|كتب|مسائل|رسالة|رسالته|رسائل|جوابات|تصنيف|'
                               r'مصنف)\s*["«“]?\s*$')


def a_books_title(alias, texts):
    """Whether «alias» enters his entries as (part of) the title of a book.

    Its first appearance in every entry that has it must follow a title word; a later one
    is the book's note on its title — «وتحت الترجمة بخط … القزويني: التلميذ حماد بن عيسى»,
    the student of the title is Ḥammād — and not a second, independent use of the name.
    """
    # «كتاب سليم بن قيس», «تصنيف يونس مولى آل يقطين»: a man's name after the word is the
    # author's name, his own or another's, never a title
    if re.search(r"(?:^|\s)(?:بن|ابن|بنت|مولى|أبو|ابو|أبي|ابي|أبا)(?:\s|$)", alias):
        return False
    firsts = [match.start() for text in texts
              for match in [re.search(re.escape(alias), text)] if match]
    if not firsts:
        return False
    return all(TITLE_WORD_BEFORE.search(text[max(0, match.start() - 16):match.start()])
               for text in texts for match in [re.search(re.escape(alias), text)] if match)


def english_for_heading(arabic, aliases, table):
    """A book's own spelling of this heading where one exists, else ours.

    Shortening the Arabic strands the English: the anchor's English name is the long form,
    or in two cases a truncation ending in an ellipsis, which is not a name at all. The
    spelling a book printed is still better than the one we generate, so the aliases are
    searched for it first, folded, before falling back to the table.
    """
    made = transliterate.english_for(arabic, table)
    if not made:
        return None, False
    def fold(text):
        return re.sub(r"[^a-z]", "", text.lower())
    target = fold(made)
    for alias in aliases:
        if fold(alias) == target:
            return alias, False
    return made, True


NOT_A_NAME_WORD = {"بن", "ابن", "أبو", "أبي", "أبا", "ال", "عن", "مولى"}


def another_mans_name(person, alias):
    """Is this «alias» the full name of somebody else, read out of the subject's entry?

    al-Khoei's entry on Zurara names Muhammad b. Muslim in the course of discussing a
    report, and phase 1 recorded «محمد بن مسلم» as a name of Zurara. The chain search was
    taught to ignore the aliases for exactly this reason, but his Names tab went on offering
    another man's name as his, which to a rijali reads as a merge we have made and cannot
    defend.

    A name is somebody else's when all three hold: it is a full name rather than a kunya or
    a bare ism — «أبو سعيد» and «أسلم» are how the books legitimately name a man by
    something his own heading does not contain — it is the heading some other person is
    filed under, and it shares no word with any name this person is headed by. 309 aliases
    in the corpus answer to that, from al-Khoei and Mamaqani above all, which is where a
    long discursive entry names the most other men.
    """
    words = normalize_arabic(alias).split()
    if len(words) < 3 or not ({"بن", "ابن"} & set(words)):
        return False
    form = normalize_arabic(alias)
    own = {normalize_arabic(n["value"]) for n in (person.get("primary_names") or [])
           if n.get("value")}
    if person.get("primary_arabic_name"):
        own.add(normalize_arabic(person["primary_arabic_name"]))
    if form in own:
        return False
    # «محمد بن مسلم مضمرة» is «محمد بن مسلم» with a word about the form of the report stuck
    # on the end, so the first three words of a name are what is looked up: the man they
    # belong to is filed under them whatever follows.
    if not (HOLDERS.get(form) or PREFIXES.get(" ".join(words[:3]))):
        return False
    mine = {word for name in own for word in name.split()
            if word not in NOT_A_NAME_WORD and len(word) > 1}
    theirs = {word for word in words if word not in NOT_A_NAME_WORD and len(word) > 1}
    return not (mine & theirs)


def another_mans_english(person, alias):
    """The same rule on the transliterated side, where «Muhammad bin Muslim» sat under
    Zurara for the same reason its Arabic did."""
    words = fold_english(alias).split()
    if len(words) < 3 or not ({"ibn", "bin", "b"} & set(words)):
        return False
    form = fold_english(alias)
    own = {fold_english(person.get("primary_english_name") or "")}
    own |= {fold_english(n["value"]) for n in (person.get("english_aliases") or [])
            if n.get("value") and n["value"] == person.get("primary_english_name")}
    if form in own:
        return False
    if not (ENGLISH_HOLDERS.get(form) or ENGLISH_PREFIXES.get(" ".join(words[:3]))):
        return False
    skip = {"ibn", "bin", "b", "abu", "abi", "al", "bint"}
    mine = {word for name in own for word in name.split() if word not in skip and len(word) > 1}
    theirs = {word for word in words if word not in skip and len(word) > 1}
    return not (mine & theirs)


def whole_arabic(name):
    """The full Arabic of a name where the corpus itself can give it, else None."""
    if ARABIC_RANGE.search(name):
        return normalize_arabic(name)
    arabic = TRANSLITERATED.get(fold_english(name))
    return normalize_arabic(arabic) if arabic else None


def one_man(name):
    """The key under which one man's name is counted, whichever script a book spelled it in."""
    return whole_arabic(name) or fold_english(name)


def sources_by_name(statements, stated_keys, key_of, text_for, own_words=None):
    """«Ibn Abi 'Umayr → [al-Najashi, Khoei]»: each man once, with who records the link.

    A teacher named by four books is better evidence than one named in a single chain note,
    and the page cannot show that unless the books travel with the name.

    Each link also carries whether a book *states* it of this man. Khoei indexes the chains a
    man stands in as well as writing him up, and the extraction read both: 96 of Zurara's
    «students» come from «وقع بعنوان زرارة في إسناد كثير من الروايات» — the list of 2,094
    chains he appears in — and not from anything a book says about his pupils. Both are true
    and they are not the same claim, so they are not mixed.
    """
    found = {}
    for item in statements:
        name = (item.get("value") or "").strip()
        if not name:
            continue
        kind = relation_kind(name)
        if kind == "formula":
            continue
        # keyed by the man, not by the spelling, so one pupil is one row
        held = found.setdefault(one_man(name), {"name": name, "kind": kind,
                                                "names": [], "absent": []})
        if ARABIC_RANGE.search(name) and not ARABIC_RANGE.search(held["name"]):
            held["name"] = name          # the book's own script wins the display
        elif not ARABIC_RANGE.search(held["name"]) and len(name) > len(held["name"]):
            held["name"] = name          # otherwise the fuller of two Latin spellings
        book = item.get("source_book")
        key = item["key"] if item.get("read") else key_of(book, item.get("source_pages") or [])
        if key not in stated_keys:
            # an index of chains, not a book's statement: it names no passage to test
            held.setdefault("indexed", []).append(book)
            held["read"] = held.get("read") or bool(item.get("read"))
            continue
        # A book states this of him; the question is whether its entry names the man. The
        # audit scored the relation fields lowest of the six, and at the level of one name
        # only 34.4% of 771 were upheld. Set aside the ones the passage does not hold and
        # the rest read 73.3%, at the cost of 7 names in 419 that an auditor would have kept.
        # «أبوه» read from «روى عن أبيه» stands in the entry in another case
        # and what khoei_relations read there needs no second test: «كرام», «محسن بن أحمد»
        says = "named" if item.get("read") else \
            relation_evidence.names_him(name, text_for(key), whole_arabic, fold_english)
        if says == "named" and not item.get("read") and own_words is not None and relation_evidence.relayed_only(
                name, text_for(key), whole_arabic, own_words):
            # in the chain the book was handed down by, above the man who heard it from him
            HANDED_ON["a pupil who only hands his book down further up, set aside"] += 1
            held.setdefault("relayed", []).append(book)
            continue
        (held["absent"] if says == "absent" else held["names"]).append(book)

    rows = []
    for held in found.values():
        if held.get("relayed") and not (held["names"] or held["absent"] or held.get("indexed")):
            continue
        books = held["names"] or held["absent"] or held.get("indexed") or []
        # An Arabic page should not read «روى عنه Abu al-Hasan Musa». Where the books
        # themselves spelled this man's name in Arabic somewhere in the corpus, that
        # spelling is what an Arabic reader gets; where they never did, the Latin stands.
        name_ar = (held["name"] if ARABIC_RANGE.search(held["name"])
                   else TRANSLITERATED.get(fold_english(held["name"])))
        rows.append({"name": held["name"], "name_ar": name_ar, "kind": held["kind"],
                     "books": [BOOK_TITLE.get(b, b) for b in dict.fromkeys(books)
                               if BOOK_TITLE.get(b, b)],
                     "books_ar": [BOOK_TITLE_AR[b] for b in dict.fromkeys(books)
                                  if BOOK_TITLE_AR.get(b)],
                     "stated": bool(held["names"]),
                     # a book states it, and the entry it states it in does not name the man
                     # unless his index of chains, read here, has the name after all
                     "unsaid": not held["names"] and bool(held["absent"]) and not held.get("read")})
    return sorted(rows, key=lambda x: (not x["stated"], x["unsaid"],
                                       -len(x["books"]), x["name"]))[:600]


# One Imam, one row. A man's Imams used to be listed exactly as each book spelled them, so
# Zurāra's «Narrated from the Imams» line carried fifteen rows for four people —
# «أبي عبد الله (ع)», «Abu Abdullah (al-Sadiq)», «al-Sadiq», «الصادق», «Imam al-Sadiq» and
# «Ja'far al-Sadiq» all for the sixth — and meanwhile the bare «أبي جعفر», which in his chains
# is al-Bāqir, stood among his human teachers because relation_kind() declines to call a bare
# kunya an Imam. That caution is right in general (a bare «أبو عبد الله» in a stranger's list
# is often a man) and wrong for a companion of the Imams listing the man he narrated from, so
# the kunya is read against the Imams the subject himself kept company with: «أبي جعفر» is
# al-Bāqir or al-Jawād, and for a man whom the books place under al-Bāqir and al-Ṣādiq only
# al-Bāqir is possible. Where the subject's own Imams do not leave exactly one, the kunya
# stays a person, because the books leave it open too (imams.py: «left undecided»). It is
# applied to the teachers side only: an Imam never narrates from a narrator, so «أبو جعفر» in
# the list of a man's pupils (24 times) is a man, and is left alone.
BLESSING = re.compile(r"عليه السلام|عليهما السلام|عليهم السلام|عليه السّلام|\(ع\)|\(عج\)|"
                      r"صلى الله عليه وآله|صلى الله عليه وآله وسلم|^الإمام\s+|^الامام\s+|^امام\s+")
PAREN = re.compile(r"\(([^)]*)\)")
IMAM_STATS = Counter()
KHOEI_JOINED = khoei_relations.joined_entries()
KHOEI_NAMES_MISSED = khoei_relations.names_missed_data()
# Titles read against the entry: an English name that was another man's («Hammad» for «حامد»),
# an Arabic one a misprint had split, or one man's page headed by a line on two or three.
TITLES_PUT_RIGHT = khoei_relations._data("titles_put_right_2026-12-30.json")


def title_put_right(entry_keys, display_ar, display_en, names_en):
    """(Arabic, English, the names left) for a page one of whose entries had its title read.

    Only while the page still carries the title that was read; the wrong English is not kept
    among his other names either."""
    for key in sorted(entry_keys):
        read = TITLES_PUT_RIGHT.get(key)
        if read and normalize_arabic(read["was"]) == normalize_arabic(display_ar):
            wrong = read.get("not") if read.get("en") else None
            return (read.get("ar") or display_ar, read.get("en") or display_en,
                    [n for n in names_en if n != wrong])
    return display_ar, display_en, names_en
KHOEI_TESTED = Counter()
HANDED_ON = Counter()  # was also named RELAYED, which shadowed the table of quoted rijālīs
REREAD = Counter()
#: Grades a reviewer read and quoted from a man's own entry, where no lexicon can read them:
#: {source key: {"grade", "quote", "by"}}. scripts/data/narrators/reread_grades_*.json.
REREAD_GRADES = {}
for _path in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data",
                                           "narrators", "reread_grades_*.json"))):
    for _item in json.load(open(_path, encoding="utf-8")):
        REREAD_GRADES[_item["source_key"]] = _item
# «Abu al-Hasan (AS)», «Abu Abdillah (as)»: the bracket is the blessing, not a note about which
# man is meant, and a bracket that is a note is what keeps a row a person below. 91 Imams stood
# among men's human teachers for it.
HONORIFIC_PAREN = re.compile(r"\(\s*(AS|as|A|a\.s\.?|ʿa|pbuh|peace be upon him|alayhi al-salam|"
                             r"عليه السلام|عليهما السلام|ع)\s*\)")
# The kunya alone, in English: imams.identify reads Arabic, so «Abu Ja'far» never reached it.
EN_KUNYA = ((r"abu al-hasan", "أبي الحسن"), (r"abu (abd ?allah|abdillah|abdullah)", "أبي عبد الله"),
            (r"abu jafar", "أبي جعفر"), (r"abu ibrahim", "أبي إبراهيم"),
            (r"abu muhammad", "أبي محمد"), (r"amir al-muminin", "أمير المؤمنين"))


def _fold_latin(text):
    """«al-Kazhim», «Mu'minin», «al-Ridha» to the roster's own spelling of them."""
    low = "".join(c for c in unicodedata.normalize("NFKD", text.lower())
                  if not unicodedata.combining(c))
    low = re.sub(r"['ʿʾ`]", "", low)
    return re.sub(r"[dz]h", "z", low)


_KUNYA_CASE = re.compile(r"^اب[وا] ")
#: An Imam's nasab carried one generation further than the roster holds it: Ḥammād b. ʿĪsā's
#: «جعفر بن محمد بن علي» (Kitāb al-Ḍuʿafāʾ) is al-Ṣādiq, and joined by name it went to a
#: fourth-century Qummī. Only names no ordinary contemporary is known by; «علي بن محمد بن
#: علي» is left out, a dozen Qummīs bore it. settle_imams still takes one only for a man the
#: books put in that Imam's company.
_FULLER_NASAB = {normalize_arabic(k): v for k, v in {
    "جعفر بن محمد بن علي": "i06", "موسى بن جعفر بن محمد": "i07",
    "علي بن موسى بن جعفر": "i08", "محمد بن علي بن الحسين بن علي": "i05"}.items()}


def _imam_ids(name):
    """Which Imams a relation name could mean: (ids from the base, ids it is qualified with).

    A qualifier in brackets outranks the rest of the name, because «Ali bin al-Husayn
    (al-Sajjad)» contains «al-Husayn» and would otherwise name the third Imam as well.
    """
    name = HONORIFIC_PAREN.sub(" ", name)
    inside = " ".join(PAREN.findall(name))
    base = BLESSING.sub(" ", PAREN.sub(" ", name))
    ids = set(imams.identify(normalize_arabic(base)))
    if not ids:
        # The roster spells a kunya in the genitive, as a chain does («عن أبي الحسن الأول»);
        # an index heading writes the nominative, «أبو الحسن الأوّل», and was read as a man.
        ids = set(imams.identify(_KUNYA_CASE.sub("ابي ", normalize_arabic(base), count=1)))
    if not ids:
        ids = {iid for nasab, iid in _FULLER_NASAB.items()
               if " ".join(normalize_arabic(base).split()[:len(nasab.split())]) == nasab}
    if not ids and not ARABIC_RANGE.search(base):
        bare = " ".join(_fold_latin(base).split())
        for pattern, arabic in EN_KUNYA:
            if re.fullmatch(pattern, bare):
                ids = set(imams.identify(normalize_arabic(arabic)))

    def hints(text):
        found = set()
        low = _fold_latin(text)
        for imam in imams.ROSTER:
            if any(re.search(rf"(?<![a-z]){re.escape(_fold_latin(h))}(?![a-z])", low)
                   for h in imam["en"]):
                found.add(imam["id"])
        found |= set(imams.identify(normalize_arabic(BLESSING.sub(" ", text))))
        return found

    hinted = hints(inside) if inside else set()
    if not hinted and not ARABIC_RANGE.search(name):
        hinted = hints(name)
    return ids, hinted


def titled(name, iid):
    """«Abu al-Hasan (al-Kazhim)», «Abu al-Hasan al-Kadhim», «al-Riḍā (Imam)»: the Imam's own
    title, alone or after his kunya. No ordinary man is written so, which a bare
    «علي بن الحسين» or «Abu al-Hasan» cannot say."""
    if ARABIC_RANGE.search(name):
        return False
    low = " ".join(_fold_latin(HONORIFIC_PAREN.sub(" ", name)).replace("(", " ")
                   .replace(")", " ").split())
    for title in imams.BY_ID[iid]["en"]:
        title = _fold_latin(title)
        if not title.startswith("al-") or title in ("al-husayn", "al-hussain", "al-hasan ibn ali"):
            continue
        if re.search(rf"(?<![a-z]){re.escape(title)}(?![a-z])", low):
            rest = " ".join(re.sub(rf"(?<![a-z]){re.escape(title)}(?![a-z])|\bimam\b", " ",
                                   low).split())
            if not rest or any(re.fullmatch(pattern, rest) for pattern, _ in EN_KUNYA):
                return True
    return False


def which_imam(name, subject_imams):
    """The one Imam this relation name means for this subject, or None."""
    ids, hinted = _imam_ids(name)
    found = ((hinted & ids) or hinted) if hinted else ids
    if not found and BLESSING.search(name) and normalize_arabic(BLESSING.sub(" ", name)) == "الحسن بن علي":
        found = {"i02", "i11"}      # blessed, he is one of the two; the man's own Imams say which
    if len(found) == 1:
        return next(iter(found))
    if found and subject_imams:
        mine = {i for i in found if imams.BY_ID[i]["ordinal"] in subject_imams}
        if len(mine) == 1:
            return next(iter(mine))
    return None


#: «X بن Y» is a nasab an ordinary man can bear — al-Ṭūsī lists a dozen «علي بن الحسين».
_PLAIN_NASAB = re.compile(r"^\S+( بن \S+)+$")
#: A kunya with nothing after it: the Imams bore these and so did many of their companions.
_BARE_KUNYA = re.compile(r"^اب[يوا] (عبد الله|جعفر|الحسن|ابراهيم|محمد|القاسم|الحسين|علي)$")
#: Titles that are one word and name one of the fourteen alone.
_ONE_WORD_TITLES = {"الرضا", "الصادق", "الباقر", "الكاظم", "الجواد", "الهادي", "العسكري",
                    "السجاد", "النبي"}
#: Fāṭima (i13) is one of the fourteen but no Imam: she is not on the Imams list, and
#: Jābir did narrate from her — her row is the one the page has, so it is never dropped.
NOT_IN_THE_LIST = {"i13"}


def only_an_imam(name):
    """The one Imam a name can mean and nobody else: a title, an ordinal kunya, a blessing,
    «علي بن أبي طالب». None for a bare kunya, a bare ism, a plain nasab, or anything else."""
    ids, hinted = _imam_ids(name)
    if (ids | hinted) & NOT_IN_THE_LIST:
        return None
    if not ARABIC_RANGE.search(name):
        # A Latin name only by the Imam's own title, alone or after his kunya: the loose
        # reading finds «al-Husayn» inside "Muhammad ibn al-Husayn" and "al-Husayn ibn
        # Sa'id", and a first build on it dropped 421 ordinary men.
        found = [iid for iid in ids | hinted if titled(name, iid)]
        return found[0] if len(found) == 1 else None
    if hinted:
        # A bracket holding a title, «(الباقر)», settles it; one holding a gloss does not —
        # «الحسين بن سعيد (Al-Husayn ibn Sa'id)», «محمد بن الحسن (الحسين)».
        found = {only_an_imam(part) for part in PAREN.findall(name)} - {None}
        return next(iter(found)) if len(found) == 1 else None
    if len(ids) != 1:
        return None
    iid = next(iter(ids))
    if BLESSING.search(name):
        return iid
    folded = normalize_arabic(BLESSING.sub(" ", PAREN.sub(" ", name)))
    if len(folded.split()) < 2:
        # «الرضا» is a title; «علي», «الحسين» are a man's ism as often as an Imam's
        return iid if folded in _ONE_WORD_TITLES else None
    if _BARE_KUNYA.match(folded):
        return None                     # «أبو عبد الله» is al-Barqī's kunya too
    if _PLAIN_NASAB.match(folded) and "طالب" not in folded:
        return None
    if _KUNYA_CASE.sub("ابي ", folded) in imams.SHARED or folded in imams.SHARED:
        return None
    return iid


def out_of_reach(iid, subject_imams):
    """An Imam the man cannot have heard, measured in years, not in Imams.

    The books file a man under the Imams they knew of him with, and the Imams are not evenly
    spaced: al-Riḍā (203) and al-ʿAskarī (260) are 57 years apart. So an Imam is out of his
    reach only when he died more than 90 years before the first Imam the man is filed under
    — ʿAlī (40) among Ḥammād b. ʿĪsā's teachers (al-Ṣādiq, 148) — or more than 60 years after
    the last. Zayd al-Narsī, filed under al-Ṣādiq, has narrations from al-Kāẓim; Ibn Shammūn,
    filed under al-Jawād and after, lived 114 years and could have heard al-Kāẓim.
    """
    ordinal = imams.BY_ID[iid]["ordinal"]
    if ordinal is None or not subject_imams:
        return False
    died = relations_check.IMAM_DIED
    known = [o for o in subject_imams if o is not None and 0 <= o < len(died)]
    if not known or ordinal >= len(died):
        return False
    return (died[min(known)] - died[ordinal] > relations_check.PUPIL_TOO_LATE
            or died[ordinal] - died[max(known)] > relations_check.TEACHER_TOO_LATE)


def settle_imams(rows, subject_imams, teachers_side):
    """Move an Imam out of the human rows and give each Imam one row under one name."""
    out, held = [], {}
    # An Imam the books already name outright on this side is one the man is known to have
    # narrated from, even where his companionship list does not include him: Zurāra's own
    # generations stop at al-Kāẓim, while al-Fihrist says «عن علي بن الحسين (السجاد)», and the
    # bare «علي بن الحسين» beside it is the same man, not a second teacher.
    named = {imams.BY_ID[i]["ordinal"] for i in (which_imam(r["name"], subject_imams)
                                                 for r in rows if r["kind"] == "imam") if i}
    subject_imams = set(subject_imams) | named
    for row in rows:
        iid = None
        # A Latin row is read through its Arabic as well: "Ja'far bin Muhammad" from the
        # Tanqīḥ index is «جعفر بن محمد», which the roster knows and the transliteration not.
        said = row["name"]
        if not ARABIC_RANGE.search(said) and row.get("name_ar") and not any(_imam_ids(said)):
            said = row["name_ar"]
        if row["kind"] == "imam":
            iid = which_imam(said, subject_imams)
        elif teachers_side and subject_imams and row["kind"] in ("person", "bare"):
            ids, hinted = _imam_ids(said)
            # a parenthesis that is not an Imam's name («Ahmad ibn Muhammad's father») marks a
            # man, and a name with a qualifier the roster does not know is left as written
            if PAREN.search(HONORIFIC_PAREN.sub(" ", said)) and not hinted:
                iid = None
            else:
                iid = which_imam(said, subject_imams)
                # a name that is also an ordinary man's («علي بن الحسين», «جعفر بن محمد») is
                # taken for the Imam only when the subject's own books put him in that Imam's
                # company; otherwise it is whichever man of that name the book meant
                if iid and imams.BY_ID[iid]["ordinal"] not in subject_imams \
                        and not titled(row["name"], iid):
                    iid = None
            if iid:
                IMAM_STATS["a human teacher row that was an Imam"] += 1
        if not iid and teachers_side and row.get("stated") and row["kind"] in ("person", "bare") \
                and BLESSING.search(said):
            iid = only_an_imam(said)    # «روى عن موسى بن جعفر عليهما السلام», where no list has him
        if not iid:
            # A chain index row that can only be an Imam, and not one this man could have
            # heard: «علي بن أبي طالب» among Ḥammād b. ʿĪsā's teachers, «أبو الحسن» among
            # anyone's pupils. It is the far end of a chain the index summarised, not a
            # teacher, and filing it under the Imams would say he narrated from them. Only
            # an index row goes — a book's own statement stays — and only a name no ordinary
            # man bears: a bare kunya or a plain «X بن Y» may still be a man.
            # On the pupils' side always — no Imam took hadith from a narrator. On the
            # teachers' side only when the Imam is out of his reach (out_of_reach).
            only = None if row.get("stated") else only_an_imam(said)
            if only and (not teachers_side or out_of_reach(only, subject_imams)):
                IMAM_STATS["an index row naming an Imam he could not have heard, dropped"] += 1
                continue
            out.append(row)
            continue
        imam = imams.BY_ID[iid]
        mate = held.get(iid)
        if mate is None:
            mate = dict(row, name=imam["name_en"], name_ar=imam["name_ar"], kind="imam",
                        imam_id=iid, books=[], books_ar=[], stated=False, unsaid=True)
            held[iid] = mate
            out.append(mate)
        else:
            IMAM_STATS["Imam rows folded into one"] += 1
        for book in row["books"]:
            if book not in mate["books"]:
                mate["books"].append(book)
        for book in row.get("books_ar") or []:
            if book not in mate["books_ar"]:
                mate["books_ar"].append(book)
        mate["stated"] = mate["stated"] or row["stated"]
        mate["unsaid"] = mate["unsaid"] and row["unsaid"]
    return out


def join_names(names):
    """«A, B and C» — a list as a sentence reads it."""
    names = list(names)
    if len(names) <= 1:
        return names[0] if names else ""
    return ", ".join(names[:-1]) + " and " + names[-1]


ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def arabic_digits(value):
    """«150» -> «١٥٠»: an Arabic page reads its own numerals."""
    return str(value).translate(ARABIC_DIGITS) if value is not None else None


#: What a scholar in these books says of a listing under an Imam, in his own words. We say nothing
#: of our own: a listing nobody in the books questions carries no note, however odd its dates.
GENERATION_NOTES = json.loads((Path(__file__).resolve().parents[1] / "data" / "narrators"
                               / "generation_notes.json").read_text(encoding="utf-8"))
_WOMAN = re.compile(r"^(?:أم|ام) |(?:^| )(?:بنت|ابنة) ")


def generation_notes(entries):
    """The notes whose passages stand among these entries, each checked against its entry."""
    out = []
    for entry in entries:
        for note in GENERATION_NOTES.get(entry.get("source_key"), []):
            if " ".join(note["quote_ar"].split()) not in " ".join((entry.get("text_ar") or "").split()):
                raise SystemExit(f"{entry['source_key']}: the quoted words are not in the entry")
            book = entry["source_key"].split(":")[0]
            out.append({"source_key": entry["source_key"], "book_title": BOOK_TITLE[book],
                        "book_title_ar": BOOK_TITLE_AR.get(book), "pages": entry.get("pages") or [],
                        "quote_ar": note["quote_ar"], "quote_en": note["quote_en"],
                        "rejects": note.get("rejects") or []})
    return out


#: Imams named by our reading, against the entries' words.
IMAMS_SAID = Counter()


def said_sentence(said_of, name_ar=None, woman=False):
    """What the entries say of him and the Imams, by book, where no chapter lists him:
    «al-Khoei's Mu'jam says {who} narrated from al-Ṣādiq.» Arabic when an Arabic name is given.

    An Imam he served or met is left to the strip and the entry: the words for it are too many
    to put in one sentence without choosing for the book."""
    arabic, out = name_ar is not None, []
    titles, names = (BOOK_TITLE_AR, IMAM_NAMES_AR) if arabic else (BOOK_TITLE, IMAM_NAMES)
    for how in ("listed", "narrated"):
        for book in dict.fromkeys(s["book"] for s in said_of.values()):
            whom = [names[k] for k in sorted(said_of)
                    if said_of[k]["how"] == how and said_of[k]["book"] == book]
            if not whom or not titles.get(book):
                continue
            if arabic:
                out.append("في " + titles[book] + ": " + (name_ar + " " if name_ar and not out else "")
                           + ("من أصحاب " if how == "listed" else "روت عن " if woman else "روى عن ") + join_names_ar(whom) + ". ")
            elif how == "listed":
                out.append(f"{titles[book]} counts {{who}} among the companions of {join_names(whom)}. ")
            else:
                out.append(f"According to {titles[book]}, {'{he}' if out else '{who}'} narrated from "
                           f"{join_names(whom)}. ")
    return "".join(out)


def join_names_ar(names):
    """«الصادق والكاظم والرضا» — wa- binds to the word that follows it, so no space after it."""
    names = [n for n in names if n]
    return " و".join(names)


# The city clause of the Arabic blurb, for the forms the books actually use. The field is free
# text in eight books' hands — 5,700 distinct values, half of them tribes or nisbas — so
# anything unmapped is left out of the Arabic sentence rather than transliterated back by guess.
# The tribes and the towns the books name most often, in the Arabic they were named in.
# These are not translations: «Ansar» and «Banu Asad» are English spellings of «الأنصار» and
# «بني أسد», and an Arabic page printing the spelling back is the error. 2,588 city facts had
# no Arabic at all, and these are the forms that account for most of them.
TRIBES_AND_TOWNS_AR = {
    "ansar": "الأنصار", "ansari": "الأنصاري", "hamdan": "همدان", "hamdani": "الهمداني",
    "banu asad": "بنو أسد", "asad": "أسد", "asadi": "الأسدي",
    "azd": "الأزد", "azdi": "الأزدي", "banu hashim": "بنو هاشم", "hashimi": "الهاشمي",
    "quraysh": "قريش", "qurashi": "القرشي", "shayban": "شيبان", "shaybani": "الشيباني",
    "banu shayban": "بنو شيبان", "tamim": "تميم", "tamimi": "التميمي",
    "bajila": "بجيلة", "bajali": "البجلي", "khath'am": "خثعم", "kinda": "كندة",
    "kindi": "الكندي", "khuza'a": "خزاعة", "khuzai": "الخزاعي", "juhayna": "جهينة",
    "nakha": "النخع", "nakhai": "النخعي", "hadrami": "الحضرمي", "ijli": "العجلي",
    "mosul": "الموصل", "mawsili": "الموصلي", "ray": "الري", "rayy": "الري",
    "razi": "الرازي", "astarabad": "أستراباد", "astarabadi": "الأستراباذي",
    "amili": "العاملي", "jabal amil": "جبل عامل", "hilla": "الحلة", "hilli": "الحلي",
    "isfahan": "أصفهان", "isfahani": "الأصفهاني", "ahwaz": "الأهواز", "ahwazi": "الأهوازي",
    "sana": "صنعاء", "yemen": "اليمن", "yaman": "اليمن", "yamani": "اليماني",
    "tus": "طوس", "tusi": "الطوسي", "jurjan": "جرجان", "jurjani": "الجرجاني",
    "sarakhs": "سرخس", "nishapur": "نيسابور", "naysaburi": "النيسابوري",
    "wasit": "واسط", "wasiti": "الواسطي", "anbar": "الأنبار", "madain": "المدائن",
    "sabat": "ساباط", "sabati": "الساباطي", "qummi": "قم", "baghdadi": "بغداد",
}

CITY_AR = {
    "kufa": "الكوفة", "kufan": "الكوفة", "kufi": "الكوفة", "basra": "البصرة", "basran": "البصرة",
    "qum": "قم", "qom": "قم", "qummi": "قم", "baghdad": "بغداد", "medina": "المدينة",
    "madinah": "المدينة", "madina": "المدينة", "madani": "المدينة", "mecca": "مكة", "makkah": "مكة",
    "makki": "مكة", "nishapur": "نيشابور", "naysabur": "نيشابور", "rayy": "الري", "razi": "الري",
    "hamadan": "همدان", "qazwin": "قزوين", "qazvin": "قزوين", "isfahan": "أصفهان", "wasit": "واسط",
    "najaf": "النجف", "khurasan": "خراسان", "balkh": "بلخ", "hilla": "الحلة", "bahrain": "البحرين",
    "egypt": "مصر", "misr": "مصر", "jurjan": "جرجان", "ahwaz": "الأهواز", "yemen": "اليمن",
    "marw": "مرو", "merv": "مرو", "mada'in": "المدائن", "madain": "المدائن", "samarra": "سامراء",
    "sijistan": "سجستان", "tus": "طوس", "bukhara": "بخارى", "samarqand": "سمرقند", "aleppo": "حلب",
    "halab": "حلب", "damascus": "دمشق", "sham": "الشام", "syria": "الشام", "jabal amil": "جبل عامل",
}


def city_ar(value):
    """The city in Arabic, or nothing: a name we cannot vouch for is better left unsaid."""
    if not value:
        return None
    if re.search(r"[\u0600-\u06ff]", value):
        return value
    # «Kufa / Shayban (Tribe)» is a city and a tribe joined by the extraction. The place
    # comes first, so the first part is what a reader is told; the tribe is in the entry.
    key = re.sub(r"^(al-|el-)", "", value.strip().lower())
    key = re.sub(r"\s*\(.*\)\s*", "", key).strip(" .")
    key = key.split("/")[0].split(",")[0].strip(" .")
    key = re.sub(r"^(al-|el-)", "", key)
    return CITY_AR.get(key) or TRIBES_AND_TOWNS_AR.get(key)


# The field is free text an extraction wrote, and the page printed it as written: «Kufa (implied
# by affiliation with Maytham al-Tammar)», «Kufan; Bijili; maternal grandson of Ilyas
# al-Sayrafi», «العماني (Omani?)» — in the sentence under his name, in the panel above it and
# in the facts. Every value the corpus holds was read once, by hand, into the places, tribes
# and patrons it states, with its guesses and glosses left out and its Arabic written as the
# books spell it: scripts/data/narrators/city_or_tribe_clean.json.
CITY_CLEAN = {}
# entry key → the folded names a record carries that are not its man's: not_his_names.json
NOT_HIS = defaultdict(set)


def city_parts(value):
    """The places, tribes and patrons a city value states; nothing it only guesses."""
    if not value:
        return []
    if value in CITY_CLEAN:
        return CITY_CLEAN[value]
    # A value the table has not read: the plain reading, or nothing where it hedges.
    if re.search(r"[?;]|implied|likely|possibly|unknown", value, re.I):
        return []
    english = re.sub(r"\s*\([^()]*\)", "", value).strip(" .,")
    if not english:
        return []
    arabic = city_ar(value)
    if ARABIC_RANGE.search(english):
        return [{"type": "place", "en": None, "ar": english}]
    return [{"type": "place", "en": english, "ar": arabic}]


def city_label(parts, arabic=False):
    """The panel's and the facts row's words: «Kufa, Banu Asad, client of Banu Udayy»."""
    out = []
    for part in parts:
        name = part.get("ar") if arabic else part.get("en")
        if not name:
            continue
        if part["type"] == "client":
            name = ("مولى " if arabic else "client of ") + name
        elif arabic and name.startswith("بني "):
            name = "بنو " + name[4:]     # standing alone, not after «من»
        out.append(name)
    return ("، " if arabic else ", ").join(dict.fromkeys(out)) or None


def city_phrase(parts, arabic=False):
    """What follows «was» in the blurb: «of Kufa, of Banu Asad, a client of Banu Udayy»."""
    def pick(kind):
        return list(dict.fromkeys(p.get("ar") if arabic else p.get("en") for p in parts
                                  if p["type"] == kind and (p.get("ar") if arabic else p.get("en"))))
    join = join_names_ar if arabic else join_names
    bits = []
    for kind in ("place", "tribe"):
        if pick(kind):
            bits.append(("من " if arabic else "of ") + join(pick(kind)))
    if pick("client"):
        bits.append(("مولى " if arabic else "a client of ") + join(pick("client")))
    return ("، " if arabic else ", ").join(bits) or None


def load(path):
    with open(path) as handle:
        return json.load(handle)


def imam_years():
    """Each Imam's ordinal to the years his period ran, from the page's own chronology."""
    if not os.path.exists(CHRONOLOGY):
        return {}
    return {e["order"]: (e["fromAh"], e["toAh"]) for e in load(CHRONOLOGY).get("eras", [])}


YEARS = None
TRANSLITERATION = {}
DEATH_YEARS = {}
UNNAMED = set()  # al-Ṭūsī's «باب من لم يسم» keys, filled in main()
HOLDERS = {}
ENGLISH_HOLDERS = {}
# The isms of the corpus that at least COMMON_ISM_AT men are headed by, normalized as
# lineage.normalize does: «ابن سعيد» alone is a son of one of them, not a name.
COMMON_ISMS = set()
COMMON_ISM_AT = 5
# normalized first word of every heading → how many men are headed so
HEADING_FIRST_WORDS = Counter()
ENGLISH_FIRST_WORDS = Counter()
PREFIXES = {}
ENGLISH_PREFIXES = {}
BOOKS_WITH_TEXT = set()
ENGLISH_FIXES = Counter()


def _struck_grades():
    path = os.path.join(REPO, "scripts/data/narrators/grade_corrections.json")
    try:
        with open(path) as handle:
            return {(s["source_key"], s["grade"]) for s in json.load(handle)["struck"]}
    except (FileNotFoundError, KeyError):
        return set()


# Grades an entry carries that its book did not give that man (grade_corrections.json).
STRUCK_GRADES = _struck_grades()


def profiles():
    found = {}
    for slug, *_rest in BOOKS:
        path = os.path.join(NORMALIZED, f"{slug}.json")
        if os.path.exists(path):
            from mend_narrator_text import mend_value
            for profile in load(path):
                found[f"{slug}:{profile['source_index']}"] = mend_value(profile)[0]
    return found


# What the extraction left in the text and no reader should see: «PageV01P324» is a page
# marker from the OpenITI source and «~:section:» is its own structural mark. 288 and 772 of
# them stand inside entries, in both scripts, and a page printing a book's own words should
# print the book's own words.
LEFTOVER = re.compile(r'\s*(?:PageV\d+P\d+|~:[a-z_]+:)\s*')
# More of the same OpenITI apparatus, measured over the 32,614 entries before it was stripped.
# «ms0115» is the digitiser's manuscript-page milestone, 599 of them in 597 Jāmiʿ al-Ruwāt
# entries, each standing between two spaces inside a sentence («محمد بن علي ms0115 بن محبوب»),
# so a reader of al-ʿAṭṭār's entry met a Latin token in the middle of a name; extract_openiti.py
# already counts the same token as noise in the books it re-read. «|PARATEXT|» (5, Kashshī) and
# «NoteV00P195N2441» (3, Ṭūsī) are the digitiser's tags for a colophon and a footnote anchor,
# «[empty]» (1) is its placeholder, and «&quot;» (14, Jāmiʿ) is an HTML entity for a quotation
# mark. The «$» (467 in 194 Khoei entries) is OpenITI's record mark and is followed by a digit
# every single time («الحديث $ 417», «$ 1 - أنه روى»): the number is the book's, the dollar is
# not, so only the dollar goes.
# What is NOT removed, deliberately: the sigla «(جش)», «(لم)», «[ست]», «(ق)». They look like
# noise and are not. Jāmiʿ al-Ruwāt writes them itself, as its abbreviations for the book it is
# quoting (جش al-Najāshī, ست al-Fihrist, كش al-Kashshī, صه al-Khulāṣa, ق al-Ṣādiq's chapter in
# al-Ṭūsī), 6,527 times in 4,554 entries; Khoei repeats them when he quotes Jāmiʿ or Mamaqani
# («م - كش - جش - جخ»). They are the provenance of each clause, and a scholar reading «ثقة (جش)»
# is reading the author's own citation. link_entry_books.py reads them as such.
OPENITI_MARKS = re.compile(r'\s*(?:ms\d{3,4}|NoteV\d+P\d+N\d+|\|PARATEXT\||\[empty\])\s*')


def clean_text(text):
    """The entry's words without the digitiser's marks in them (see OPENITI_MARKS)."""
    text = LEFTOVER.sub(" ", text)
    text = OPENITI_MARKS.sub(" ", text)
    text = re.sub(r"\$\s*(?=\d)", "", text)
    return text.replace("&quot;", '"').strip()


#: The last entry of each volume of the Muʿjam runs into the volume's own back matter: its table
#: of signs («رموز الكتاب ج: للجزء…»), and in the last volume the author's closing words.
BOOK_END = re.compile(r"\s*\(?(?:رموز الكتاب\)?\s*:?\s*ج\s*:|الحمد لله على إتمامه\.\s*قد وقع الفراغ).*$"
                      r"|\s*\(\s*[ء-ي]\s*-\s*[ء-ي]\s*\)\s*$", re.S)


def text_of(profile, arabic=True):
    """The source's own words: the printed entry where there is one, else what was read.

    Never a passage that opens with another man's heading. Four of al-Najāshī's entries on
    men named al-Ḥusayn — b. Saʿīd, b. Fahm, b. Abī Ghundar, b. Ḥamdān al-Khaṣībī — were
    shown with «الحسين (الحسن) بن زيدان الصرمي له نوادر…», the entry on al-Ḥusayn b. Zaydān,
    which extraction had attached to each of them as its last passage, and the last passage
    is the one a printed entry shows. al-Ardabīlī's Abān b. ʿUthmān opened with «ظريف بن
    ناصح». Each had its own passage beside the stray one, which is what is shown now; where a
    stray passage is all there is, it is still shown, since dropping it would drop the entry.
    The English is taken from the same passage as the Arabic.
    """
    said = [a or {} for a in (profile.get("source_assessments") or [])]
    printed = "printed_entry" in (profile.get("flags") or ())
    ordered = list(reversed(said)) if printed else said
    with_text = [a for a in ordered if a.get("assessment_ar") or a.get("assessment_en")]
    own = [profile.get("primary_arabic_name") or ""] + [
        a.get("value") if isinstance(a, dict) else a for a in profile.get("arabic_aliases") or []]
    own = [name for name in own if name]
    his = [a for a in with_text
           if not lineage.foreign(lineage.opening_name(a.get("assessment_ar") or ""), own)]
    field = "assessment_ar" if arabic else "assessment_en"
    for assessment in (his or with_text):
        if assessment.get(field):
            return clean_text(BOOK_END.sub("", assessment[field]))
    return None


def values(person, field):
    """A person's statements of one kind, each with the book and pages that say it."""
    out = []
    for item in person.get(field) or []:
        if isinstance(item, dict):
            out.append(item)
        elif item:
            out.append({"value": item})
    return out


def _same_value(value):
    """Two statements of one fact, however the book spelled it: «Kufan (city)» ~ «Kufa»."""
    if not isinstance(value, str):
        return value
    if ARABIC_RANGE.search(value):
        return normalize_arabic(value)
    # CITY_AR already holds the forms the books use — kufa, kufan, kufi all point at
    # «الكوفة» — so the place names fold through it rather than through a second rule of
    # my own. A first attempt stripped a trailing «an» and made «Kufan» and «Kufa» differ.
    place = city_ar(value)
    if place:
        return normalize_arabic(place)
    folded = re.sub(r"\s*\(.*?\)\s*", " ", value).strip().lower()
    folded = re.sub(r"^(al-|el-)", "", folded).strip(" .")
    return " ".join(folded.split()) or value.lower()


def rijal_entry(book, entry_keys, text_for):
    """Of a man's several entries in one book, the one that gives his standing, if one does.

    al-Khoei files a man under each name the chains call him by: «درست» lists where the name
    stands in the four books, «درست بن أبي منصور» quotes al-Najāshī and al-Ṭūsī. A grade read
    from a record whose pages match neither belongs with the second.
    """
    named = [k for k in entry_keys if k.split(":")[0] == book
             and re.search(r"قال النجاشي|قال الشيخ|رجال الشيخ|في رجاله", text_for(k))]
    return named[0] if len(named) == 1 else None


def entry_key_for(person, book, pages, entry_keys):
    """The entry a statement was read from: its book, and its pages if they say which.

    Where the man holds one entry in the book this answers with it whatever the pages say, and
    that is deliberate: it is the entry a reader can open, and for a city or a generation it is
    the right place to send him. What it is not is evidence that the statement was read there —
    see `read_from_key`, which a verdict is tested against. Tightening this to demand the pages
    agree was tried and withdrawn: it also governs cities, generations and death years, none of
    which are tested against a passage, and it silently dropped them from 4,159 pages.
    """
    same_book = [k for k in entry_keys if k.split(":")[0] == book]
    if len(same_book) == 1:
        return same_book[0]
    for key in same_book:
        held = set(person["pages_of"].get(key) or ())
        if pages and held and set(pages) & held:
            return key
    return None


# A heading al-Khoei files only to send the reader on: «أحمد بن عبدون أبو عبد الله: = أحمد بن
# عبد الواحد.» The «=» is his own mark for the other names of one man.
POINTS_ELSEWHERE = re.compile(r'^[^:]{2,70}:\s*=\s*([^.،؛]{3,70})')

# al-Khoei's other way of saying the same thing: the man is treated under another heading,
# earlier («تقدم في X») or later («يأتي بعنوان X»). Not «تقدم في ترجمة أبيه», which sends the
# reader to a different man's entry where this one is only mentioned.
POINTS_ACROSS = re.compile(
    r'^[^:]{2,70}:\s*(?:[^:]{1,30}:\s*)?(?:تقدم|تقدّم|تقدمت|يأتي|يأتى|تأتي)(?:\s+ترجمته)?\s+'
    r'(?:في|بعنوان)\s+(?!ترجمة)([^.،؛(:]{3,70})')

# And a third: «جعفر بن قولويه: هو جعفر بن محمد بن قولويه الآتي», «المفيد: هو محمد بن محمد بن
# النعمان، المتقدم ذكره». Only where «هو» opens the entry and what follows is a name some one
# man is filed under — «هو من الزيدية» names nobody, and is left alone by the lookup.
#: «يأتي في سفيان بن يزيد، أخيه», «تقدم في أربد بن حميرة»: al-Khoei sends the reader to where this
#: man is mentioned, under his brother, his father, his teacher; it is not the same man.
MENTIONED_THERE = {"khoei:24563", "khoei:33446", "khoei:23171", "khoei:27546", "khoei:25392"}


def hedged(text, end):
    """Whether what follows a pointer takes it back: «هو محمد بن أبي القاسم، أو محمد بن القاسم»
    names two men, «بناء على أن …» makes it conditional, «تقدم في عبد الرحمان بن بديل: أنه …»
    says only that this man is mentioned in that one's entry, and «أقول: تقدم أن هذا غير …»
    that he is somebody else."""
    after = text[end:end + 160]
    if re.match(r'[\s،,]*أو\s', after):
        return True
    # «=» is al-Khoei's own sign that two headings are one man: nothing after it takes it back
    if re.match(r'^[^:]{2,70}:\s*=', text):
        return False
    sentence = re.split(r'[.؛]', after, maxsplit=1)[0]
    if re.search(r'(?:هذا|أنه|انه)\s+غير\s', text):
        return True
    # «تقدم في إسماعيل بن محمد، أنه سمع أصحابنا منه، مثل … الحسن بن معاوية»: only mentioned there
    if re.match(r'\s*[،,]?\s*أنه?\s', after):
        return True
    return bool(re.match(r'\s*:', after)
                or re.search(r'بناء على|غير\s|ليس\s|لا\s+يبعد\s+أن\s+يكون|يحتمل', sentence))


POINTER_TAIL = {"الشيخ", "المفيد", "الصدوق", "قدس", "سره", "رحمه", "الله", "رضي", "عنه", "-",
                "المتقدم", "الآتي", "الاتي", "ذكره", "رحمهم"}
POINTS_HE_IS = re.compile(
    r'^[^:]{2,70}:\s*هو\s+([^.،؛(:]{3,70}?)(?:\s+(?:الآتي|الاتي|المتقدم|المتقدّم|الآتى)\b|\s*[.،؛(:]|$)')

# The books a later scholar is listed from, and nothing earlier: Muntajab al-Dīn's Fihrist
# (sixth century), al-Ḥurr's Amal al-Āmil and Tadhkirat al-Mutabaḥḥirīn, Riyāḍ al-ʿUlamāʾ,
# Luʾluʾat al-Baḥrayn, Rawḍāt al-Jannāt. al-Khoei carries them all, and they are not
# narrators: a man from them stands in no chain of this corpus.
LATER_LISTS = re.compile(
    r'منتجب الدين|أمل الآمل|امل الآمل|أمل الامل|تذكرة المتبحرين|الشيخ الحر|الحر العاملي|'
    r'رياض العلماء|لؤلؤة البحرين|روضات الجنات|من المعاصرين')
# Anything that puts a man in the age of the chains: the Four Books, an Imam's companions,
# who he narrated from or to, or a teacher of the early compilers.
CHAIN_AGE = re.compile(
    r'الكافي|التهذيب|الفقيه|الاستبصار|روى عن|روى عنه|من أصحاب|مشائخ|مشايخ|ابن شهرآشوب|'
    r'المعالم|الطوسي|النجاشي|الصدوق|المفيد|الكشي|الغضائري|الكليني|قولويه|ابن الوليد|عقدة|'
    r'العياشي|البرقي|الصفار|ابن بابويه')
#: al-Ardabīlī's sign for a man he takes from Muntajab al-Dīn's list.
MUNTAJAB_SIGN = re.compile(r"[\[(]\s*جب\s*[\])]")
EARLY_BOOKS = {"najashi", "tusi", "fihrist", "kashshi", "duafa"}


# The narrator pages went public on rewayaat.info around 2026-10-24; an id merged away since
# then may sit in a link somebody kept, a search engine's index, or a chain not yet restamped.
PAGES_PUBLIC_SINCE = "2026-10-24"


def registry_moves():
    """Every id the registry redirects, to the man it now resolves to."""
    from identity import load_registry, registry_state, resolve
    events = load_registry(os.path.join(IDENTITY, "person_ids.jsonl"))
    state = registry_state(events)
    return {e["id"]: resolve(state, e["id"]) for e in events if e.get("event") == "redirect"}


def merged_away(documents, since=PAGES_PUBLIC_SINCE):
    """A small document for each id merged into a man since the pages went public.

    The registry redirects a merged id to the man it joined, but the index held nothing under
    the old id, so its page answered 404 and a chain still naming it linked nowhere. Each now
    carries «moved_to», which the page follows with a redirect and the search, the sitemap
    and the narrator count all leave out.
    """
    from identity import load_registry, registry_state, resolve
    events = load_registry(os.path.join(IDENTITY, "person_ids.jsonl"))
    state = registry_state(events)
    held = {d["person_id"]: d for d in documents if d.get("person_id")}
    out = []
    for event in events:
        if event.get("event") != "redirect" or (event.get("date") or "") < since:
            continue
        old = event["id"]
        target = resolve(state, old)
        if old in held or target not in held or target == old:
            continue
        man = held[target]
        out.append({"person_id": old, "moved_to": target, "kind": "narrator",
                    "display_ar": man.get("display_ar"), "display_en": man.get("display_en"),
                    "slug": man.get("slug"), "holds_entry": False, "entry_count": 0,
                    "chain_count": 0})
        held[old] = out[-1]
    return out


def carry_old_headings(host, previous_index, documents):
    """The heading a page was served under, kept as a name of the man it now redirects to.

    «الحكم الأعمى», «Al-Hakam al-A'ma», was a page of its own until it was merged into
    al-Ḥakam b. Miskīn; the man's own record does not print that English, and a reader who
    knew him by it searched and found al-Ḥakam al-Aʿshā instead. Not a bare «X بن Y», which
    names whoever a reader means by it.
    """
    import urllib.request

    def post(path, body):
        request = urllib.request.Request(f"{host.rstrip('/')}{path}", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)

    by_id = {d.get("person_id"): d for d in documents if d.get("person_id")}
    moved = {pid: d["moved_to"] for pid, d in by_id.items() if d.get("moved_to")}
    if not moved:
        return 0
    carried = 0
    ids = sorted(moved)
    for start in range(0, len(ids), 1000):
        got = post(f"/{previous_index}/_mget?_source=display_ar,display_en,moved_to",
                   {"ids": ids[start:start + 1000]})
        for doc in got.get("docs") or []:
            old = doc.get("_source") or {}
            if not doc.get("found") or old.get("moved_to"):
                continue
            target = moved.get(doc["_id"])
            for _ in range(5):
                if target in moved:
                    target = moved[target]
            man = by_id.get(target)
            if not man or man.get("moved_to"):
                continue
            words = normalize_arabic(old.get("display_ar") or "").split()
            if len(words) == 3 and words[1] in ("بن", "ابن"):
                continue
            for field, value in (("names_ar", old.get("display_ar")), ("names_en", old.get("display_en"))):
                if value and value not in (man.get(field) or []) and value != man.get(
                        "display_ar" if field == "names_ar" else "display_en"):
                    man[field] = sorted(set(man.get(field) or []) | {value})
                    carried += 1
    return carried


def vanishing(host, previous_index, documents):
    """A redirect for each page the served index has and this build would drop.

    A page goes when its man is merged, but also when his only entry moves to another man and
    he is left holding none (al-Khoei's «عمرو بن عثمان الأزدي», whose one line says he is the
    entry after it). Either way the old address must reach the man who now holds what it
    showed: the one holding most of its entries.
    """
    import urllib.request
    held = {d["person_id"] for d in documents if d.get("person_id")}
    by_id = {d["person_id"]: d for d in documents if d.get("person_id") and not d.get("moved_to")}
    redirected = {d["person_id"]: d["moved_to"] for d in documents
                  if d.get("person_id") and d.get("moved_to")}
    holder = {}
    for doc in documents:
        if doc.get("moved_to"):
            continue
        for entry in doc.get("entries") or []:
            holder[entry.get("source_key")] = doc

    def post(path, body):
        request = urllib.request.Request(f"{host.rstrip('/')}{path}", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)

    out, copies = [], khoei_relations.copied_entries()
    page = post(f"/{previous_index}/_search?scroll=3m",
                {"size": 2000, "_source": ["person_id", "entries.source_key", "moved_to"],
                 "query": {"match_all": {}}})
    scroll = page.get("_scroll_id")
    while page["hits"]["hits"]:
        for hit in page["hits"]["hits"]:
            old = hit["_id"]
            if old in held:
                continue
            votes = Counter(holder[e["source_key"]]["person_id"]
                            for e in hit["_source"].get("entries") or []
                            if e.get("source_key") in holder and (old, e["source_key"]) not in copies)
            target = hit["_source"].get("moved_to") if hit["_source"].get("moved_to") in held \
                else (votes.most_common(1)[0][0] if votes else None)
            if not target:
                continue
            # the target may itself be a page this pass has just redirected: follow it to its man.
            # Looking only in «documents» raised StopIteration here, which the caller took for an
            # unreachable index — and 77 pages went without their redirects.
            while target in redirected:
                target = redirected[target]
            man = by_id.get(target)
            if man is None:
                continue
            out.append({"person_id": old, "moved_to": target, "kind": "narrator",
                        "display_ar": man.get("display_ar"), "display_en": man.get("display_en"),
                        "slug": man.get("slug"), "holds_entry": False, "entry_count": 0,
                        "chain_count": 0})
            held.add(old)
            redirected[old] = target
        page = post("/_search/scroll", {"scroll": "3m", "scroll_id": scroll})
    return out


#: Al-Ṭūsī lists the Imams and Fāṭima among the companions of those before them, by a lineage
#: too long for imams.identify, which reads a name. Each entry's own words say who it is.
IMAM_LISTINGS = {
    "tusi:401": "i01",      # «علي بن أبي طالب بن عبد المطلب … أمير المؤمنين»
    "tusi:553": "i13",      # «فاطمة بنت رسول الله»
    "tusi:1210": "i06",     # «جعفر بن محمد بن علي بن الحسين الصادق»
    "tusi:1434": "i06",     # the same under al-Bāqir's companions, «ولده»
    "tusi:4527": "i07",     # «موسى بن جعفر بن محمد بن علي بن الحسين …»
    "tusi:5510": "i09",     # «محمد بن علي بن موسى بن جعفر …»
    "tusi:298": "i02",      # «الحسن بن علي بن أبي طالب … ابن بنت رسول الله»
    "tusi:5162": "i08",     # «علي بن موسى الرضا، أبو الحسن الثاني»
}

# Entries headed by nothing but an Imam's kunya or first name, or a list of places where the
# bare name occurs. No one man is meant, so the reader is still sent to the Imam's page. Any other
# man whose heading reads like an Imam's («الحسين بن علي» al-Miṣrī, «علي بن أبي طالب» al-Āmulī)
# has a page: until 2026-12-29 his heading alone sent the reader to the Imam.
BARE_IMAM_NAMES = {
    "tusi:5013", "tusi:5014", "tusi:6539", "ardabili:9009", "ardabili:9010", "khoei:36360",
    "khoei:36361", "khoei:36363", "khoei:25169", "khoei:29734", "khoei:29968", "khoei:34649"}


def imam_meant(entries, by_name):
    """The Imam a page is really about, or None. `by_name`: the Imams its heading could name."""
    keys = {e.get("source_key") for e in entries or []}
    listed = {IMAM_LISTINGS[k] for k in keys if k in IMAM_LISTINGS}
    if len(listed) == 1:
        return listed.pop()
    return by_name[0] if len(by_name) == 1 and keys and keys <= BARE_IMAM_NAMES else None



def retired_in_chains(chain_counts):
    """How many served chain links still name a person merged into another since they were made.

    His teachers and pupils are counted from those links by id, so what stands under the old id
    lands on the page that now only redirects, and nobody sees it: merging al-Naḍr b. Suwayd's
    two records lost him twenty teachers. restamp_chain_slugs.py carries the links over first.
    """
    from identity import load_registry, registry_state, resolve
    state = registry_state(load_registry(os.path.join(IDENTITY, "person_ids.jsonl")))
    return sum(n for pid, n in chain_counts.items()
               if pid.startswith("n") and resolve(state, pid) != pid)


def served_chain_counts(host, index="rewayaat_hadith"):
    """person id → how many served narrations name him in their chain."""
    import urllib.request
    # al-Ṣadūq's mashyakha entries are no narrations, and the page does not count them either.
    body = {"size": 0, "query": {"bool": {"must_not": {"term": {"kind": "mashyakha"}}}},
            "aggs": {"men": {"terms": {"field": "chain_links.p.keyword",
                                                  "size": 65000}}}}
    request = urllib.request.Request(f"{host.rstrip('/')}/{index}/_search",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        buckets = json.load(response)["aggregations"]["men"]["buckets"]
    return {b["key"]: b["doc_count"] for b in buckets}


CITING = r"(?:قال|وقال|ذكره|وذكره|ذكر|عده|وعده|وثقه|ضعفه|رواه|نقل|نقله|قاله|عن)"


def cited_counts(documents):
    """person id → how often the entries cite him by the name in cited_authorities.json."""
    path = os.path.join(REPO, "scripts/data/narrators/cited_authorities.json")
    try:
        with open(path) as handle:
            authorities = json.load(handle)["authorities"]
    except (FileNotFoundError, KeyError):
        return {}
    texts, seen = [], set()
    for doc in documents:
        for entry in doc.get("entries") or []:
            if entry.get("source_key") not in seen:
                seen.add(entry.get("source_key"))
                texts.append(entry.get("text_ar") or "")
    corpus = "\n".join(texts)
    out = {}
    for authority in authorities:
        if not authority.get("cited_as"):
            continue  # an empty alternation counted every «قال» before a stray space
        names = "|".join(re.escape(n) for n in authority["cited_as"])
        out[authority["id"]] = len(re.findall(CITING + r"\s+(?:" + names + r")(?=[\s،,.:؛\"»)]|$)",
                                              corpus))
    return out


def known_as(documents):
    """Give each authority the names cited_authorities.json says he is known by, and take his
    cited name off any other man who holds it only as a title — «روى عنه الصدوق» left «الصدوق»
    among Ibn Qūlawayh's titles, and a search for «الشيخ الصدوق» found him before al-Ṣadūq."""
    path = os.path.join(REPO, "scripts/data/narrators/cited_authorities.json")
    try:
        with open(path) as handle:
            authorities = json.load(handle)["authorities"]
    except (FileNotFoundError, KeyError):
        return 0, 0
    by_id = {doc.get("person_id"): doc for doc in documents}
    added = 0
    theirs = {}
    for authority in authorities:
        doc = by_id.get(authority["id"])
        if not doc:
            continue
        # «العمري» is al-ʿAmrī for the two envoys and al-ʿUmarī for the ʿAlawī ʿUmarīs, so the
        # word map cannot settle it; the man's English heading is set here and the old one kept
        # as a name a reader may type.
        if authority.get("display_en") and doc.get("display_en") != authority["display_en"]:
            doc["names_en"] = sorted(set(doc.get("names_en") or []) | {doc.get("display_en")} - {None})
            doc["display_en"] = authority["display_en"]
        for name in authority.get("known_as") or []:
            arabic = bool(re.search(r"[\u0600-\u06FF]", name))
            field = "titles" if arabic else "names_en"
            if name not in (doc.get(field) or []):
                doc[field] = sorted(set(doc.get(field) or []) | {name})
                added += 1
        for name in (authority.get("cited_as") or []) + [n for n in authority.get("known_as") or []
                                                          if re.search(r"[\u0600-\u06FF]", n)]:
            theirs[normalize_arabic(name)] = authority["id"]
    stripped = 0
    for doc in documents:
        own = {normalize_arabic(h) for h in (doc.get("headings_ar") or [])}
        own |= {normalize_arabic(w) for h in doc.get("headings_ar") or [] for w in h.split()}
        keep = []
        for title in doc.get("titles") or []:
            owner = theirs.get(normalize_arabic(title))
            if owner and owner != doc.get("person_id") and normalize_arabic(title) not in own:
                stripped += 1
                continue
            keep.append(title)
        if len(keep) != len(doc.get("titles") or []):
            doc["titles"] = keep
    return added, stripped


# «شيخ الصدوق» on Ibn al-Walīd is "al-Ṣadūq's teacher", not a name of his; the whole-name
# match drops the article, so it answered «الشيخ الصدوق» and, with Ibn al-Walīd's citations,
# came before al-Ṣadūq himself.
RELATIONAL_TITLE = re.compile(r"^(?:شيخ|تلميذ|أستاذ|استاذ)\s+(.+)$")


def names_only_his(documents):
    """Take off every other man the names cited_authorities.json says are one authority's alone
    («الشيخ الصدوق», «Shaykh al-Saduq», «ثقة الإسلام»), and the titles that only say whose
    teacher or student a man was. The Tanqīḥ reading gave «الشيخ الصدوق» to Ibn Qūlawayh."""
    path = os.path.join(REPO, "scripts/data/narrators/cited_authorities.json")
    try:
        with open(path) as handle:
            authorities = json.load(handle)["authorities"]
    except (FileNotFoundError, KeyError):
        return 0, 0

    def key(name):
        if re.search(r"[؀-ۿ]", name):
            return normalize_arabic(name)
        return re.sub(r"[^a-z]", "", name.lower().replace("al-", ""))

    only, cited = {}, {}
    for authority in authorities:
        for name in authority.get("only_his") or []:
            only[key(name)] = authority["id"]
        for name in (authority.get("cited_as") or []) + (authority.get("known_as") or []):
            if re.search(r"[؀-ۿ]", name):
                cited[normalize_arabic(name)] = authority["id"]
    names_taken = titles_taken = 0
    for doc in documents:
        me = doc.get("person_id")
        own = {normalize_arabic(h) for h in doc.get("headings_ar") or []}
        for field in ("names_ar", "normalized_ar", "titles", "names_en"):
            values = doc.get(field) or []
            keep = [v for v in values
                    if only.get(key(v), me) == me or normalize_arabic(v) in own]
            names_taken += len(values) - len(keep)
            if len(keep) != len(values):
                doc[field] = keep
        titles = doc.get("titles") or []
        keep = []
        for title in titles:
            relation = RELATIONAL_TITLE.match(normalize_arabic(title))
            if relation and cited.get(relation.group(1), me) != me:
                titles_taken += 1
                continue
            keep.append(title)
        if len(keep) != len(titles):
            doc["titles"] = keep
    return names_taken, titles_taken


def served_english_forms(host, index="rewayaat_hadith"):
    """person id → {the English the translations print for him in a chain: times}.

    A translator writes the names in the chains he translates, «Jamil ibn Darraj», «Ibn Abi
    ʿUmayr», «Zurara», and the English chains are aligned to the men (chain_links_en). Those are
    the spellings a reader of the translations knows him by, and until now a search for one
    found him only if the Rijāl books happened to print the same.
    """
    import urllib.request

    def post(path, body):
        request = urllib.request.Request(f"{host.rstrip('/')}{path}", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)

    forms = defaultdict(Counter)
    page = post(f"/{index}/_search?scroll=3m", {"size": 2000, "_source": ["chain_links_en"],
                                                "query": {"exists": {"field": "chain_links_en.p"}}})
    scroll = page.get("_scroll_id")
    while page["hits"]["hits"]:
        for hit in page["hits"]["hits"]:
            for span in hit["_source"].get("chain_links_en") or []:
                if span.get("p") and span.get("t"):
                    forms[span["p"]][" ".join(span["t"].split())] += 1
        page = post("/_search/scroll", {"scroll": "3m", "scroll_id": scroll})
    return forms


def add_translators_names(doc, forms):
    """His names as the translations print them, where they are his: at least twice, two words
    or more, and passing the lineage test against his own English names, which drops a span the
    alignment gave the wrong man («Saʿd ibn Saʿd» on Saʿd b. al-Aḥwaṣ)."""
    own = [doc.get("display_en") or ""] + list(doc.get("names_en") or [])
    added = [form for form, times in forms.items()
             if times >= 2 and len(form.split()) >= 2 and not lineage.foreign_en(form, own)]
    if added:
        doc["names_en"] = sorted(set(doc.get("names_en") or []) | set(added))
        doc["normalized_en"] = sorted(set(doc.get("normalized_en") or [])
                                      | {form.lower() for form in added})
    return len(added)


def is_later_scholar(doc):
    """A man only the late lists know, who stands in no chain here."""
    entries = doc.get("entries") or []
    if not entries or doc.get("chain_count") or doc.get("kind") != "narrator":
        return False
    if {e.get("book") for e in entries} & EARLY_BOOKS:
        return False
    # behind al-Ardabīlī's sign his next man begins, and what he says there is not of this one
    texts = [MUNTAJAB_SIGN.split(t)[0] + (MUNTAJAB_SIGN.search(t) or [""])[0]
             for t in ((e.get("text_ar") or "") for e in entries)]
    return (any(LATER_LISTS.search(t) for t in texts)
            and all(LATER_LISTS.search(t) or MUNTAJAB_SIGN.search(t) for t in texts)
            and not any(CHAIN_AGE.search(t) for t in texts))


def fold_pointers(documents):
    """A page whose entries only send the reader to another man is folded into that man.

    al-Khoei heads a man under each form his name takes and, under a variant, writes only
    «= X» or «تقدم في X»: the book saying the two are one. Until now the variant kept a page
    of its own that read as a narrator about whom nothing is known — 411 of them — and
    counted as a narrator of its own. Folded, the page redirects to the man (moved_to), its
    heading becomes one of his searchable names, and it leaves the narrator count. Only where
    the name pointed at belongs to exactly one man; an ambiguous pointer is left standing.

    Two passes. The first is the one served since 2026-11-09: a page of one entry that opens
    «= X» or «تقدم في X». The second, since 2026-11-10, takes what the first leaves: «تقدمت
    ترجمته بعنوان X» (al-Kashshī's «الكشي»), «هو X الآتي» («جعفر بن قولويه»), a stub of two or
    three entries that all point one way («ابن المعلم» and «المفيد» are al-Mufīd's), and a
    pointer at a pointer. Neither pass folds a page into one of the fourteen, nor one where
    al-Khoei hedges (see hedged()).
    """
    everyone = {d["person_id"]: d for d in documents if d.get("person_id")}
    folded = 0

    def fold(pid, target):
        stub, man = everyone[pid], everyone[target]
        stub["moved_to"] = target
        # Not a bare «X بن Y»: al-Khoei heads «أحمد بن محمد: = …» where the chains of one book
        # mean one man by it, and given to him as a name it made him every «أحمد بن محمد» a
        # reader searches for, and drew every narration of that name onto his page.
        words = normalize_arabic(stub.get("display_ar") or "").split()
        if not (len(words) == 3 and words[1] in ("بن", "ابن")):
            for field in ("names_ar", "search_ar"):
                man[field] = sorted(set(man.get(field) or []) | {stub.get("display_ar")} - {None})
        man["names_en"] = sorted(set(man.get("names_en") or []) | {stub.get("display_en")} - {None})
        man["chain_count"] = (man.get("chain_count") or 0) + (stub.get("chain_count") or 0)

    def usable(pid, target):
        return (target and target != pid and not everyone[target].get("moved_to")
                and everyone[target].get("kind") != "imam")

    # --- first pass: one entry, «= X» or «تقدم في X» ---
    stubs = {}
    for doc in documents:
        entries = doc.get("entries") or []
        if len(entries) != 1 or doc.get("moved_to") or doc.get("kind") != "narrator" \
                or entries[0].get("source_key") in MENTIONED_THERE:
            continue
        text = (entries[0].get("text_ar") or "").strip()
        found = POINTS_ELSEWHERE.match(text) or POINTS_ACROSS.match(text)
        if found and not hedged(text, found.end(1)):
            stubs[doc["person_id"]] = found.group(1).strip()
    others = [d for d in documents if d.get("person_id") not in stubs]
    by_arabic, _ = relations_join.lookup(others)
    for pid, pointed in stubs.items():
        target = by_arabic.get(relations_join.arabic_key(pointed))
        if usable(pid, target):
            fold(pid, target)
            folded += 1
    first = len(stubs)

    # --- second pass: what the first left ---
    stubs = {}
    for doc in documents:
        entries = doc.get("entries") or []
        if not entries or len(entries) > 3 or doc.get("moved_to") or doc.get("kind") != "narrator" \
                or any(e.get("source_key") in MENTIONED_THERE for e in entries):
            continue
        pointed = set()
        for entry in entries:
            text = (entry.get("text_ar") or "").strip()
            found = (POINTS_ELSEWHERE.match(text) or POINTS_ACROSS.match(text)
                     or POINTS_HE_IS.match(text))
            if not found or entry.get("book") != "khoei" or hedged(text, found.end(1)):
                pointed = None
                break
            pointed.add(found.group(1).strip())
        if pointed:
            stubs[doc["person_id"]] = pointed
    # Who holds each name. A stub carries the name it points at among its own, and a real man
    # whose entry opens «X: هو …» reads like a stub, so a name is looked up first among the men
    # who are not stubs and then among all records but the stubs that point at it as well.
    holders, real_holders = defaultdict(set), defaultdict(set)
    for doc in documents:
        if doc.get("moved_to"):
            continue
        joined = doc.get("_join_ar")
        if joined is None:
            joined = list(doc.get("headings_ar") or []) + list(doc.get("names_ar") or []) \
                + [doc.get("display_ar")]
        for name in joined:
            key = relations_join.arabic_key(name)
            if key and len(key.split()) >= 2:
                holders[key].add(doc.get("person_id"))
                if doc.get("person_id") not in stubs:
                    real_holders[key].add(doc.get("person_id"))
    pointer_keys = {pid: {relations_join.arabic_key(p) for p in pointed}
                    for pid, pointed in stubs.items()}

    def resolve(pointed, pid):
        """The one man a pointer names, once a title or blessing after the name is cut:
        «محمد بن محمد بن النعمان الشيخ المفيد - قدس سره -» is al-Mufīd's heading and a title.
        Nothing else is cut: trimming a name until it named somebody reached «عبيد الله» and
        «الحسين بن», which name whoever happens to hold them."""
        words = pointed.split(" - ")[0].split()
        while words and words[-1] in POINTER_TAIL:
            words = words[:-1]
        if len(words) < 2:
            return None
        key = relations_join.arabic_key(" ".join(words))
        anyone = {h for h in holders.get(key, set()) - {pid} if key not in pointer_keys.get(h, ())}
        for who in (real_holders.get(key, set()) - {pid}, anyone):
            if len(who) == 1:
                return next(iter(who))
            if who:
                return None
        return None

    def final(pid, seen):
        """Where a chain of pointers ends; a «stub» whose own pointer names nobody is the man."""
        if pid not in stubs or pid in seen or len(seen) > 3:
            return pid
        targets = {resolve(p, pid) for p in stubs[pid]}
        if len(targets) != 1 or None in targets:
            return pid
        return final(next(iter(targets)), seen + (pid,))

    for pid, pointers in stubs.items():
        targets = {final(t, (pid,)) if t else None for t in (resolve(p, pid) for p in pointers)}
        target = next(iter(targets)) if len(targets) == 1 else None
        if usable(pid, target):
            fold(pid, target)
            folded += 1
    return folded, first + len(stubs)


def points_elsewhere(documents):
    """Where a page's only entry does nothing but say «= X», name X on it.

    132 pages are that and nothing else. al-Khoei heads a man under every form his name takes
    in the chains, and under a variant writes only «=» and the heading he treats as the man's
    own. `link_khoei_pointers` joins these where it can and refuses where the target names
    more than one entry — rightly, since a bare «أحمد بن محمد» is pointed at from two men. What
    it refuses was left standing as a narrator in its own right: a page with no grade, no
    teacher and no student, which reads as a man about whom the books say nothing, when what
    the book says is that he is somebody else. This is not the merge — the two stay separate
    people, and no identity is claimed — it is telling the reader where the book sends him.
    """
    by_arabic, _ = relations_join.lookup(documents)
    everyone = {d["person_id"]: d for d in documents if d.get("person_id")}
    sent = pointers = 0
    for doc in documents:
        entries = doc.get("entries") or []
        if len(entries) != 1:
            continue
        found = POINTS_ELSEWHERE.match((entries[0].get("text_ar") or "").strip())
        if not found:
            continue
        pointers += 1
        target = by_arabic.get(relations_join.arabic_key(found.group(1)))
        other = everyone.get(target) if target else None
        if not other or target == doc.get("person_id"):
            # The name he points at is not one this index files anybody under, so there is
            # nobody to send the reader to and the page says nothing new. Reported rather than
            # passed over: the gap between the two numbers is how much of this class is still
            # a page that reads as a man the books are silent about.
            continue
        book = entries[0]["book"]
        doc["another_name_for"] = {
            "person_id": target, "slug": other.get("slug"),
            "display_ar": other.get("display_ar"), "display_en": other.get("display_en"),
            "book_title": BOOK_TITLE.get(book, book), "book_title_ar": BOOK_TITLE_AR.get(book)}
        sent += 1
    return sent, pointers


def possibly_same(documents):
    """Where two pages may be one man and the books leave it open, say so on both.

    A reviewer read every remaining pair of pages whose headings overlap. Where the books
    settle it the two were merged (reviewed_merges_*.json); where they are different men
    nothing is said. What is left is a pair the evidence does not settle: al-Khoei writes
    «الظاهر اتحاده» rather than «هو», or the two share a bare name and nothing contradicts
    them. Merging those would be choosing for the reader; keeping them silent leaves a man
    split across two pages with nothing to say so. Each page names the other, with the
    book's own words when the book discusses it, and claims no identity.

    The pairs are held by the ids current when they were reviewed, so each is followed
    through the registry and through this run's folds to the page that holds it now.
    """
    from identity import load_registry, registry_state, resolve
    state = registry_state(load_registry(os.path.join(IDENTITY, "person_ids.jsonl")))
    everyone = {d["person_id"]: d for d in documents if d.get("person_id")}

    def page(pid):
        pid = resolve(state, pid)
        for _ in range(4):
            doc = everyone.get(pid)
            if not doc or not doc.get("moved_to"):
                return doc
            pid = doc["moved_to"]
        return None

    noted = 0
    for path in sorted(glob.glob(os.path.join(REPO, "scripts/data/narrators/possibly_same_*.json"))):
        with open(path, encoding="utf-8") as handle:
            pairs = json.load(handle)["possibly_same"]
        for pair in pairs:
            one, other = page(pair["a"]), page(pair["b"])
            if not one or not other or one is other:
                continue
            book = pair.get("book") if pair.get("quote_ar") else None
            for doc, them in ((one, other), (other, one)):
                notes = doc.setdefault("possibly_same_as", [])
                if any(n["person_id"] == them["person_id"] for n in notes):
                    continue
                notes.append({
                    "person_id": them["person_id"], "slug": them.get("slug"),
                    "display_ar": them.get("display_ar"), "display_en": them.get("display_en"),
                    "quote_ar": pair.get("quote_ar") if book else None,
                    "book_title": BOOK_TITLE.get(book, book) if book else None,
                    "book_title_ar": BOOK_TITLE_AR.get(book) if book else None})
                noted += 1
    return noted


def read_from_key(person, book, pages, source):
    """The record a statement was read from, an entry or not.

    al-Khoei is extracted per mention: besides a man's entry there is a record for each place
    the Muʿjam speaks of him, each carrying its own pages and its own passage. A grade read
    from one of those is still about him — «أن سليم بن قيس في نفسه ثقة جليل القدر» stands where
    that record says it does — but it is not in his entry, and testing it against his entry
    tests nothing. Of the 2,229 bound that way, 1,622 fail against the passage they were
    actually read from: «حدثني علي بن إبراهيم بن هاشم» is a chain, not a grading, and a record
    holding no passage at all carried «thiqa» for Sulaym b. Qays.
    """
    if not pages:
        return None
    wanted = set(pages)
    mine = [k for k in person["pages_of"] if k.split(":")[0] == book and k in source]
    for key in mine:
        if set(person["pages_of"].get(key) or ()) == wanted:
            return key
    for key in mine:
        held = set(person["pages_of"].get(key) or ())
        if held and held & wanted:
            return key
    return None


# Given names so common that holding one alone proves nothing, however the corpus counts
# them. A chain saying «عن محمد» names one of hundreds of men.
COMMON_ISM = {normalize_arabic(n) for n in (
    "محمد", "علي", "أحمد", "الحسن", "الحسين", "جعفر", "إبراهيم", "إسماعيل", "موسى",
    "عبد الله", "عبد الرحمن", "حماد", "يونس", "سعد", "سعيد", "عمر", "عمرو", "يحيى",
    "داود", "زيد", "صالح", "عيسى", "هارون", "سليمان", "يعقوب", "يوسف", "أبان", "بكر")}


# A name that names a group or a rank rather than a man. Measured over the 38,977 Arabic names
# the index holds: family and tribe names are rare (5 names on 4 people: «آل أعين» on Zurāra and
# on his brother Ḥumrān, «بنو جعفر», «بني عدى»; and 5 English ones, «Banu Ayn»), while bare title
# words are commoner (27 names on 20 people: «القاضي» 8, «الشيخ» 4, «الشريف» 3, «السيد» 2,
# «المحدث», «المفسر», «الفقيه», «النسابة», «الثقة», «مولى»). Neither is wrong to hold. «آل أعين»
# is exactly how the books refer to Zurāra's clan, and «الشيخ» is how al-Mufīd and al-Ṭūsī are
# both cited, so a reader who searches either must still land on the man, and deleting them
# would also erase the fact that a book used them. But listed among «names» they read as
# something he was called, and «المحدّث» is not what anybody called Zurāra: it is a descriptor
# a book attached to him. So they are kept, in their own labelled list (`names_group_ar`,
# `names_group_en`), kept in the searched forms (`normalized_ar`, `normalized_en`), and left out
# of `names_ar` and `names_en`, which are the names he bore.
# Not in the list on purpose: «الصدوق» (a laqab that really is one man's name, Ibn Bābawayh's),
# and any word that is part of this man's own heading, because then it is his ism: the Sayyid
# b. Muḥammad whose filing name is «السيد بن محمد» keeps «السيد».
FAMILY_EN = re.compile(r"^(?:banu|bani|banī|aal|ahl|awlad|house of|family of|sons of)\b", re.I)
TITLE_WORDS_AR = {normalize_arabic(w) for w in (
    "المحدث", "الفقيه", "المفسر", "النسابة", "الثقة", "القاضي", "الشيخ", "السيد", "الشريف",
    "مولى", "الراوي", "العالم", "الإمام", "الأديب", "المتكلم")}


def not_a_personal_name(value, headings_folded, english=False):
    """«family» or «title» if this alias names a group or a rank, else None."""
    if english:
        return "family" if FAMILY_EN.match(value.strip()) else None
    text = value.strip()
    # «ال» alone is the article, so «الكوفي» must not read as a family: the family prefixes
    # need a following word, and «آل» is matched before normalisation, which would fold it to «ال»
    if re.match(r"^(?:آل|بنو|بني|بنى|أولاد|اولاد|أهل|اهل)\s+\S", text):
        return "family"
    folded = normalize_arabic(text)
    if folded in TITLE_WORDS_AR:
        own = {w for h in headings_folded for w in h.split()}
        if folded not in own:
            return "title"
    return None


# A note the extraction left riding on a name: «الحسين بن الحسن اللؤلؤي (erroneous)», «موسى بن
# زيد (variant reading)», «إبراهيم بن عيسى أبو أيوب (المتقدم)», «Muhammad ibn Dawawayh
# (Rawzawi?)». The page listed them among his names as written, note and all. The note comes
# off; where it says the form is a slip, the form is still searched, since a chain may carry
# the slip, but is not listed as a name of his.
LATIN_NOTE = re.compile(r"\s*\(([^()]*[A-Za-z?][^()]*)\)")
ARABIC_NOTE = re.compile(r"\s*\((المتقدم|المتقدّم|الآتي|تحريف|تصحيف|سهو|كذا|خطأ|غلط)\)")
MISPRINT_NOTE = re.compile(r"erroneous|error|corrupt|misprint|mistake|تحريف|تصحيف|سهو|خطأ|غلط",
                           re.I)
# «أبيه (in context of son)»: a word for a relative, which names no one off the page it was on.
RELATIVE_ONLY = {"ابيه", "ابوه", "اباه", "ابنه", "اخيه", "اخوه", "جده", "عمه", "خاله", "امه"}
HONORIFIC_EN = re.compile(r"\s*\((A|AS|as|a\.s\.|alayhi al-salam|peace be upon him)\)")


def without_note(value, arabic=True):
    """(name, slip) with the extraction's note taken off; None when no name is left."""
    if not value:
        return None
    notes = [m.group(1) for m in LATIN_NOTE.finditer(value)]
    notes += [m.group(1) for m in ARABIC_NOTE.finditer(value)]
    name = ARABIC_NOTE.sub("", LATIN_NOTE.sub("", value)).strip(" ،,?")
    if arabic and not ARABIC_RANGE.search(name):
        return None    # an English name filed among the Arabic ones
    if not name or normalize_arabic(name) in RELATIVE_ONLY:
        return None
    return name, any(MISPRINT_NOTE.search(n) for n in notes)


def english_heading_tidy(value):
    """An English heading without a guess in brackets, and with one form of the honorific."""
    if not value:
        return value
    value = HONORIFIC_EN.sub(" (ʿa)", value)
    value = re.sub(r"\s*\([^()]*\?[^()]*\)", "", value)
    return " ".join(value.split())


def searchable(headings, aliases, holders):
    """The names safe to search the chains by.

    A chain says «عن زرارة», not «عن زرارة بن أعين». Requiring three words — which is what
    the service did — found Zurara 84 narrations out of well over a thousand. Length was
    never what made a name safe to search; one man holding it was. So a short heading is
    searched when exactly one narrator in the corpus is headed by it, and a bare given name
    never is, however the count falls: «محمد» looks unique here only because the other
    Muhammads are headed more fully.

    Headings alone are not enough either. Muhammad b. Muslim is headed «محمد بن مسلم
    الطائفي» and «محمد بن مسلم بن رباح», never by the bare «محمد بن مسلم» the chains
    actually use — that sits among his aliases — and searching headings alone found him
    nothing at all. But an alias is where another man's name strays in: Khoei's entry on
    Zurara left «محمد بن مسلم» among his, and searching it put a thousand of the wrong
    man's narrations on Zurara's page.

    So an alias is searched when it is a shortening of one of this man's own headings. The
    bare «محمد بن مسلم» opens «محمد بن مسلم الطائفي», so it is his; on Zurara it opens
    nothing he is headed by, so it is not.
    """
    folded = [normalize_arabic(h) for h in headings]

    def allowed(name, from_heading):
        words = normalize_arabic(name).split()
        if not words:
            return False
        plain = normalize_arabic(name)
        if not from_heading and not any(h == plain or h.startswith(plain + " ") for h in folded):
            return False
        if len(words) >= 3:
            return True
        return holders.get(plain, 99) == 1 and plain not in COMMON_ISM

    out = [h for h in headings if allowed(h, True)]
    seen = {normalize_arabic(h) for h in out}
    for alias in aliases:
        if normalize_arabic(alias) not in seen and allowed(alias, False):
            out.append(alias)
            seen.add(normalize_arabic(alias))
    return out


def where_in_the_book(book, profile):
    """What lets a reader find this entry in a printed copy: its number, volume and edition.

    The number is the one the edition prints before the entry («printed entry 945» is
    al-Najāshī's 945), which extract_openiti.py recorded in the profile's notes when it read the
    heading; only a profile read from the digitisation (flag printed_entry) has one, and the
    other entries of a book are given none rather than the number an agent once wrote down.
    For al-Ṭūsī and al-Fihrist it is the edition's running number, not the per-chapter number
    al-Khoei cites them by. The volume is stated for al-Khoei («الجزء 19», of twenty-four, where
    a bare page 32 is ambiguous across the set) and for Māmaqānī (source_volume); the other
    books are one volume or do not say.
    """
    printed = "printed_entry" in (profile.get("flags") or ())
    notes = profile.get("notes") or ""
    number = ENTRY_NUMBER.search(notes) if printed else None
    volume = ENTRY_VOLUME.search(notes) if printed and book == "khoei" else None
    edition = EDITIONS.get(book) if printed else None
    return {
        "entry_number": int(number.group(1)) if number else None,
        "volume": (int(volume.group(1)) if volume
                   else profile.get("source_volume") if book == "mamaqani" else None),
        "edition_en": edition["en"] if edition else None,
        "edition_ar": edition["ar"] if edition else None,
        "edition_file": edition["file"] if edition else None,
    }


def mark_same_work(entries):
    """Say so when two entries of one man are the same book, rather than two books.

    al-Khoei files Muḥammad b. Yaḥyā al-ʿAṭṭār under «العطار», under «الأشعري» and again under
    «أبو جعفر العطار», three headings with three different texts (571, 590 and 2,993
    characters), two of them on p. 32. They are not one entry shown twice, so they are not
    merged: merging would splice three of a compiler's separate discussions into a text he
    never wrote. But a page listing «Muʿjam Rijāl al-Ḥadīth p. 32» twice, unmarked, reads as two
    books. Each entry therefore carries which of the book's entries for this man it is, how
    many there are, and the headings the others are filed under, so the page can print «a
    second heading in the same work».
    """
    by_book = defaultdict(list)
    for entry in entries:
        by_book[entry["book"]].append(entry)
    for group in by_book.values():
        for n, entry in enumerate(group, 1):
            entry["book_entry_index"] = n
            entry["book_entry_total"] = len(group)
            entry["same_work_other_headings"] = [o["heading_ar"] for o in group
                                                 if o is not entry and o["heading_ar"]]
            entry["shares_page_with"] = [o["source_key"] for o in group if o is not entry
                                         and set(o["pages"] or ()) & set(entry["pages"] or ())]


# What an English summary may say only where the Arabic it stands under says it too. The
# English column is the extraction's own summary, not a translation, and it drew on more
# than the passage: al-Najāshī's entry on al-Sakūnī, which grades nobody and names no city,
# was summarised «Kufan, reliable»; al-Kashshī's passage on Sufyān al-Thawrī «Famous Sunni
# jurist»; al-Ardabīlī's on Sayf b. ʿAmīra «Waqifi [al-Mamaqani]». Under the Arabic, such a
# line reads as the book's word, so it is withheld (rijāl audit 2026-12-12: 92 entries).
EN_CLAIMS = (
    (re.compile(r"\b(reliable|trustworth\w*|thiqa|trusted)\b", re.I),
     re.compile("ثق|وثق|موثوق|صحيح الحديث|مامون|ثبت|معتمد|يعتمد|عين|صدوق|بذاك|بذلك")),
    (re.compile(r"\b(weak\w*|da.?if|ḍaʿīf)\b", re.I),
     re.compile("ضعف|ضعي|مطعون|طعن|غمز|مضطرب|متهم|كذاب|كذب|لا يلتفت|لا يعبا|بذاك|بذلك|منكر"
                "|مناكير|فاسد|مخلط|خلط|ارتفاع|مرتفع|غال|غلو|ينكر")),
    (re.compile(r"\b(waqif\w*|fathi\w*|ghal[iu]\w*|ghulu\w*|exaggerat\w*|zaydi\w*|sunni|ʿāmmī"
                r"|ammi)\b", re.I),
     re.compile("واقف|وقف|فطح|غال|غلو|ارتفاع|مرتفع|زيد|عامي|عامه|العامة|خطابي|ناووس|كيسان"
                "|تخليط|مخلط")),
    (re.compile(r"\bkuf(an|a)\b", re.I), re.compile("كوف")),
)


def add_group_entries(documents, items):
    """al-Kashshī heads one entry with several men: print it on each man's page as well.

    The entry stays where it stands. The copy is its words and its place in the book, with no
    grade: the judgement read off it is not carried to another man. Returns counts.
    """
    pages = {d["person_id"]: d for d in documents if not d.get("moved_to")}
    went = {d["person_id"]: d["moved_to"] for d in documents if d.get("moved_to")}
    copies = khoei_relations.copied_entries()
    held = {e["source_key"]: e for d in pages.values() for e in d.get("entries") or []
            if (d["person_id"], e["source_key"]) not in copies}
    order = lambda e: (BOOK_ORDER.get(e["book"], 99), int(e["source_key"].split(":")[1]))
    counts = Counter()
    for item in items:
        doc, entry = pages.get(went.get(item["page"], item["page"])), held.get(item["key"])
        if not doc or not entry:
            counts["al-Kashshī group entries with no page or no entry, left"] += 1
            continue
        entries = doc.get("entries") or []
        if any(e["source_key"] == item["key"] for e in entries):
            continue
        copy = {**json.loads(json.dumps(entry)), "grade": "not_assessed", "grade_said": None,
                "grade_said_ar": None, "grade_leaning": None}
        entries.insert(next((n for n, e in enumerate(entries) if order(e) > order(copy)), len(entries)), copy)
        mark_same_work([e for e in entries if e["book"] == copy["book"]])
        doc.update(entries=entries, entry_count=len(entries), holds_entry=True,
                   books=sorted(set(doc.get("books") or []) | {copy["book"]}, key=lambda b: BOOK_ORDER.get(b, 99)))
        counts["al-Kashshī group entries, printed on a second man's page"] += 1
    return counts


def say_what_entries_are(documents, several_men):
    """Mark each entry a book gives to several men, and count every page's entries as they stand.

    «Entries on him» is not true of al-Kashshī's «Isḥāq b. Ismāʿīl, Ibrāhīm b. ʿAbda, al-Maḥmūdī ...»,
    so the page says it is on them all. The counts are made where a page is first put together, and
    12 pages that gave up an entry afterwards still said they had it. Runs last. Returns counts.
    """
    several_men, counts = set(several_men), Counter()
    for doc in documents:
        entries = doc.get("entries") or []
        if doc.get("moved_to"):
            continue
        for entry in entries:
            if entry.get("source_key") in several_men:
                entry["several_men"] = True
                counts["entries on several men, said to be so"] += 1
        if (doc.get("entry_count") or 0) != len(entries):
            doc["entry_count"] = len(entries)
            counts["pages whose count of entries was wrong"] += 1
        in_book = Counter(e["book"] for e in entries)
        if any(e.get("book_entry_total") not in (None, in_book[e["book"]]) for e in entries):
            mark_same_work(entries)
            counts["pages whose entries were numbered wrongly"] += 1
    return counts


def english_overreaches(english, arabic):
    """Whether an English summary claims a grade, a madhhab or Kufa its Arabic does not."""
    if not english:
        return False
    plain = re.sub("[\u064b-\u0652\u0670]", "", arabic or "").replace("أ", "ا").replace("إ", "ا")
    return any(en.search(english) and not ar.search(plain) for en, ar in EN_CLAIMS)


def book_grade(grade, key, text, book):
    """The grade a book's passage bears, as a page may print it, or None.

    The verdict's own word must stand in the passage; where it does not, the passage is read
    for the grade it does carry (al-Najāshī's «كان ثقة في الحديث، إلا أن أصحابنا قالوا…»
    extracted as «disputed»). The positions table and the entry's badge both ask this, so a
    page cannot print one grade for a passage in its table and another on the passage's card.
    """
    if not grade or (key, grade) in SAID_OF_ANOTHER:
        return None
    # «ضعيف جدا» is printed only where the book says «جدا»: al-Najāshī's «كان ضعيفا في
    # الحديث» on Jaʿfar b. Muḥammad b. Mālik is «ضعيف», whatever else he goes on to report.
    if grade == "very_weak" and not re.search("ضعيف جدا|ضعيف جد|ضعيفا جدا",
                                              re.sub("[\u064b-\u0652]", "", text or "")):
        grade = "daif"
    if shown(grade, text):
        return grade
    carried = passage_grade(text, book)
    if carried and (key, carried) in SAID_OF_ANOTHER:
        return None
    return carried


def own_entry_grade(key, text):
    """entry_grade.own_grade, less the grades struck by hand or said of another man."""
    grade = entry_grade.own_grade(key, text)
    if grade and ((key, grade) in STRUCK_GRADES or (key, grade) in SAID_OF_ANOTHER):
        return None
    return grade


def grade_words(grade, text):
    """(English, Arabic, leaning) for a grade as its passage says it: the book's formula where
    it grades a man without the word «ضعيف» or «ثقة», else the grade's own word."""
    said, leaning = GRADE_WORDS.get(grade, (None, None))
    formula = own_words(grade, text)
    if formula:
        return formula[1], formula[0], leaning
    return said, GRADE_WORDS_AR.get(grade), leaning


def document(person, source, headless):
    """One narrator, as a page will read him."""
    keys = sorted(person["source_keys"],
                  key=lambda k: (BOOK_ORDER.get(k.split(":")[0], 99), int(k.split(":")[1])))
    # An entry of al-Ṭūsī's «باب من لم يسم» is about the unnamed man, not this one: it stays
    # joined to him and is not shown as his notice.
    entry_keys = [k for k in keys if k in source and is_entry(k, source[k], headless)
                  and k not in UNNAMED]
    person["pages_of"] = {k: (source[k].get("source_pages") or []) for k in keys if k in source}

    entries, own_grades = [], {}
    for key in entry_keys:
        book, profile = key.split(":")[0], source[key]
        pages = profile.get("source_pages") or []
        grade_here = (None if (key, profile.get("reliability_grade")) in STRUCK_GRADES
                      else profile.get("reliability_grade"))
        # The badge says what the passage says, by the test the positions table uses: 617
        # badges carried an extracted grade whose word the passage does not hold —
        # al-Najāshī's «مضطرب الحديث والمذهب» on al-Muʿallā b. Muḥammad was badged
        # «disputed» (rijāl audit 2026-12-12).
        if grade_here and grade_here not in NO_VERDICT:
            grade_here = book_grade(grade_here, key, text_of(profile), book)
        # What the first extraction left «not assessed», or graded by a word the passage does
        # not hold, is read from the passage itself (entry_grade.py): 700 entries that say
        # «ثقة» in so many words stood on the page with no grade.
        if key in entry_grade.READINGS or not grade_here or grade_here in NO_VERDICT:
            grade_here = own_entry_grade(key, text_of(profile)) or grade_here
        if (key, grade_here) in STRUCK_GRADES:
            grade_here = None
        own_grades[key] = grade_here if grade_here not in NO_VERDICT else None
        said_here = grade_words(grade_here, text_of(profile)) if grade_here else (None,) * 3
        entries.append({
            "source_key": key,
            "book": book,
            "book_title": BOOK_TITLE.get(book, book),
            "book_title_ar": BOOK_TITLE_AR.get(book),
            "book_author": BOOK_AUTHOR.get(book),
            "book_author_ar": BOOK_AUTHOR_AR.get(book),
            "book_note": BOOK_NOTE.get(book),
            "heading_ar": profile.get("primary_arabic_name"),
            "heading_en": profile.get("primary_english_name"),
            "pages": pages,
            "page_first": pages[0] if pages else None,
            "text_ar": text_of(profile),
            "text_en": (None if english_overreaches(text_of(profile, arabic=False),
                                                    text_of(profile))
                        else text_of(profile, arabic=False)),
            "grade": grade_here,
            # the grade in words, as the verdicts use: a badge reading «VERY_WEAK» is our
            # vocabulary showing through, not the book's
            "grade_said": said_here[0],
            "grade_said_ar": said_here[1],
            # The entry's own leaning («for», «against», «mixed»), from the same table said_by
            # uses, so a chip can be tinted from the entry itself. said_by is built only from
            # verdicts traced to a passage that holds the grade's word, so an entry can carry a
            # grade (Sahl b. Ziyād's «كذاب») that has no said_by row at all, and a chip that
            # looked its colour up there rendered grey beside green thiqa and red daif.
            "grade_leaning": said_here[2],
            # Which Imam this entry places him under, in short. The raw statement is the book's
            # chapter heading — «أصحاب أبي جعفر محمد بن علي الثاني عليهما السلام» — and printed
            # under all three of al-Tusi's listings it said the same thing three times in the
            # longest possible way. The names are already in the hero; what an entry adds is
            # which of them this one is filed under.
            "under_imams": [IMAM_NAMES[n] for n in sorted(imam_generations(profile.get("generation")))
                            if n < len(IMAM_NAMES)],
            "under_imams_ar": [IMAM_NAMES_AR[n]
                               for n in sorted(imam_generations(profile.get("generation")))
                               if n < len(IMAM_NAMES_AR)],
            "generation": profile.get("generation"),
            "is_printed_entry": "printed_entry" in (profile.get("flags") or ()),
            **where_in_the_book(book, profile),
        })
    # al-Khoei's heading run on past its colon (khoei_lineage): the entry is filed under his
    # whole name, and the opening words alone are only where the line broke, not a heading.
    broken = {}
    for entry in entries:
        whole = khoei_lineage(entry)
        if whole:
            broken[entry["source_key"]] = (entry["heading_ar"], whole)
            entry["heading_ar"] = whole
    mark_same_work(entries)

    def traced(field, key_name="value"):
        """What the books state about him, each line attributed to the entry that states it.

        A line here names a book, so it has to be a line that book can be held to. Anything
        read from a record the page cannot open is left out — the same rule the verdicts and
        the chain links answer to — because «Kufa — Tanqih al-Maqal» beside a book with no
        entry in the corpus invites a reader to go and check a page that is not there.

        Values that differ only in spelling are one line. The city field is free text in eight
        books' hands, so one man carried «Kufan (city)» from al-Najashi and «Kufa» from
        Mamaqani and the page printed his city twice.
        """
        out, seen = [], {}
        for item in values(person, field):
            book, pages = item.get("source_book"), item.get("source_pages") or []
            value = item.get(key_name) or item.get("value")
            if not value:
                continue
            key = entry_key_for(person, book, pages, entry_keys)
            if not key:
                continue
            parts = city_parts(value) if field == "city_or_tribe" else None
            if parts is not None:
                if not city_label(parts) and not city_label(parts, arabic=True):
                    continue    # only a guess, which the page does not pass on
                value = city_label(parts) or city_label(parts, arabic=True)
            same_key = value.lower() if parts is not None else _same_value(value)
            same = seen.get(same_key)
            if same is not None:
                if BOOK_TITLE.get(book, book) not in same["also"]:
                    same["also"].append(BOOK_TITLE.get(book, book))
                    if BOOK_TITLE_AR.get(book):
                        same["also_ar"].append(BOOK_TITLE_AR[book])
                continue
            row = {key_name: value, "book": book, "book_title": BOOK_TITLE.get(book, book),
                   "book_title_ar": BOOK_TITLE_AR.get(book), "pages": pages,
                   "source_key": key, "also": [], "also_ar": []}
            # the city in Arabic where CITY_AR vouches for it, so an Arabic page does not
            # print «Kufan (city)» in the middle of a line of Arabic
            if field == "city_or_tribe":
                row["value_ar"] = city_label(parts, arabic=True)
            # «Companion of al-Sadiq» is not a thing a book says; it is what the extraction
            # made of a chapter the book wrote in Arabic. The Arabic is not translated back
            # — it is composed from the Imams the sentence names, in the forms the roster
            # carries, so an Arabic page reads «من أصحاب الباقر والصادق».
            if field == "generations":
                row["value_ar"] = generation_ar(value)
            seen[same_key] = row
            out.append(row)
        return out

    # Only what a book says. 45,729 of the 53,552 rows this used to publish were read from a
    # book's silence and then handed out under that book's name with its page numbers: 35,760
    # «not_assessed», and 9,969 «majhul», which is a positive claim — the man is unknown —
    # that no rijālī made. The connector already refused them («a grade read from a book's
    # silence is not its verdict») and the page never showed them, but the REST API handed
    # out the document whole, so an academic reading it would have found «Rijāl al-Najāshī:
    # majhūl, pp. 5–6» where al-Najāshī wrote nothing of the sort. A book that says nothing
    # produces no row; its silence is already in the entry, and in «no book grades him».
    verdicts = []
    for grade in values(person, "reliability_grades"):
        if grade.get("grade") in UNSTATED:
            continue
        book, pages = grade.get("source_book"), grade.get("source_pages") or []
        entry_key = (entry_key_for(person, book, pages, entry_keys)
                     # only where an entry of al-Khoei's was joined to the page after reading
                     or (rijal_entry(book, entry_keys, lambda k: normalize_arabic(text_of(source[k])))
                         if KHOEI_JOINED & set(entry_keys) else None))
        if (entry_key, grade.get("grade")) in STRUCK_GRADES:
            continue
        if (entry_key, book_grade(grade.get("grade"), entry_key, text_of(source[entry_key]), book)
                if entry_key else None) in STRUCK_GRADES:
            continue        # struck as «daif», extracted as «very_weak»
        verdicts.append({"grade": grade.get("grade"), "said": grade.get("raw"),
                         "stated": True,
                         "book": book, "book_title": BOOK_TITLE.get(book, book),
                         "book_title_ar": BOOK_TITLE_AR.get(book), "pages": pages,
                         "book_note": BOOK_NOTE.get(book),
                         "source_key": entry_key,
                         # Where the words were read, which is what the grade is tested
                         # against; the entry above is only where a reader can open them.
                         "read_from": read_from_key(person, book, pages, source) or entry_key})

    # The man's own entries that no verdict was tied to. Phase 1 read many grades from other
    # men's entries that mention him (al-Baṭāʾinī's fifteen all came from khoei:35, :6770 …)
    # and none from his own, so a page whose own al-Najāshī says «ثقة» — al-Ḥasan b. Muḥammad
    # b. Samāʿa — or whose own Ibn al-Ghaḍāʾirī says «لعنه الله» showed no grade at all (21 of
    # the 500 most narrated, 2026-12-11). An early notice is read by the tested lexicon
    # (grade_evidence.passage_grade: its opening words); al-Khoei's conclusion, al-Kashshī's
    # reports and Ibn al-Ghaḍāʾirī were read and quoted by a reviewer (REREAD_GRADES). Either
    # is then held to its passage like every other verdict.
    tied = {v["source_key"] for v in verdicts if v.get("source_key")}
    for key in entry_keys:
        book = key.split(":")[0]
        reviewed = REREAD_GRADES.get(key)
        if reviewed:
            grade = reviewed["grade"]
            REREAD["own entries graded from the reviewed re-reading"] += 1
        elif key not in tied:
            grade = passage_grade(text_of(source[key]), book)
            if grade:
                REREAD["own early notices graded by their opening words"] += 1
        else:
            grade = None
        if not grade or (key, grade) in STRUCK_GRADES or any(
                v["source_key"] == key and v["grade"] == grade for v in verdicts):
            continue
        verdicts.append({"grade": grade, "said": GRADE_WORDS.get(grade, (grade,))[0],
                         "stated": True, "book": book, "book_title": BOOK_TITLE.get(book, book),
                         "book_title_ar": BOOK_TITLE_AR.get(book),
                         "pages": list(person["pages_of"].get(key) or []),
                         "book_note": BOOK_NOTE.get(book), "source_key": key, "read_from": key})

    # The grade on an entry's own card is a position of its book, always: eight pages printed
    # «a liar» on the card and nothing at the head of the page. And where the entry was read
    # by hand, that reading stands over the extraction's.
    for key, grade in own_grades.items():
        if not grade:
            continue
        book = key.split(":")[0]
        if key in entry_grade.READINGS:
            verdicts = [v for v in verdicts if v["source_key"] != key or v["grade"] == grade]
        if any(v["source_key"] == key and (v["read_from"] or key) == key and v["grade"] == grade
               for v in verdicts):
            continue
        verdicts.append({"grade": grade, "said": GRADE_WORDS.get(grade, (grade,))[0],
                         "stated": True, "book": book, "book_title": BOOK_TITLE.get(book, book),
                         "book_title_ar": BOOK_TITLE_AR.get(book),
                         "pages": list(person["pages_of"].get(key) or []),
                         "book_note": BOOK_NOTE.get(book), "source_key": key, "read_from": key})

    # One position per book, not one per profile. A book is read into several profiles — Khoei's
    # entry spans five pages and phase 1 read each — and the same verdict came back once per
    # profile, so a page showed «Tanqīḥ al-Maqāl: thiqa» three times. Where a book really does
    # take two positions, as Mamaqani does in quoting al-Najashi's «weak» before concluding
    # «thiqa» himself, both are kept and the disagreement is marked.
    # A verdict is a book's position only when we can show the passage it stands in. Half of
    # the stated verdicts in the corpus — 3,735 of 7,822 — cannot be tied to any entry the page
    # holds, and 621 pages carried a reliability badge resting on nothing a reader could open.
    # They come from phase 1 records whose «pages» are a five-page window rather than a
    # citation: Tanqih al-Maqal has no printed entry in the corpus at all, so every one of its
    # verdicts is of this kind, and Khoei's sub-records carry «thiqa» into passages whose whole
    # text is «أقول: هو متحد مع ما تقدم عليه». The attribute audit measured such records at 37%
    # against 65% for entries, so presenting them as a book's word was wrong about two times
    # in three. They are kept and shown apart, named for what they are.
    stands, unsourced = {}, {}

    def set_aside(verdict, reason):
        """A grade the page holds but cannot show the reader a passage for.

        «No passage quoted» covers two different situations and a reader is owed the
        difference. Tanqih al-Maqal is not in this corpus at all — not one of its entries
        was ever extracted, though 736 grades are attributed to it — so no passage of it
        exists here to quote and none ever will until the book is added. That is a fact
        about the corpus and it is said as one. The rest are books we do hold, where the
        entry we stored does not carry the word.
        """
        # The connector reads «verdicts» straight, and told a reader «al-Najāshī: reliable»
        # where his notice says no such thing. What the page does not publish is not stated.
        verdict["stated"] = False
        if reason == "no_entry" and verdict["book"] not in BOOKS_WITH_TEXT:
            reason = "book_not_held"
        held = unsourced.setdefault(verdict["book"], {
            "book": verdict["book"], "book_title": verdict["book_title"],
            "book_title_ar": verdict["book_title_ar"],
            "grades": [], "grades_ar": [], "reason": reason})
        if held["reason"] != reason:
            held["reason"] = "either"
        word = GRADE_WORDS.get(verdict["grade"], (verdict["said"], "mixed"))[0]
        if word not in held["grades"]:
            held["grades"].append(word)
        word_ar = GRADE_WORDS_AR.get(verdict["grade"])
        if word_ar and word_ar not in held["grades_ar"]:
            held["grades_ar"].append(word_ar)

    for verdict in verdicts:
        if not verdict["stated"]:
            continue
        if not verdict["source_key"]:
            set_aside(verdict, "no_entry")
            continue
        # Tested against the words it was read from; still published only where there is an
        # entry a reader can open. Letting `read_from` license publication as well put every
        # Tanqīḥ grade back on the pages — that book has no entry here to open — and was
        # withdrawn.
        passage_key = verdict["read_from"] or verdict["source_key"]
        # The passage is citable; the question is whether it says it. A verdict is read from
        # a word, and the audit of 2026-10-10 found that where the grade's own word is absent
        # from the cited passage the claim is wrong — 36 of 36 where no verdict word stood at
        # all, 18 of 22 where only another grade's word did. 1,125 of the 4,087 verdicts the
        # page presented as a book's position are of those two kinds, 816 of them Khoei's.
        passage = text_of(source[passage_key])
        by_hand = entry_grade.READINGS.get(passage_key) == verdict["grade"]
        read_plainly = own_grades.get(passage_key) == verdict["grade"]
        if not by_hand and not (read_plainly and verdict["grade"] != "very_weak") and (
                not shown(verdict["grade"], passage) or verdict["grade"] == "very_weak"
                or (passage_key, verdict["grade"]) in SAID_OF_ANOTHER):
            # The verdict's word is not in its passage. Before setting it aside, read the
            # passage for the grade it does carry: al-Najāshī's «كان ثقة في الحديث، إلا أن
            # أصحابنا قالوا: كان يروي عن الضعفاء» was extracted as «disputed» and, set aside,
            # left the author of Nawādir al-Ḥikma «mentioned, not graded».
            carried = book_grade(verdict["grade"], passage_key, passage, verdict["book"])
            if not carried:
                set_aside(verdict, "not_in_passage")
                continue
            REREAD[f"{verdict['grade']} read from the passage as {carried}"] += 1
            if carried != verdict["grade"]:
                verdict.update(grade=carried, said=GRADE_WORDS.get(carried, (carried,))[0])
        book = verdict["book"]
        held = stands.setdefault(book, {"book": book, "book_title": verdict["book_title"],
                                        "book_title_ar": verdict["book_title_ar"],
                                        "book_note": verdict["book_note"], "positions": []})
        word, word_ar, leaning = grade_words(verdict["grade"], passage)
        if word is None:
            word, leaning = verdict["said"], "mixed"
        already = next((p for p in held["positions"] if p["grade"] == verdict["grade"]
                        and p["said_ar"] == word_ar), None)
        if already:
            already["pages"] = sorted(set(already["pages"]) | set(verdict["pages"] or []))
            continue
        # Whom a compiler is quoting, where his entry names an earlier rijālī. His position
        # is still shown — he did take it — but it is not counted a second time as though
        # another book had spoken.
        relays, relays_ar = [], []
        if book in LATE_BOOKS:
            relayed_in = normalize_arabic(passage or "")
            # Named for the reader, not keyed: «quoting Rijāl al-Najāshī», not «najashi».
            # In both scripts: an Arabic page was printing «نقلاً عن Ikhtiyār Maʿrifat
            # al-Rijāl», which is the leak this very feature introduced.
            quoted = sorted({code for name, code in RELAYED.items()
                             if normalize_arabic(name) in relayed_in
                             and (leaning not in ("for", "against")
                                  or entry_grade.quotes_verdict(passage, name, RELAYED, leaning))})
            relays = [BOOK_TITLE.get(c, c) for c in quoted]
            relays_ar = [BOOK_TITLE_AR[c] for c in quoted if BOOK_TITLE_AR.get(c)]
        held["positions"].append({"grade": verdict["grade"], "said": word,
                                  "said_ar": word_ar,
                                  "leaning": leaning, "pages": list(verdict["pages"] or []),
                                  "relays": relays, "relays_ar": relays_ar,
                                  "relay_codes": quoted if book in LATE_BOOKS else []})
    # A compiler names every earlier book he weighs, the ones he rejects too. al-Khoei's
    # «ثقة» for Ḥamdān al-Qalānisī was printed «quoting Kitāb al-Ḍuʿafāʾ, Ikhtiyār, Rijāl
    # al-Najāshī» beside al-Najāshī's «مضطرب» and the Ḍuʿafāʾ's «ضعيف»: two of the three
    # say the opposite. A book shown here on the other side is not what he is quoting.
    for held in stands.values():
        for position in held["positions"]:
            codes = position.pop("relay_codes", [])
            if position["leaning"] not in ("for", "against"):
                continue
            opposed = {c for c in codes if stands.get(c) and all(
                p["leaning"] in ("for", "against") and p["leaning"] != position["leaning"]
                for p in stands[c]["positions"])}
            if opposed:
                RELAYS_DROPPED[len(opposed)] += 1
                position["relays"] = [BOOK_TITLE.get(c, c) for c in codes if c not in opposed]
                position["relays_ar"] = [BOOK_TITLE_AR[c] for c in codes
                                         if c not in opposed and BOOK_TITLE_AR.get(c)]
    where_books_stand = []
    for book, *_rest in BOOKS:
        held = stands.get(book)
        if not held:
            continue
        held["divided"] = len({p["leaning"] for p in held["positions"]}) > 1
        where_books_stand.append(held)
    # A man known from al-Khoei alone has his whole entry on the page, so a grade the first reading
    # gave him and the entry does not hold («عالم فاضل», or a bare chain, read as «reliable») is not
    # a grade the page fails to quote. It is no grade of his.
    whole_khoei = bool(entry_keys) and all(k.startswith("khoei:") and text_of(source[k])
                                           for k in entry_keys)
    if whole_khoei:
        unsourced.pop("khoei", None)
    reported_without_a_passage = [unsourced[b] for b, *_r in BOOKS if b in unsourced]

    # Which Imams he kept company with, on the books' own say-so.
    #
    # A generation statement comes from one of two places. al-Tusi files a man under «من
    # أصحاب الصادق» and that is the book speaking; a phase 1 agent, asked the same question,
    # sometimes wrote reasoning instead — «Companion of al-Sadiq (implied by context, though
    # the entry is about his father)», «Contemporary of al-Mahdi or later (likely 4th
    # century)». Both were being read for Imam names and unioned, so Muhammad b. Yahya
    # al-'Attar — whom al-Tusi files under «باب ذكر أسماء من لم يرو عن واحد من الأئمة»,
    # among the men who narrated from no Imam at all — was printed as a companion of
    # al-Sadiq, al-Kazim, al-Rida and the Mahdi, on the same page that quoted the chapter
    # denying it.
    #
    # So the books rule. Where a book names an Imam, that is the answer and prose is not
    # consulted. Where a book says he narrated from none, that settles it too, and the page
    # says so instead of leaving a silence for a guess to fill. Prose answers only where no
    # book speaks at all, and never when it is hedged.
    from_books, from_prose, no_imam_books = set(), set(), []
    books_naming = set()   # the books whose own words name his Imams
    for statement in values(person, "generations"):
        said = statement.get("value")
        if not said:
            continue
        if ARABIC_RANGE.search(str(said)):
            if says_no_imam(said):
                no_imam_books.append(statement.get("source_book"))
            named_here = imam_generations(said)
            from_books |= named_here
            if named_here and statement.get("source_book"):
                books_naming.add(statement["source_book"])
        elif not is_reasoned(said):
            from_prose |= imam_generations(said)
    # A reading proposes; the entry's own words decide (imams_said.py).
    said_of = imams_said.said(entries, from_prose) if from_prose and not from_books else {}
    IMAMS_SAID["kept"] += len(said_of)
    IMAMS_SAID["not in the entry's words, dropped"] += (
        len(from_prose - set(said_of)) if not from_books and not no_imam_books else 0)
    # The names in his teacher lists are still read by the whole reading, as they always were.
    leaps = max([b - a for a, b in zip(sorted(from_prose), sorted(from_prose)[1:])], default=0)
    read_imams = (set() if from_books or no_imam_books or leaps > PROSE_IMAM_GAP
                  else set(from_prose))
    from_prose = set(said_of)
    # al-Khoei files men under the Imams too, in his own words; read where he is a man's only book.
    if not from_books and not no_imam_books and entries and all(
            str(e.get("source_key")).startswith("khoei:") for e in entries):
        filed = {k for e in entries if not khoei_relations.shared_by_many(e.get("text_ar"))
                 for k in imams_said.filed_by_khoei(e.get("text_ar"))}
        IMAMS_SAID["filed by al-Khoei, no reading had it"] += len(filed - from_prose)
        from_prose |= filed
        read_imams |= filed
    if from_books:
        imams = set(from_books)
    elif no_imam_books:
        imams = set()
    else:
        # A reading that leapt from al-Ṣādiq to al-Jawād used to be thrown out here whole; what is
        # left of a reading now is what the entry says, so it stands as the entry says it.
        imams = set(from_prose)

    # Who he was, in the terms the books use: the Imams he kept company with place a man in time
    # better than a date, and most men have no date at all. The city is the one the books name
    # most often; where two books name different cities both are listed under the facts below.
    # The page says who files him where and draws no conclusion from it: al-Ṭūsī lists Abū
    # Mikhnaf under ʿAlī and under al-Ṣādiq, and says of the first that it is a mistake. What a
    # scholar says of a listing is printed in his own words (generation_notes.json).
    notes = generation_notes(entries)
    # A listing a book itself rejects still shows, and is not used to work out who could have met whom.
    rejected = {n for note in notes for n in note["rejects"]} & imams
    dated = (imams - rejected) or imams
    filed_by = [BOOK_TITLE.get(b, b) for b, *_r in BOOKS if b in books_naming]
    filed_by_ar = [BOOK_TITLE_AR[b] for b, *_r in BOOKS if b in books_naming and BOOK_TITLE_AR.get(b)]
    imams_named = [IMAM_NAMES[n] for n in sorted(imams) if n < len(IMAM_NAMES)]
    imams_named_ar = [IMAM_NAMES_AR[n] for n in sorted(imams) if n < len(IMAM_NAMES_AR)]
    spans = [YEARS[n] for n in sorted(dated) if n in (YEARS or {})]
    # Cited or not said. A city or a death year read from a record we cannot show the reader
    # is an assertion the page cannot support, and the audit put the city field at 67% on
    # entries against 48% across every record that carries one.
    def cited(field, key_name="value"):
        out = []
        for item in values(person, field):
            if not item.get(key_name):
                continue
            if entry_key_for(person, item.get("source_book"),
                             item.get("source_pages") or [], entry_keys):
                out.append(item[key_name])
        return out

    def reported(field, key_name="value"):
        """What a record says but cannot show: the same claim, without a passage behind it.

        The gate above is right to keep an untraceable city out of the field the page states
        as fact. Dropping it altogether is a different thing, and it was costing readers what
        the sources do say: a city for 8% of men, a death year for 1.7%, with no way to tell
        «no book says where he lived» from «a book says it and we would not pass it on». A
        verdict in that position is already carried and marked — `reported_without_a_passage`
        — so a city and a death year are carried the same way and marked the same way.
        """
        out = []
        for item in values(person, field):
            if not item.get(key_name):
                continue
            if not entry_key_for(person, item.get("source_book"),
                                 item.get("source_pages") or [], entry_keys):
                out.append(item[key_name])
        return out

    cities = cited("city_or_tribe")
    # A companion of an Imam did not die before that Imam's time. Faḍāla b. Ayyūb, who kept
    # company with al-Kāẓim, carried «2» as a death year, and Jaʿfar b. Bashīr «2» beside
    # 208 and 218: read off something that was not a year. Ḥamza's 3 and Jaʿfar al-Ṭayyār's
    # 8 stand, because the Prophet's time began before them.
    earliest = min((YEARS[o][0] for o in imams if YEARS and o in YEARS), default=None)

    def too_early(year):
        # twenty years' grace: Ṭūsī counts among an Imam's companions men who met him
        # before his imamate began
        return isinstance(year, int) and earliest is not None and year < earliest - 20

    died = [y for y in cited("death_years") if not too_early(y)]
    said_cities, said_died = reported("city_or_tribe"), reported("death_years")
    said_died = [y for y in said_died if not too_early(y)]
    city = Counter(cities).most_common(1)[0][0] if cities else None
    # A year read out of the entry by rule beats a year an agent read in phase 1, where the
    # two differ in the way a misreading differs — «إحدى وثلاثمائة» is 301, not 311. The
    # table holds only those, each one checked by hand; see arabic_years.py.
    # A death year the entry does not state is reported, never stated. The books give one
    # for 4% of men and the extraction read many of the rest off something else — a teacher's
    # year, the year a man taught, a year he was still alive. The entry either says when he
    # died or it does not, and that is a thing a rule can settle for every man at once.
    stated_years = set()
    for passage in (e.get("text_ar") or "" for e in entries):
        stated_years |= {y["year"] for y in arabic_years.years_in(passage) if y["about_death"]}

    death_year = died[0] if died else None
    corrected = DEATH_YEARS.get(person["person_id"])
    if corrected and death_year == corrected.get("was"):
        death_year = corrected["year"]
    said_death_year = None
    if death_year and stated_years and death_year not in stated_years:
        said_death_year, death_year = death_year, None
    elif death_year and not stated_years:
        said_death_year, death_year = death_year, None
    # Every entry's own words, to test a claim against. The same test `field_check.py` runs
    # over the corpus — grades have had one since the beginning and relations too; a city, a
    # kunya and a title were printed and searched with nothing behind them.
    passages = [e.get("text_ar") or "" for e in entries]
    passages.append(person.get("primary_arabic_name") or "")

    # A city the entry does not bear out joins the ones that were never traceable: shown as
    # reported, never as stated.
    if city and field_check.borne_out(city, city_ar(city), passages) == "not in the passage":
        said_cities, city = list(cities), None
    said_city = (Counter(said_cities).most_common(1)[0][0]
                 if said_cities and not city else None)
    said_death = (said_died[0] if said_died and not died else None) or said_death_year
    place_parts, said_parts = city_parts(city), city_parts(said_city)
    life = {"imams": imams_named,
            "imams_ar": imams_named_ar,
            "imams_rejected": [IMAM_NAMES[n] for n in sorted(rejected)],
            "city": city_label(place_parts),
            "city_ar": city_label(place_parts, arabic=True),
            "died": death_year,
            "died_ar": arabic_digits(death_year) if death_year else None,
            # Said by a record we cannot show a passage for, and only where the traced field
            # is empty. The page must print these differently: they are reported, not shown.
            "city_reported": city_label(said_parts),
            "city_reported_ar": city_label(said_parts, arabic=True),
            "died_reported": said_death,
            "died_reported_ar": arabic_digits(said_death) if said_death else None,
            # Said, not missing: a book that files him among those who narrated from no Imam
            # has answered the question, and the page prints the answer rather than an empty
            # line. Where another book does name an Imam the two stand together, because the
            # books disagreeing is itself what a reader needs to know.
            "no_imam": bool(no_imam_books),
            "no_imam_books": [BOOK_TITLE.get(b, b) for b in sorted(set(no_imam_books)) if b],
            "no_imam_books_ar": [BOOK_TITLE_AR[b] for b in sorted(set(no_imam_books))
                                 if BOOK_TITLE_AR.get(b)]}

    # Where the books leave him, in one word: a reader wants to know whether he is relied on
    # before reading eight entries, and the honest answer is often «they disagree».
    # What the books actually say, grouped by the word they say it with, so a page can quote
    # them instead of pronouncing over them. «Held reliable» is nobody's word: the rijālī
    # wrote «ثقة», and a reader — a scholar above all — wants that word and the book it
    # stands in, not our summary of it.
    said_by = []
    for book in where_books_stand:
        for position in book["positions"]:
            row = next((r for r in said_by if r["grade"] == position["grade"]), None)
            if row is None:
                row = {"grade": position["grade"], "said": position["said"],
                       "said_ar": position["said_ar"], "leaning": position["leaning"],
                       "books": [], "books_ar": [], "relayed": [], "relayed_ar": []}
                said_by.append(row)
            if book["book_title"] not in row["books"]:
                row["books"].append(book["book_title"])
                if book.get("book_title_ar"):
                    row["books_ar"].append(book["book_title_ar"])
            for title in position.get("relays") or []:
                if title not in row["relayed"]:
                    row["relayed"].append(title)
            for title in position.get("relays_ar") or []:
                if title not in row["relayed_ar"]:
                    row["relayed_ar"].append(title)
    said_by.sort(key=lambda r: (r["leaning"] != "for", -len(r["books"])))

    def speaks_for_itself(book, position):
        """A compiler quoting a book that has spoken here is that book, not another voice."""
        if book["book"] not in LATE_BOOKS or not position.get("relays"):
            return True
        return not (set(position["relays"])
                    & {b["book_title"] for b in where_books_stand})

    for_him = {b["book_title"] for b in where_books_stand
               for p in b["positions"] if p["leaning"] == "for" and speaks_for_itself(b, p)}
    against_him = {b["book_title"] for b in where_books_stand
                   for p in b["positions"]
                   if p["leaning"] == "against" and speaks_for_itself(b, p)}
    # the same two sets by book, so the Arabic sentence can name the books it means in Arabic
    # and keep the printed order of the eight rather than sorting them by a Latin title
    # Through the same filter as the English, which it did not use to run through: the
    # Arabic page was counting al-Khoei quoting al-Najashi as a fourth voice for Zurara
    # where the English counted three, so the two pages gave a reader two different answers
    # to «how many books hold him reliable».
    for_him_ar = [b["book_title_ar"] for b in where_books_stand if b.get("book_title_ar")
                  and any(p["leaning"] == "for" and speaks_for_itself(b, p)
                          for p in b["positions"])]
    against_him_ar = [b["book_title_ar"] for b in where_books_stand if b.get("book_title_ar")
                      and any(p["leaning"] == "against" and speaks_for_itself(b, p)
                              for p in b["positions"])]
    standing = ("disputed" if for_him and against_him else "trusted" if for_him
                else "weakened" if against_him else "unstated")
    # Why there is no standing, said as a fact about the page and never as a verdict. The
    # page used to print «مهمل» here for 13,025 of 14,200 men: muhmal is a rijālī's
    # classification, not ours to assign, and for 2,306 of them a book does grade the man —
    # al-Ṣadūq himself among them — only not in a passage this page can quote (2026-12-12).
    standing_detail = None
    if standing == "unstated":
        # praise short of a grade («فاضل، جليل») is left without «no verdict on him» beside it
        praised = whole_khoei and re.search(
            r"(?<!\w)(?:ال|و|كان )?(?:فاضل|عالم|فقيه|جليل|صالح|زاهد|عابد|ورع|محقق|أديب|مدح|ممدوح|ثقة|ضعيف|مجهول|غال)",
            " ".join(text_of(source[k]) for k in entry_keys))
        standing_detail = ("graded_unquoted" if reported_without_a_passage or praised
                           else "no_verdict" if entries else "no_entry")

    # Whose authority the one word rests on. The eight books are not eight equal voices: al-
    # Najāshī and al-Ṭūsī wrote within living memory of the men they assess, al-Ardabīlī in
    # 1101 and al-Khoei in 1413 are reading the same early books we are, and the ascription
    # of the Ḍuʿafāʾ to Ibn al-Ghaḍāʾirī is disputed — al-Khoei held it unproven and would
    # not weaken a man on it. Flattening them put «Held weak» at the head of 48 pages on the
    # Ḍuʿafāʾ alone, and «Held reliable» on 319 where no early book says so. The verdict
    # stands, because the books do say it; the page now says on whose word.
    spoke = {b["book_title"] for b in where_books_stand
             for p in b["positions"]
             if p["leaning"] == ("against" if standing == "weakened" else "for")}
    said_it = {b["book"] for b in where_books_stand
               for p in b["positions"]
               if standing == "disputed" or p["leaning"] == (
                   "against" if standing == "weakened" else "for")}
    # Whom the compilers were quoting, where no early book of ours states a position: the
    # authority is early even though it reaches the reader through al-Khoei.
    early_titles = {BOOK_TITLE[c] for c in EARLY_BOOKS if c in BOOK_TITLE}
    relayed_early = {code for b in where_books_stand for p in b["positions"]
                     for code in p.get("relays") or []
                     if code in early_titles and (
                         standing == "disputed"
                         or p["leaning"] == ("against" if standing == "weakened" else "for"))}
    rests_on = ""
    if standing in ("trusted", "weakened", "disputed"):
        if said_it == {"duafa"}:
            rests_on = "duafa_only"
        elif said_it & EARLY_BOOKS:
            rests_on = "early"
        elif relayed_early:
            rests_on = "early_relayed"
        else:
            rests_on = "late"

    naming = khoei_headings.naming_key(
        person.get("anchor"), entries,
        (source.get(person.get("anchor")) or {}).get("primary_arabic_name"))
    anchor = source.get(naming) or {}

    def key_of(book, pages):
        """Which of this man's records a statement was read from."""
        same = [k for k in keys if k.split(":")[0] == book]
        if len(same) == 1:
            return same[0]
        for key in same:
            held = set(person["pages_of"].get(key) or ())
            if pages and held and set(pages) & held:
                return key
        return None

    stated_keys = set(entry_keys)
    def text_for(key):
        return text_of(source[key]) if key in source else None

    # The first extraction read no teacher or student from al-Khoei's printed entries; where he
    # is the only book a man has, they are read from his sentence (khoei_relations.py).
    read_from, read_to = [], []
    whole = entry_keys and all(key.startswith("khoei:") for key in entry_keys)
    if entry_keys:
        for key in entry_keys if whole else [k for k in entry_keys if k in KHOEI_JOINED]:
            teachers, students = khoei_relations.statements(key, source[key], text_of(source[key]))
            read_from += teachers
            read_to += students
        # on an older book's page only the names its lists lacked, each read against his text
        for key in () if whole else entry_keys:
            teachers, students = khoei_relations.names_missed(key, KHOEI_NAMES_MISSED)
            read_from += teachers
            read_to += students
    all_from = sources_by_name(values(person, "narrated_from") + read_from, stated_keys, key_of,
                               text_for)
    # Every word of every name he goes by: a chain names him by kunya or nisba as often as by
    # ism — «قال حدثنا أبو ضمرة بكتابه», «عن الوشاء» — and a pupil before that heard from him.
    own_words = {word for n in [e.get("heading_ar") for e in entries]
                 + [v.get("value") for f in ("primary_names", "arabic_aliases", "kunyahs_arabic")
                    for v in values(person, f)]
                 if isinstance(n, str) and ARABIC_RANGE.search(n)
                 for word in relation_evidence.arabic_tokens(n)}
    all_to = sources_by_name(values(person, "narrated_to") + read_to, stated_keys, key_of, text_for,
                             own_words)

    # Three lists, because they are three different claims and the page may not blur them:
    # men a book says he learned from, men who merely stand beside him in an index of
    # chains, and the Imams, who everyone transmits from and who bury the rest if mixed in.
    # Four lists now, because the gate adds a fourth claim: men a book says he learned from
    # and names in the entry it says it in; men a book says it of in an entry that does not
    # name them; men who merely stand beside him in an index of chains; and the Imams, who
    # everyone transmits from and who bury the rest if mixed in.
    def split(links):
        return ([m for m in links if m["kind"] != "imam" and m["stated"]],
                [m for m in links if m["kind"] != "imam" and not m["stated"]
                 and not m["unsaid"]],
                [m for m in links if m["kind"] == "imam" and not m["unsaid"]],
                [m for m in links if m["unsaid"]])

    all_from = settle_imams(all_from, imams | read_imams, True)
    all_to = settle_imams(all_to, imams | read_imams, False)
    if whole_khoei and not any(khoei_relations.shared_by_many(text_of(source[k])) for k in entry_keys):
        # his whole entry is on the page: what it does not say of the man is not credited to it
        texts = [text_of(source[k]) for k in entry_keys]
        held = lambda name, text: relation_evidence.names_him(name, text, whole_arabic, fold_english)
        named = {"khoei": BOOK_TITLE["khoei"], "ar": BOOK_TITLE_AR["khoei"]}

        def by_his_words(rows, side):
            people = khoei_relations.tested([r for r in rows if r["kind"] != "imam"], side, texts, held,
                                            named["khoei"], named["ar"])
            ours = []
            for row in (r for r in rows if r["kind"] == "imam"):
                ordinal = re.match(r"i(\d\d)$", row.get("imam_id") or "")
                k = int(ordinal.group(1)) if ordinal else None
                if (side == "to" or row["stated"] or k is None or row["books"] != [named["khoei"]]
                        or k in imams or imams_said.said(entries, {k})):
                    ours.append(row)
            KHOEI_TESTED["not in his entry, taken off"] += len(rows) - len(people) - len(ours)
            return people + ours

        all_from, all_to = by_his_words(all_from, "from"), by_his_words(all_to, "to")
    narrated_from, chain_from, imams_from, unsaid_from = split(all_from)
    narrated_to, chain_to, imams_to, unsaid_to = split(all_to)

    # His own headings, which the aliases are tested against: an alias whose ism or lineage
    # is not his is another man's (lineage.py). The headings themselves are not tested.
    own_lineage = [n["value"] for n in values(person, "primary_names") if n.get("value")]
    own_lineage += [e["heading_ar"] for e in entries if e.get("heading_ar")]
    own_lineage += [person["primary_arabic_name"]] if person.get("primary_arabic_name") else []
    own_lineage_en = [person["primary_english_name"]] if person.get("primary_english_name") else []
    own_lineage_en += [e["heading_en"] for e in entries if e.get("heading_en")]

    own_heading_forms = [n["value"] for n in values(person, "primary_names") if n.get("value")]
    own_heading_forms += [e["heading_ar"] for e in entries if e.get("heading_ar")]

    own_words = {w for h in own_heading_forms + own_lineage for w in normalize_arabic(h).split()}

    def another_mans_laqab(value):
        """«العمركي» alone among ʿAlī b. Jaʿfar's names is his student al-ʿAmrakī b. ʿAlī, whom
        the books head by it; «العبيدي» on Ḥammād b. ʿĪsā is Muḥammad b. ʿĪsā al-ʿUbaydī. A
        one-word nisba or laqab no heading of his carries, that opens another man's heading,
        is that man's."""
        words = normalize_arabic(value).split()
        return (len(words) == 1 and words[0].startswith("ال") and words[0] not in own_words
                and HEADING_FIRST_WORDS.get(words[0], 0) > 0)

    def his_alias(value):
        return not lineage.foreign(value, own_lineage) and not lineage.foreign_ibn(
            value, own_lineage, own_heading_forms,
            lambda _form: HOLDERS.get(normalize_arabic(value), 0) > 0, COMMON_ISMS) \
            and not another_mans_laqab(value)

    all_names_ar = [n["value"] for n in values(person, "primary_names") if n.get("value")]
    not_his = set().union(*(NOT_HIS.get(k, set()) for k in person.get("source_keys") or []))
    entry_texts = [e.get("text_ar") or "" for e in entries]
    for n in values(person, "arabic_aliases"):
        if not n.get("value") or another_mans_name(person, n["value"]) or not his_alias(n["value"]):
            continue
        if a_books_title(n["value"], entry_texts):
            continue
        if normalize_arabic(n["value"]) in not_his:
            continue
        tidied = without_note(lineage.without_chain_words(n["value"]))
        if tidied and not tidied[1]:   # a slip is searched (search_ar below), not listed
            all_names_ar.append(tidied[0])
    all_names_ar = [n for n in all_names_ar if n]
    all_names_ar = list(dict.fromkeys(all_names_ar))
    own_headings = [normalize_arabic(n["value"]) for n in values(person, "primary_names")
                    if n.get("value")]
    own_headings += [normalize_arabic(e["heading_ar"]) for e in entries if e.get("heading_ar")]
    group_kind = {n: not_a_personal_name(n, own_headings) for n in set(all_names_ar)}
    # A name that ran on into the entry's text is the name and not the text: «يحيى بن حبيب في
    # الكافي عدة من أصحابنا عن سهل بن زياد…» is shown, searched and listed as «يحيى بن حبيب».
    names_ar = list(dict.fromkeys(name_only(n) for n in all_names_ar if not group_kind[n]))
    names_group_ar = [{"value": n, "kind": group_kind[n]} for n in sorted(set(all_names_ar))
                      if group_kind[n]]
    # The names a book actually headed an entry with, apart from every name merely written
    # inside one. The chain search uses these and not the aliases: Khoei's entry on Zurara
    # carries «محمد بن مسلم» among the names in its text — one of them «محمد بن مسلم مضمرة»,
    # which is a form of narration and not a name — and searching the chains by it put a
    # thousand of Muhammad b. Muslim's narrations on Zurara's page. A heading is the book
    # saying «this entry is about this man»; an alias is only a name that appeared nearby.
    # Nothing is lost by the distinction: the short forms the chains use are headings too,
    # «زرارة بن أعين» and «سهل بن زياد» among them.
    headings_ar = {n["value"] for n in values(person, "primary_names") if n.get("value")}
    headings_ar |= {e["heading_ar"] for e in entries if e.get("heading_ar")}
    # The anchor's own opening line, explicitly: the heading below may shorten it, and a
    # search for the lineage, or a chain name resolved against it, must still reach him.
    headings_ar |= {n for n in (anchor.get("primary_arabic_name"),
                                person.get("primary_arabic_name")) if n}
    # The page's heading is chosen from the headings as the books print them; the cleaned
    # forms are what is searched and listed.
    # The bare opening words of a broken al-Khoei heading are no heading of his when other men
    # are filed under the same words — unless a book also files him under exactly those
    # words. Held by him alone they still name him, and stay: «موسى بن جعفر بن محمد» is a
    # better heading than the lineage to ʿAlī it opens. The chain resolver and the relations
    # join read them either way, so the links they made are not moved by the rename.
    unbroken = {normalize_arabic(e["heading_ar"]) for e in entries
                if e["source_key"] not in broken and e.get("heading_ar")}
    only_broken = {normalize_arabic(bare) for bare, _ in broken.values()
                   if HOLDERS.get(normalize_arabic(bare), 0) > 1} - unbroken
    # held by him alone, the bare words stay a heading: they are what the chains call him
    headings_ar |= {bare for bare, _ in broken.values() if normalize_arabic(bare) not in only_broken}
    broken_off = {h for h in headings_ar if normalize_arabic(h) in only_broken}
    headings_ar -= broken_off
    # Every broken entry's bare words, whether or not they were also one of his headings, are
    # what the resolver and the join read before the fix, and go on reading: without them
    # al-Ṣadūq lost «محمد بن علي بن الحسين», and al-Ṣaffār's student row went to the line
    # al-Ṭūsī gives Imam al-Bāqir.
    bare_keys = {bare for bare, _ in broken.values()} | broken_off
    raw_headings_ar = set(headings_ar)
    headings_ar = {name_only(h) for h in headings_ar} - {""}
    # The chain search goes on reading the bare words a broken heading gave way to: which
    # narrations a page finds is not this change's to decide.
    search_ar = searchable(sorted(headings_ar | ({name_only(h) for h in broken_off} - {""})),
                           sorted({without_note(n["value"])[0] for n in values(person, "arabic_aliases")
                                   if n.get("value") and his_alias(n["value"])
                                   and normalize_arabic(n["value"]) not in not_his
                                   and without_note(n["value"])}), HOLDERS)
    own_words_en = {transliterate._english_skeleton(w) for h in own_lineage_en for w in h.split()}

    def another_mans_laqab_en(value):
        """The English of another_mans_laqab, by consonants, since the spellings differ:
        «al-'Amriki» alone on ʿAlī b. Jaʿfar is «al-'Amraki ibn Ali»."""
        words = value.split()
        if len(words) != 1 or not value.lower().startswith(("al-", "el-")):
            return False
        key = transliterate._english_skeleton(value)
        return bool(key) and key not in own_words_en and ENGLISH_FIRST_WORDS.get(key, 0) > 0

    all_names_en = [n["value"] for n in values(person, "english_aliases")
                    if n.get("value") and not another_mans_english(person, n["value"])
                    and not lineage.foreign_en(n["value"], own_lineage_en)
                    and not another_mans_laqab_en(n["value"])]
    tidied_en = [without_note(n, arabic=False) for n in all_names_en]
    all_names_en = list(dict.fromkeys(t[0] for t in tidied_en if t and not t[1]))
    names_en = [n for n in all_names_en if not not_a_personal_name(n, [], english=True)]
    names_group_en = [{"value": n, "kind": "family"} for n in sorted(set(all_names_en))
                      if not_a_personal_name(n, [], english=True)]

    display_ar = anchor.get("primary_arabic_name") or person.get("primary_arabic_name")
    # What relations_join keys on, as it stood before run-on headings were cut: see _join_ar.
    raw_display_ar = display_ar
    # A page anchored on a broken entry is headed by the whole name; a name over seven words
    # is still shortened below, to the bare words where they name him alone.
    lineage_heading = naming in broken
    if lineage_heading:
        display_ar = broken[naming][1]
    raw_names_ar = [n for n in all_names_ar if not group_kind[n]]
    def split_by_evidence(raw):
        """What the entry's words hold, and what only a record says."""
        held, said = [], []
        for value in sorted(raw):
            (held if field_check.borne_out(value, value, passages) != "not in the passage"
             else said).append(value)
        return held, said

    kunyahs, kunyahs_said = split_by_evidence(
        {only for whole in (whole_kunya(k["value"], set(names_ar) | headings_ar)
                            for k in values(person, "kunyahs_arabic") if k.get("value"))
         if whole for only in kunyas_only(whole)})
    titles, titles_said = split_by_evidence(
        {t["value"] for t in values(person, "titles") if t.get("value")})

    clean = name_only(display_ar)
    # «أبو عبد الله شيخ من أصحابنا» is a shaykh, and cut to «أبو عبد الله» he would be taken
    # for al-Ṣādiq and his page sent to the Imam's. A cut that leaves an Imam's name is not made.
    if (clean != display_ar and len(IMAM_ROSTER.identify(normalize_arabic(clean))) == 1
            and len(IMAM_ROSTER.identify(normalize_arabic(display_ar))) != 1):
        clean = display_ar
    cut_prose = clean != display_ar
    if clean != display_ar:
        # Prefer a heading of his own that was never contaminated, and only cut when there
        # is none: a book's own filing name beats our repair of another one.
        # Ties broken by the anchor's own name, then alphabetically. headings_ar is a set,
        # and ordered by length alone the winner among equal lengths was whichever the
        # interpreter's string hashing put first: «مسلم» or «سليم بن أبي حبة», «بن بابويه» or
        # «بن موسى», changing from one build to the next with nothing in the books changed.
        candidates = [h for h in raw_headings_ar if 2 <= len(h.split()) and name_only(h) == h]
        if cut_by_earlier_list(display_ar):
            # Cut by the earlier list: his shortest clean heading, as these have always had.
            whole = sorted(candidates, key=lambda h: (len(h.split()), h != clean, h))
        else:
            # Cut only by the wider list. The cut name is read off his own entry, so it
            # stands unless a book heads him with exactly those words: falling back to the
            # shortest clean heading swapped one name for another he is also filed under,
            # «علي بن أبي حمزة البطائني» for «ابن السراج», «عبد الله بن السراج» for «عبد
            # الله». A one-word cut still looks for a fuller heading, though not one that
            # merely opens another heading of his.
            folded = {h: normalize_arabic(h) for h in candidates}
            same = [h for h in sorted(candidates) if folded[h] == normalize_arabic(clean)]
            if same or len(clean.split()) >= 2:
                whole = same or [clean]
            else:
                whole = [h for h in sorted(candidates, key=lambda h: (len(h.split()), h))
                         if not any(other != h and folded[other].startswith(folded[h] + " ")
                                    for other in candidates)]
        display_ar = whole[0] if whole else clean
    # The whole line, kept for the body: a reader who wants to see the lineage the entry
    # opens with should not have to take our word that we shortened a real name.
    nasab_ar = display_ar
    display_ar = short_heading(display_ar, raw_headings_ar)
    display_en = anchor.get("primary_english_name") or person.get("primary_english_name")
    if display_en and display_en.rstrip().endswith(("...", "\u2026")):
        display_en = None      # a truncation, not a name
    display_en = transliterate.respell(display_ar, display_en)
    made = False
    corrected = HEADING_CORRECTED.get(person.get("person_id"))
    if corrected and corrected in headings_ar:
        # Only which heading wins. nasab_ar is left alone: the lineage read off the entry is
        # «الحسن بن حمزة بن علي بن عبد الله…», which agrees with the correction and is the
        # reader's evidence for it, so flattening it here would throw away the proof.
        display_ar = corrected
        display_en, made = english_for_heading(display_ar, names_en, TRANSLITERATION)
        display_en = transliterate.respell(display_ar, display_en)
    nisba = []
    if entries and all(e["book"] == "khoei" for e in entries):
        nisba = next((khoei_nisba(e) for e in entries if khoei_nisba(e)
                      and normalize_arabic(e["heading_ar"]) == normalize_arabic(display_ar)), [])
    nisba = [w for w in nisba if w not in display_ar.split()]
    if nisba:
        display_ar = nasab_ar = " ".join([display_ar] + nisba)
        display_en, made = english_for_heading(display_ar, names_en, TRANSLITERATION)
        display_en = transliterate.respell(display_ar, display_en)
    # The anchor's English was made from the line the Arabic was cut free of when it runs
    # well past the Arabic; a book's English a word or two longer is its own spelling.
    runs_on = bool(cut_prose and display_en
                   and len(display_en.split()) > len(display_ar.split()) + 2)
    if display_ar != nasab_ar or runs_on or lineage_heading:
        # The Arabic moved to his filing name, so the English follows it rather than going on
        # reciting a lineage the Arabic beside it no longer does — or the prose the Arabic
        # was cut free of, which the anchor's English was made from.
        display_en, made = english_for_heading(display_ar, names_en, TRANSLITERATION)
    if not display_en and display_ar:
        display_en = transliterate.english_for(display_ar, TRANSLITERATION)
        made = bool(display_en)
    # The English must name the man the Arabic beside it names: «Sa'd ibn Allah» for «سعد بن
    # عبد الله», «Ahmad ibn Qarun» for «أحمد بن هارون», another book's heading for him («Sulayman
    # al-A'mash» for «سليمان بن مهران»), or a different man entirely, are rendered again.
    display_en, english_fix = transliterate.checked_english(
        display_ar, display_en, names_en, TRANSLITERATION)
    if english_fix == "rebuilt":
        made = True
    ENGLISH_FIXES[english_fix] += 1
    display_en = english_heading_tidy(display_en)
    kept_whole, title_was = display_ar == nasab_ar, display_ar
    display_ar, display_en, names_en = title_put_right(
        [e["source_key"] for e in entries], display_ar, display_en, names_en)
    if display_ar != title_was:
        # «ميسر وعبد الله بن عجلان» is a line on two men, not another name of either
        headings_ar.discard(title_was)
    if kept_whole or display_ar == nasab_ar:
        nasab_ar = None

    # The blurb opens on the man's name, so it is written after the heading is settled: it
    # used to recite the whole nasab a second time, directly under the line that already
    # shows it.
    display = display_en or display_ar or "He"
    # The blurb a reader wants before the eight entries: when he lived, where, and where the
    # books leave him. It is assembled from the statements below it and says nothing they do
    # not — the books are named, so a reader can see whose judgment each clause carries.
    said = []
    filed = ""
    if imams_named and filed_by:
        filed = (join_names(filed_by) + (" list " if len(filed_by) > 1 else " lists ") + "{who}"
                 + " among the companions of " + join_names(imams_named) + ". ")
    elif imams_named:
        filed = said_sentence(said_of)
    city_en = city_phrase(place_parts) if life["city"] else None
    if city_en:
        said.append(f"{display} was {city_en}")
    if life["died"]:
        said.append((f"and died in {life['died']} AH") if said
                    else f"{display} died in {life['died']} AH")
    where = ""
    if standing == "disputed":
        where = ("The books are divided about him: " + join_names(sorted(for_him))
                 + (" hold" if len(for_him) > 1 else " holds") + " him reliable, while "
                 + join_names(sorted(against_him))
                 + (" weaken" if len(against_him) > 1 else " weakens") + " him.")
    elif standing == "trusted":
        where = join_names(sorted(for_him)) + (" hold" if len(for_him) > 1 else " holds") + \
            " him reliable."
    elif standing == "weakened":
        where = join_names(sorted(against_him)) + (" weaken" if len(against_him) > 1 else " weakens") + \
            " him."
    # «him» once the sentence before has named him
    woman = bool(_WOMAN.search(display_ar or ""))
    filed = (filed.replace("{who}", display, 1).replace("{who}", "her" if woman else "him")
             .replace("{he}", "she" if woman else "he"))
    if filed and said:
        said[0] = said[0].replace(display, "She" if woman else "He", 1)
    blurb = filed + ((" ".join(said) + ". ") if said else "") + where

    said_ar = []
    filed_ar = ""
    if imams_named_ar and filed_by_ar:
        filed_ar = ("في " + join_names_ar(filed_by_ar) + ": " + (display_ar + " " if display_ar else "")
                    + "من أصحاب " + join_names_ar(imams_named_ar) + ". ")
    elif imams_named_ar:
        filed_ar = said_sentence(said_of, display_ar or "", woman)
    city_said_ar = city_phrase(place_parts, arabic=True) if life["city_ar"] else None
    if city_said_ar:
        said_ar.append((("وهي " if woman else "وهو ") if filed_ar else display_ar + " " if display_ar else "") + city_said_ar)
    if life["died_ar"]:
        said_ar.append(("وتوفي سنة " + life["died_ar"] + " هـ") if said_ar
                       else ((display_ar + " " if display_ar and not filed_ar else "") + "توفي سنة "
                             + life["died_ar"] + " هـ"))
    where_ar = ""
    if standing == "disputed":
        where_ar = ("اختلفت فيه الكتب: يوثّقه " + join_names_ar(for_him_ar)
                    + "، ويضعّفه " + join_names_ar(against_him_ar) + ".")
    elif standing == "trusted" and for_him_ar:
        where_ar = "يوثّقه " + join_names_ar(for_him_ar) + "."
    elif standing == "weakened" and against_him_ar:
        where_ar = "يضعّفه " + join_names_ar(against_him_ar) + "."
    blurb_ar = filed_ar + (("، ".join(said_ar) + ". ") if said_ar else "") + where_ar

    # Each entry's heading as the page prints it — «filed under …», the short list of his
    # names — is the name, not the citation it ran into. Done last, so every choice above
    # was made from the headings as the books print them.
    for entry in entries:
        if entry.get("heading_ar"):
            entry["heading_ar"] = name_only(entry["heading_ar"])
        if entry.get("same_work_other_headings"):
            entry["same_work_other_headings"] = [name_only(h) for h in
                                                 entry["same_work_other_headings"]]

    # A man renamed only because the wider prose list cut his heading is joined under the
    # names he had before: his cut name can be the name of a second record of the same man
    # (al-Mufīd, Ibn al-Walīd), and a name two records hold joins nobody. Everyone else is
    # joined exactly as before.
    newly_cut = cut_prose and not cut_by_earlier_list(raw_display_ar)
    join_ar = (list(raw_headings_ar) + sorted(bare_keys) + raw_names_ar
               + [raw_display_ar if newly_cut else display_ar])
    join_en = list(names_en) + ([] if newly_cut or runs_on else [display_en])
    return {
        "_join_ar": join_ar,
        # The headings as the books print them, before a run-on was cut back to the name, for
        # the chain resolver alone (kept in the dump, dropped before the load). Cut, al-
        # Ardabīlī's «أبو على الأشعري اسمه أحمد بن إدريس ويجئ لغيره» became a second
        # «أبو على الأشعري», and al-Kulaynī's shaykh lost 22 links to a tie with it.
        "_resolver_headings_ar": sorted(set(raw_headings_ar) | bare_keys | {raw_display_ar} - {None}),
        "_join_en": join_en,
        "person_id": person["person_id"],
        # the anchor entry's own heading, not the longest name the merge found: that gave Ibn Abi
        # 'Umayr the garbled «أبو أحمد بن محمد بن زياد الأزدي»
        "display_ar": display_ar,
        "display_en": display_en,
        # True where no book printed him an English name and we made one from his Arabic, so
        # a page can say so rather than passing our spelling off as a book's.
        "display_en_made": made,
        # The anchor entry's opening line, where the heading above is a shorter name a book
        # files him under. None where the two are the same, so a page can show it or not.
        "nasab_ar": nasab_ar,
        "anchor_key": person.get("anchor"),
        "slug": slugify(display_en or ""),
        "names_ar": sorted(set(names_ar)),
        "headings_ar": sorted(headings_ar),
        "search_ar": sorted(search_ar),
        "names_en": sorted(set(names_en)),
        # Family and title forms stay in the searched fields: a reader looking up «آل أعين» must
        # find Zurāra even though the page no longer lists it among his names.
        "names_group_ar": names_group_ar,
        "names_group_en": names_group_en,
        "normalized_ar": sorted({normalize_arabic(name_only(n)) for n in all_names_ar} - {""}),
        "normalized_en": sorted({n.lower() for n in all_names_en}),
        "kunyahs_ar": kunyahs,
        "titles": titles,
        # The nisbas his own names close on, so a reader searching «الطوسي» or «al-Ahwazi» is
        # answered by every man the books so name, the best known first — not only by the one
        # whose record happened to list the nisba among his titles.
        # His headings only: an alias is where another man's name strays in.
        "nisbas_ar": sorted({w for n in [display_ar, *headings_ar] for w in lineage.nisbas(n)}),
        # In English, his English heading's, and his Arabic ones spelt as the corpus spells
        # them: al-Ḥusayn b. Saʿīd's English heading stops short of al-Ahwazi.
        "nisbas_en": sorted({w for n in [display_en or ""] for w in lineage.nisbas_en(n)}
                            | {transliterate.english_for(w, TRANSLITERATION)
                               for n in [display_ar, *headings_ar] for w in lineage.nisbas(n)}
                            - {""}),
        # Said by a record whose entry does not hold the words: kept, because a book did say
        # it, but out of the fields a search matches on. A title nobody's entry bears out
        # makes a man findable under a name that is not his.
        "kunyahs_reported_ar": kunyahs_said,
        "titles_reported": titles_said,
        "books": sorted({k.split(":")[0] for k in entry_keys}, key=lambda b: BOOK_ORDER.get(b, 99)),
        "entries": entries,
        "entry_count": len(entries),
        "verdicts": verdicts,
        "where_books_stand": where_books_stand,
        "reported_without_a_passage": reported_without_a_passage,
        "for_him": sorted(for_him),
        "against_him": sorted(against_him),
        "standing": standing,
        "standing_detail": standing_detail,
        "standing_rests_on": rests_on,
        "said_by": said_by,
        "life": life,
        "blurb": blurb.strip(),
        "blurb_ar": blurb_ar.strip(),
        "for_him_ar": for_him_ar,
        "against_him_ar": against_him_ar,
        # The books' own words only. A phase 1 agent reading al-Najashi wrote «Companion of
        # al-Sadiq» in English, and under a heading that says «what the books state» that is
        # two wrongs: it is our sentence, not al-Najashi's, and on the Arabic page it printed
        # in Latin. Where a book heads a man under a chapter — «أصحاب أبي عبد الله جعفر بن
        # محمد الصادق» — that chapter is the book speaking and it stays.
        "generations": [row for row in traced("generations")
                        if ARABIC_RANGE.search(str(row.get("value", "")))],
        "imam_ordinals": sorted(imams),
        "generation_notes": [{k: v for k, v in n.items() if k != "rejects"} for n in notes],
        "cities_or_tribes": traced("city_or_tribe"),
        "death_years": [r for r in traced("death_years") if not too_early(r.get("value"))],
        # Whom he takes from and who takes from him: the evidence a rijali argument about
        # his generation actually runs on, so the counts are kept whole even where the
        # lists shown are trimmed.
        # each name once, with the books that record the link, so the tab can show who says it
        "narrated_from": narrated_from,
        "narrated_to": narrated_to,
        "unsaid_from": unsaid_from,
        "unsaid_to": unsaid_to,
        "chain_from": chain_from,
        "chain_to": chain_to,
        "imams_from": imams_from,
        "imams_to": imams_to,
        # the counts the ledger shows are of men a book states he learned from or taught,
        # not of everyone who stands beside him in an index of chains
        "teacher_count": len(narrated_from),
        "student_count": len(narrated_to),
        "chain_only_count": len(chain_from) + len(chain_to),  # grown below by isnad_neighbours
        # The years his imamates cover, first to last — but never past his own death. The
        # ledger reads this as «Active, AH», and al-Kazim's imamate running to 183 had
        # Zurara, who died in 150, active for thirty-three years after it.
        "span_from": min((y[0] for y in spans), default=None),
        "span_to": (min(max((y[1] for y in spans), default=0), death_year)
                    if spans and death_year else max((y[1] for y in spans), default=None)),
        "sect_flags": traced("sect_flags"),
        "mention_count": len(keys) - len(entry_keys),
        "holds_entry": bool(entry_keys),
        # Always present, so a page asking a document for its kind never asks a map for a key
        # it lacks: SpEL throws on that rather than reading it as null.
        "kind": "narrator",
    }


# The settings and field types live beside the search mappings, in
# scripts/search/narrators_mapping.json, so that a test can build an index the way production
# does; NarratorNameLookupIntegrationTest reads the same file, and a drift between the two
# would otherwise show up only as a search that quietly stops finding people.
#
# What `arabic_names` folds is what a reader varies and the books do not settle. Measured on
# 686 lookups whose right answer the index itself gives — every name a man is filed under, put
# back as a query — the plain tokeniser answered a name typed as the books print it 89% of the
# time and a name copied from a printed chain, vowel marks and all, 0%: «أَحْمَدَ بْنِ عَبْدِ
# الْوَاحِدِ» tokenised to words no heading carries, and the search returned nothing at all.
# `arabic_normalization` strips those marks, folds the hamzas a reader leaves off, and settles
# «ة»/«ه» and «ى»/«ي». `ibn_forms` folds «ابن» into «بن»: the books write both, and at three
# letters «ابن» is below the fuzziness floor, so the two never met — 57% of those lookups found
# nobody. With both, every one of those classes answers at 90%.
with open(os.path.join(REPO, "scripts/search/narrators_mapping.json")) as _mapping_file:
    MAPPING = json.load(_mapping_file)


def roster_documents(like):
    """The fourteen, shaped like every other document so one page can render them all.

    The Imams hold no entry in any rijāl book, because no rijālī assesses the man he is
    assessing narrators for, yet theirs are the commonest names in the chains the site prints.
    A link needs somewhere to land, so they are indexed from the roster in `imams.py` with
    every field a narrator document has, emptied — no entries, no verdicts, no standing. The
    page then says what is true of them: the books do not grade them.
    """
    blank = {field: ([] if isinstance(value, list) else {} if isinstance(value, dict)
                     else "" if isinstance(value, str) else False if isinstance(value, bool)
                     else None)
             for field, value in like.items()}
    documents = []
    for imam in imams.ROSTER:
        names_ar = sorted({imam["name_ar"]} | {f for f in imam["exact"]})
        document_ = dict(blank)
        document_.update({
            "person_id": imam["id"],
            "display_ar": imam["name_ar"],
            "display_en": imam["name_en"],
            "slug": slugify(imam["name_en"]),
            "names_ar": names_ar,
            "names_en": [imam["name_en"]],
            "normalized_ar": sorted({normalize_arabic(n) for n in names_ar} - {""}),
            "normalized_en": sorted({normalize_english(imam["name_en"])} - {""}),
            "search_ar": names_ar,
            "kind": "imam",
            "holds_entry": True,
            "standing": "not_graded",
            "life": {"imams": [], "imams_ar": [], "city": None, "city_ar": None,
                     "died": imam["died"], "died_ar": arabic_digits(imam["died"])},
            # death_years holds years traced to a book's words; the roster's own year is
            # not one of those, so it stands in `life` alone.
            "entry_count": 0, "mention_count": 0, "teacher_count": 0, "student_count": 0,
            "chain_only_count": 0, "blurb": "", "blurb_ar": "",
        })
        documents.append(document_)
    return documents


def attach_served(doc, beside, by_id):
    """Put the corpus's own count on a man's isnād rows, and add the men no index names.

    Both halves of «In the same isnād» say the same weak thing — these two stood together
    in a chain — but they are counted two different ways, because the evidence differs.

    A row a rijālī index already prints takes the unordered count, singletons included:
    the order is the book's claim and not ours, and the index is the support a lone
    co-occurrence would otherwise lack. Before this read the directional, floored count,
    71 of the 11,207 such rows carried a number; 3,301 of them do now.

    A man no index names has nothing behind him but the chains, so the direction is read
    from them and a single co-occurrence is held back, that being exactly what one
    mis-resolved name produces.

    Returns (rows given a count, rows the corpus added).
    """
    shared = beside.get("beside") or {}
    ids = beside.get("ids") or {}
    marked = placed = 0
    # Read once, before anything is appended: a man a book already places stays where the
    # book put him rather than being printed a second time.
    every_list = tuple(relations_join.RELATION_FIELDS) + ("imams_from", "imams_to")
    already = {row.get("person_id") for field in every_list
               for row in (doc.get(field) or []) if row.get("person_id")}
    # A chain is printed from the compiler's end back to the Imam, so the man printed after
    # him is the man he took from. «after» is his teachers and «before» his students; read
    # the other way round, 5,642 rows on 1,034 pages had Ibn Abī ʿUmayr passing hadith *to*
    # Muʿāwiya b. ʿAmmār and Ḥammād b. ʿĪsā taking from al-Barqī, who outlived him by sixty
    # years.
    for field, side in (("chain_from", "after"), ("chain_to", "before")):
        counted = beside.get(side) or {}
        rows = list(doc.get(field) or [])
        for row in rows:
            narrations = shared.get(row.get("person_id"))
            if narrations:
                # A pairing both the books and the corpus hold. One row, saying so. The count
                # is of narrations, the ones listed under it, not of steps: a chain that holds
                # the pair twice is one narration.
                row["narration_ids"] = ids.get(row["person_id"]) or []
                row["narrations"] = len(row["narration_ids"]) or narrations
                marked += 1
        # A man a book's entry names this same way round ‒ al-Fihrist's «روى عنه الحسين بن سعيد»
        # under Ṣafwān ‒ is printed from the entry, not added again; but the entry's row is
        # where the chains' count belongs. Left off it, Ṣafwān's page credited al-Ḥusayn b. Saʿīd
        # with the five chains of his own books and not the 27 that print the pair.
        book_field = "narrated_from" if field == "chain_from" else "narrated_to"
        for row in doc.get(book_field) or []:
            pid = row.get("person_id")
            if pid and counted.get(pid) and not row.get("narration_ids"):
                row["narration_ids"] = ids.get(pid) or []
                row["narrations"] = len(row["narration_ids"]) or counted[pid]
                marked += 1
        for pid, narrations in sorted(counted.items(), key=lambda s: (-s[1], s[0])):
            man = by_id.get(pid)
            if pid in already or not man:
                continue
            rows.append({
                "name": man.get("display_en"), "name_ar": man.get("display_ar"),
                "display_en": man.get("display_en"),
                "display_ar": man.get("display_ar"),
                "person_id": pid, "slug": man.get("slug"),
                "books": [], "books_ar": [],
                "narrations": len(ids.get(pid) or []) or narrations,
                "narration_ids": ids.get(pid) or [],
                "kind": "chain", "stated": False, "unsaid": False,
            })
            placed += 1
        doc[field] = rows
    # The count under his name reads «N men stand with him in the chains», built from these
    # two lists. It is set when the document is built, before any of this, so it has to be
    # taken again or the headline undercounts what the page goes on to print.
    doc["chain_only_count"] = (len(doc.get("chain_from") or [])
                               + len(doc.get("chain_to") or []))
    return marked, placed


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="create the index and load it")
    parser.add_argument("--dry-run", action="store_true", help="build the documents only")
    parser.add_argument("--all", action="store_true", help="index people holding no entry too")
    parser.add_argument("--show", help="print one person's document")
    parser.add_argument("--dump", help="write the documents to this file, which is what the "
                                       "chain resolver reads; it must be rebuilt whenever "
                                       "people merge, or a link can point at a retired id")
    parser.add_argument("--recreate", action="store_true",
                        help="drop the index first: needed when a field changes shape, since "
                             "a mapping inferred once (narrated_from as text) rejects the new "
                             "shape (an object) for every document")
    parser.add_argument("--es-host", default="http://localhost:9200")
    parser.add_argument("--index", default=INDEX)
    parser.add_argument("--hadith-index", default="rewayaat_hadith",
                        help="the narrations whose chains are counted and whose isnād steps make "
                             "the teacher and student lists: a book on staging is in its own index")
    parser.add_argument("--previous-index", default=None,
                        help="the index being replaced (the served one, e.g. rewayaat_narrators): "
                             "any page it has that this build drops gets a redirect to the man "
                             "who now holds its entries, instead of a 404")
    args = parser.parse_args()

    global YEARS, HOLDERS, ENGLISH_HOLDERS, PREFIXES, ENGLISH_PREFIXES, TRANSLITERATION, COMMON_ISMS
    global HEADING_FIRST_WORDS, ENGLISH_FIRST_WORDS
    YEARS = imam_years()
    TRANSLITERATION = transliterate.load()
    with open(os.path.join(REPO, "scripts/data/narrators/city_or_tribe_clean.json")) as handle:
        CITY_CLEAN.update(json.load(handle))
    with open(os.path.join(REPO, "scripts/data/narrators/not_his_names.json")) as handle:
        for item in json.load(handle)["names"]:
            NOT_HIS[item["entry"]].add(normalize_arabic(item["name"]))
    print(f"{len(CITY_CLEAN):,} city or tribe values read into places, tribes and patrons")
    try:
        with open(os.path.join(REPO, "scripts/data/narrators/death_years.json")) as handle:
            DEATH_YEARS.update(json.load(handle)["years"])
    except (FileNotFoundError, KeyError):
        pass
    print(f"{len(DEATH_YEARS):,} death years their own passage contradicts, corrected by rule")
    print(f"{len(TRANSLITERATION):,} Arabic words the corpus prints in English, for the men "
          f"no book names in English")
    people = load(os.path.join(IDENTITY, "people.json"))
    # The identity store is rebuilt from extractions made before the severed «س» was mended at
    # the source, and each rebuild put «سليم بن قيأآلهتنا» back on the site; the mend is
    # applied here as well, so no build can serve it again whatever the files hold.
    from mend_narrator_text import mend_value
    mended = 0
    for position, person in enumerate(people):
        fixed, n = mend_value(person)
        if n:
            people[position] = fixed
            mended += n
    print(f"{mended:,} pieces of OpenITI damage mended in the identity store as it was read")
    source, headless = profiles(), not_entries(TMP)
    # al-Khoei's headings that the extraction ended at a bracket: «سعد (سعيد) بن هبة الله»
    # was filed as «سعد». Mended before the holders are counted, or the bare word goes on
    # counting as a name of his.
    cut_headings = khoei_headings.mend_profiles(source, text_of)
    khoei_relations.learn(text_of(profile).split(":")[0][:90] for key, profile in source.items()
                          if key.startswith("khoei:") and text_of(profile))
    carried = sum(khoei_headings.mend_person(person, cut_headings, source) for person in people)
    print(f"{len(cut_headings):,} of al-Khoei's headings cut at a bracket put back, "
          f"on {carried:,} entries")
    HOLDERS, ENGLISH_HOLDERS = Counter(), Counter()
    PREFIXES, ENGLISH_PREFIXES = Counter(), Counter()
    for person in people:
        if person.get("holds_entry") is False:
            continue
        forms = {normalize_arabic(i["value"]) for i in (person.get("primary_names") or [])
                 if i.get("value")}
        if person.get("primary_arabic_name"):
            forms.add(normalize_arabic(person["primary_arabic_name"]))
        for form in forms:
            HOLDERS[form] += 1
            if form.split():
                HEADING_FIRST_WORDS[form.split()[0]] += 1
            words = form.split()
            if len(words) >= 3:
                PREFIXES[" ".join(words[:3])] += 1
        if person.get("primary_english_name"):
            english = fold_english(person["primary_english_name"])
            ENGLISH_HOLDERS[english] += 1
            first = person["primary_english_name"].split()[0]
            if first.lower().startswith(("al-", "el-")):
                ENGLISH_FIRST_WORDS[transliterate._english_skeleton(first)] += 1
            if len(english.split()) >= 3:
                ENGLISH_PREFIXES[" ".join(english.split()[:3])] += 1
    isms = Counter()
    for person in people:
        if person.get("holds_entry") is False:
            continue
        found = lineage.lineage(person.get("primary_arabic_name") or "")
        if found:
            isms[found[0]] += 1
    COMMON_ISMS = {ism for ism, count in isms.items() if count >= COMMON_ISM_AT}
    UNNAMED.update(unnamed_subjects(TMP))
    # Which books the corpus holds printed entries of, so a grade attributed to a book never
    # extracted can say that rather than look like a gap in our reading of it. Māmaqānī has
    # profiles in the record — names and verdicts gathered from other books quoting him —
    # and not one printed entry of his own, which is exactly the distinction a reader needs.
    # «Holds the book» means the same thing here as everywhere else in the build — is_entry,
    # the rule that decides what becomes an entry at all — rather than any proxy for it.
    # Māmaqānī has 15,740 profiles in the record, gathered from books that quote him, and
    # not one entry of his own; Kitāb al-Ḍuʿafāʾ has 218 entries and not one profile flagged
    # printed. A proxy gets one of those two wrong whichever one you pick.
    BOOKS_WITH_TEXT.update(key.split(":", 1)[0] for key, profile in source.items()
                           if is_entry(key, profile, headless))
    learned = learn_transliterations(source)
    print(f"{learned:,} English name forms mapped to Arabic from the books' own headings")
    counts = Counter()
    documents = []
    for person in people:
        doc = document(person, source, headless)
        # A man who is one of the fourteen is not a narrator the books assess. The extraction
        # let a few through all the same — al-Ṭūsī lists ʿAlī, al-Ḥasan and al-Riḍā among the
        # companions he catalogues, and Khoei's index carries «علي بن أبي طالب» three separate
        # times — so the search answered a query with three cards for the first Imam and a
        # chain naming al-Riḍā in the book written about him landed on a three-entry stub.
        # They keep their documents, so no link 404s, and point at the roster page instead.
        # Their entries are not moved onto it: an entry headed «علي» may be any ʿAlī, and
        # publishing it under the Imam's name would be a worse error than not showing it.
        if NOT_A_MAN.match((doc.get("display_ar") or "").strip()):
            counts["a chapter heading, not a man — left out"] += 1
            continue
        meant = imam_meant(doc.get("entries"),
                           imams.identify(normalize_arabic(doc.get("display_ar") or "")))
        if meant:
            doc["moved_to"] = meant
            counts["one of the fourteen, moved to the roster page"] += 1
        counts["holds an entry" if doc["holds_entry"] else "no entry, left out"] += 1
        if doc["holds_entry"] or args.all:
            documents.append(doc)
            counts["entries shown"] += doc["entry_count"]
            counts["verdicts shown"] += len(doc["verdicts"])
            counts["verdicts traced to an entry"] += sum(1 for v in doc["verdicts"] if v["source_key"])
    # One man is one row. The relation lists are grouped by the name as each book spelled
    # him, so a man two books spell differently — «أحمد ابن أبي عبد الله» against «أحمد بن
    # أبي عبد الله», or Khoei's index read in English against the Arabic of the rest —
    # arrived as two rows each carrying one book. Regrouped by the man the name reaches,
    # which also puts his id on the row so the page can link it.
    counts["shortened headings another page shared, lengthened along his lineage"] = \
        tell_apart_shared_headings(documents)
    settled = relations_join.load_settled()
    if settled:
        print(f"  {len(settled):,} rows a judge settled, where no name reaches one man")
    counts["teacher and student rows joined to another naming the same man"] = \
        relations_join.join(documents, settled, registry_moves())
    print(f"  {KHOEI_TESTED['not in his entry, taken off']:,} rows al-Khoei's entry does not hold taken off")
    named, pointer_pages = points_elsewhere(documents)
    counts[f"of {pointer_pages} pages that are only a pointer, the ones now naming "
           "the man the book points at"] = named

    if documents and args.dump:
        with open(args.dump + ".part", "w") as handle:
            json.dump([{(k[1:] if k == "_resolver_headings_ar" else k): v
                        for k, v in doc.items() if not k.startswith("_join")}
                       for doc in documents], handle, ensure_ascii=False)
        os.replace(args.dump + ".part", args.dump)
        print(f"dumped {len(documents):,} people -> {args.dump}")
    # Everything below is the index's alone, after the dump the chain resolver reads, so none
    # of it can move a link: how often the served chains name each man, who is a later
    # scholar rather than a narrator, and which pages fold into the man they point at.
    try:
        chain_counts = served_chain_counts(args.es_host, args.hadith_index)
    except Exception as unreachable:  # noqa: BLE001 - the index is still worth building
        chain_counts = {}
        print(f"  could not count the served chains ({unreachable}); chain_count is 0",
              file=sys.stderr)
    retired = retired_in_chains(chain_counts)
    if retired:
        print(f"  WARNING: {retired:,} chain links name a merged person by the old id; their teachers "
              f"and pupils will be missing. Run restamp_chain_slugs.py --apply on "
              f"{args.hadith_index} first", file=sys.stderr)
    for doc in documents:
        doc["chain_count"] = chain_counts.get(doc.get("person_id"), 0)
    cited = cited_counts(documents)
    for doc in documents:
        if doc.get("person_id") in cited:
            doc["cited_count"] = cited[doc["person_id"]]
    counts["authorities the books cite by one name, counted"] = len(cited)
    added, stripped = known_as(documents)
    counts["names a scholar knows an authority by, added to him"] = added
    counts["an authority's name taken off another man's titles"] = stripped
    try:
        english_forms = served_english_forms(args.es_host, args.hadith_index)
    except Exception as unreachable:  # noqa: BLE001
        english_forms = {}
        print(f"  could not read the English chains ({unreachable})", file=sys.stderr)
    counts["names the translations print, added to the men they name"] = sum(
        add_translators_names(doc, english_forms.get(doc.get("person_id")) or {})
        for doc in documents)
    counts["words for a man («his father», «the biographee») taken off his names"] = sum(
        nameless_en.drop(doc) for doc in documents)
    taken, relational = names_only_his(documents)
    counts["one authority's own names taken off other men"] = taken
    counts["titles saying only whose teacher a man was, dropped"] = relational
    for doc in documents:
        if is_later_scholar(doc):
            doc["kind"] = "scholar"
            counts["later scholars, kept as pages but not as narrators"] += 1
    folded, pointing = fold_pointers(documents)
    counts[f"of {pointing} pages that only point at another man, folded into him"] = folded
    counts["pages naming a man they may be, where the books leave it open"] = \
        possibly_same(documents)
    redirects = merged_away(documents)
    by_id = {d["person_id"]: d for d in documents if d.get("person_id")}
    for doc in redirects:
        # His chains are restamped onto the man he joined (restamp_chain_slugs); count them
        # there already, so the ranking does not wait on the restamp.
        man = by_id.get(doc["moved_to"])
        if man is not None:
            man["chain_count"] = (man.get("chain_count") or 0) + chain_counts.get(doc["person_id"], 0)
    documents += redirects
    counts["ids merged into another man since the pages went public, now redirecting"] = \
        len(redirects)
    if args.previous_index:
        try:
            dropped = vanishing(args.es_host, args.previous_index, documents)
        except OSError as unreachable:
            dropped = []
            print(f"  could not read {args.previous_index} ({unreachable}); a page this build "
                  f"drops will 404", file=sys.stderr)
        for doc in dropped:
            man = by_id.get(doc["moved_to"])
            if man is not None:
                man["chain_count"] = (man.get("chain_count") or 0) + \
                    chain_counts.get(doc["person_id"], 0)
        documents += dropped
        counts[f"pages {args.previous_index} serves that this build drops, now redirecting"] = \
            len(dropped)
        try:
            carried = carry_old_headings(args.es_host, args.previous_index, documents)
        except Exception as unreachable:  # noqa: BLE001
            carried = 0
            print(f"  could not read {args.previous_index} ({unreachable})", file=sys.stderr)
        counts["headings of a page now redirecting, kept as names of the man it joined"] = carried

    if documents:
        roster = roster_documents(documents[0])
        for doc in roster:
            # Built from documents[0] as a template, they would join under that man's names.
            doc.pop("_join_ar", None)
            doc.pop("_resolver_headings_ar", None)
            doc.pop("_join_en", None)
        documents += roster
        counts["the fourteen, who hold no entry anywhere"] = len(roster)
        # Again, now that the fourteen are in the set. The pass above ran before them, so
        # its lookup held no Imam names: «أبي الحسن موسى» and «أبي جعفر (الثاني)» reached
        # nobody and stayed plain text while every human around them became a link. The
        # roster cannot simply be appended earlier — the dump above is what the chain
        # resolver reads, and it carries its own roster. join() regroups rather than
        # rewrites, so a second pass over rows it has already grouped changes nothing
        # except the names it could not read the first time.
        counts["rows joined to an Imam, once the roster was in the set"] = \
            relations_join.join(documents, settled)
        counts["teacher or student rows that were the man himself, dropped"] = \
            relations_join.SELF_ROWS["dropped"]
        counts["teacher or student rows that reached the man himself, unlinked"] = \
            relations_join.SELF_ROWS["unlinked"]
        # The Imams' own block is built from imams_from/imams_to, which relations_join does
        # not touch — those rows are settled by name against the roster long before it runs,
        # and they already carry imam_id. They only lack the slug, so a link had to go to
        # the bare id and take a 301. Stamped here, where the roster is finally in hand.
        roster_slugs = {d["person_id"]: d.get("slug") for d in roster}
        slugged = 0
        for doc in documents:
            for field in ("imams_from", "imams_to"):
                for link in doc.get(field) or []:
                    slug = roster_slugs.get(link.get("imam_id"))
                    if slug and not link.get("slug"):
                        link["slug"] = slug
                        slugged += 1
        counts["Imam rows given the roster slug, so the name can link"] = slugged

        # «In the same isnād» is built from the chain indexes the rijāl books print, which
        # are a summary of what their authors read rather than the chains this database
        # serves. For Aḥmad b. Idrīs the books give 66 names; the corpus puts him beside
        # 121 men, 108 of them unnamed by any index. Both are the same weak claim — these
        # men stood together in a chain, nobody called anyone a teacher — so they belong in
        # one list, with every row saying which it came from.
        try:
            seen_here, chain_steps = isnad_neighbours.build(args.es_host, args.hadith_index)
        except Exception as unreachable:  # noqa: BLE001 - any failure means book-only
            seen_here, chain_steps = {}, 0
            print(f"  could not read the served chains ({unreachable}); the isnād lists "
                  f"stay book-only", file=sys.stderr)
        by_id = {d["person_id"]: d for d in documents if d.get("person_id")}
        placed = marked = 0
        for doc in documents:
            beside = seen_here.get(doc.get("person_id"))
            if not beside:
                continue
            was_marked, was_placed = attach_served(doc, beside, by_id)
            marked += was_marked
            placed += was_placed
        counts["isnad rows the books also hold, now counted here too"] = marked
        counts["men the corpus puts beside him that no index names"] = placed
        # Short names placed by his company, dates, directions, the unchecked rows, and
        # the rows that are no man's name: relations_check.
        for label, n in relations_check.run(documents, seen_here).most_common():
            counts[label] = n
    # His distinct names, each once with one English rendering from the transliteration
    # table, and the reviewed names sorted out (distinct_names). The page shows these instead
    # of every printed form and fifty Latin spellings.
    review_path = os.path.join(REPO, "scripts/data/narrators/narrator_alias_review.json")
    reviewed = json.load(open(review_path))["narrators"] if os.path.exists(review_path) else {}
    # A review read on a page a reviewed merge has since retired is the merged man's, where his
    # own page was not reviewed: al-Sābāṭī's «إسحاق هذا» is still not a name on Isḥāq b. ʿAmmār's.
    for old, now in registry_moves().items():
        if old in reviewed and now not in reviewed:
            reviewed[now] = reviewed[old]
    # The madhhab each man's own entries give him, with the words that say it (madhhab.py).
    for doc in documents:
        doc["madhhab"] = madhhab.read(doc.get("entries"))
        doc["sect_flags"] = [m["sect"] for m in doc["madhhab"]]
        if doc["madhhab"]:
            counts["men whose entries give a madhhab, quoted"] += 1
    for doc in documents:
        doc["also_named"] = distinct_names.distinct(
            doc.get("names_ar") or [], doc.get("display_ar"), reviewed.get(doc.get("person_id")),
            lambda arabic: distinct_names.english(arabic, TRANSLITERATION))
    # «أبي جعفر» alone: the Imam a scholar names, quoted, or the book's own words (shared_imam_names).
    for label, n in khoei_relations.finish(documents).items():
        print(f"  al-Khoei-only pages: {n:,} {label}")
    for label, n in shared_imam_names.apply(documents, IMAM_NAMES, IMAM_NAMES_AR).items():
        counts[label] = n
    counts["Imams listed twice on a page, made one row"] = khoei_relations.imam_rows(documents)
    # The digitisation's slips cleared from the headings, last, so nothing above keys on the
    # corrected form (heading_fixes).
    # What another copy reads in al-Khoei's headings is found by a name search, and goes in here,
    # after the dump and the joins, so that it draws nobody's narrations onto the page.
    other_readings = {p["person_id"]: p["other_readings_ar"] for p in people
                      if p.get("other_readings_ar")}
    for doc in documents:
        if not doc.get("moved_to") and doc.get("person_id") in other_readings:
            doc["names_ar"] = list(dict.fromkeys(
                (doc.get("names_ar") or []) + other_readings[doc["person_id"]]))
    for label, n in heading_fixes.apply(documents, slugify).most_common():
        counts[label] = n
    # A few words for the <title> of men who share a name, from their entries (title_notes.py).
    # Last of all: it compares the headings as they will be served.
    for label, n in title_notes.apply(documents, TRANSLITERATION).most_common():
        counts[label] = n
    # After everything that reads a man's entries, so no grade, school or name is taken from a copy.
    counts.update(add_group_entries(documents, khoei_relations._data("kashshi_group_entries_2026-12-31.json")))
    counts.update(say_what_entries_are(documents, khoei_relations._data("kashshi_several_men_2027-01-01.json")))
    for label, n in counts.most_common():
        print(f"  {n:7d}  {label}")
    print(f"  «quoting» lists that lost books grading him the other way: "
          f"{sum(RELAYS_DROPPED.values())}")
    for label, n in IMAMS_SAID.most_common():
        print(f"  {n:>7}  Imams from our reading: {label}")
    for label, n in REREAD.most_common():
        print(f"  {n:>7}  {label}")
    for label, n in HANDED_ON.most_common():
        print(f"  {n:>7}  {label}")
    for label, n in IMAM_STATS.most_common():
        print(f"  {n:7d}  {label}")
    for label, n in ENGLISH_FIXES.most_common():
        print(f"  {n:7d}  English names {label} against their Arabic")

    # The join is done; its private keys are not part of a document.
    for doc in documents:
        doc.pop("_join_ar", None)
        doc.pop("_join_en", None)
        doc.pop("_resolver_headings_ar", None)

    if args.show:
        wanted = [d for d in documents if d["person_id"] == args.show]
        print(json.dumps(wanted[0] if wanted else {"not indexed": args.show},
                         ensure_ascii=False, indent=1)[:4000])
    if not args.live:
        return

    from elasticsearch import Elasticsearch, helpers
    es = Elasticsearch(args.es_host, request_timeout=120)
    if args.recreate and es.indices.exists(index=args.index):
        es.indices.delete(index=args.index)
        print(f"dropped {args.index}")
    if es.indices.exists(index=args.index):
        print(f"{args.index} exists; replacing its documents")
    else:
        es.indices.create(index=args.index, **MAPPING)
        print(f"created {args.index}")
    loaded, failed = helpers.bulk(
        es, ({"_index": args.index, "_id": d["person_id"], "_source": d} for d in documents),
        chunk_size=BATCH, raise_on_error=False)
    es.indices.refresh(index=args.index)
    print(f"loaded {loaded} narrators into {args.index}"
          + (f"; {len(failed)} failed" if failed else ""))
    if failed:
        print(json.dumps(failed[:2], ensure_ascii=False)[:800])


if __name__ == "__main__":
    main()
