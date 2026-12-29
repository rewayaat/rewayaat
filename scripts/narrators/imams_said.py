#!/usr/bin/env python3
"""Which Imams an entry's own words put a man with, where no book files him under one.

al-Ṭūsī and al-Barqī say it with a chapter. For 1,914 people no chapter does, and the page had
only the first reading of the entry to go on. That reading was right for most of them, and for the
rest it took an Imam from a chain that goes through someone else («روى أبوه عن أبي عبد الله»,
«روى عن رجل عن أبي عبد الله»), from a story, or from nothing at all.

So the reading may propose an Imam, and he is kept only when the entry says one of:

  listed    «من أصحاب …», or al-Ardabīlī's letters for the chapters of al-Ṭūsī, «[ضا]»
  narrated  «روى عن …» with the Imam among the people he narrated from himself, or «عنه عن …»
  with      servant, client, agent, wrote to, met, was killed with …, said of him as it opens

A kunya two Imams share, «أبي جعفر» or «أبي الحسن» alone, supports neither unless the entries say
which of them is meant: the book has not said, so the page does not say it for the book.
"""

import re

from narrator_schema import imam_generations

# al-Ardabīlī's letters, as his introduction gives them.
SIGLA = {"ل": 0, "ى": 1, "ي": 1, "ن": 2, "سين": 3, "ين": 4, "قر": 5, "ق": 6, "ظم": 7, "م": 7,
         "ضا": 8, "ج": 9, "دى": 10, "دي": 10, "رى": 11, "ري": 11, "كر": 11}

_BLESSED = r"(?=[^.؛]{0,110}?(?:علي?هم?ا? ?ال?سلام|عليه|\(ع|صلوات|\bع\b))"
_IMAM = {
    0: r"(?:رسول الله|النبي)",
    1: r"(?:أمير المؤمنين|علي بن أبي طالب|علي(?= ?\(?(?:عليه|ع\))))",
    2: r"(?:الحسن بن علي(?! بن)|الحسن(?= ?\(?(?:عليه|ع\))))",
    3: r"(?:الحسين بن علي(?! بن)|أبي عبد الله الحسين|الحسين(?= ?\(?(?:عليه|ع\))))",
    4: r"(?:علي بن الحسين|السجاد|زين العابدين)" + _BLESSED,
    5: r"(?:أبي جعفر(?! الثاني)|الباقر|محمد بن علي)" + _BLESSED,
    6: r"(?:أبي عبد الله(?! الحسين)|الصادق|جعفر بن محمد|جعفر(?=،? عن (?:أبيه|آبائه)))" + _BLESSED,
    7: r"(?:أبي الحسن(?! (?:الرضا|الثالث|الثاني|الأخير|علي\b|العسكري))|الكاظم|موسى|أبي إبراهيم|العبد الصالح)" + _BLESSED,
    8: r"(?:أبي الحسن(?! (?:موسى|الأول|الثالث|العسكري|الأخير|علي بن محمد))|الرضا|علي بن موسى)" + _BLESSED,
    9: r"(?:أبي جعفر(?! (?:الأول|الباقر))|الجواد|محمد بن علي)" + _BLESSED,
    10: r"(?:أبي الحسن(?! (?:موسى|الأول|الثاني|الرضا))|الهادي|علي بن محمد|العسكري)" + _BLESSED,
    11: r"(?:أبي محمد|العسكري|الحسن بن علي)" + _BLESSED,
    12: r"(?:صاحب الزمان|صاحب ال[أا]مر|الحجة|القائم|المهدي|الناحية المقدسة)",
}
_TITLE = r"(?:(?:الإمام|الامام|سيدنا|مولانا|سيدي|مولاي|مولانا الإمام) )?"
# What follows «روى عن», as far as it is a list of the people he narrated from himself: «عن أبي
# عبد الله، وأبي الحسن» is one, and a second «عن» without a waw begins the chain behind the first.
_NARRATED = re.compile(r"(?<!\w)و?(?:(?:فقد )?(?:روى|روت|يروي|روي|رواية|روايته|الرواية|رواياته|يرويها|يرويه"
                       r"|أسند) (?:أيضا |في جميع ذلك |معجزة |دعاء |مكاتبة |توقيعا )?عن|له (?:نسخة|كتاب|مسائل|رواية) عن|عنه،? عن|عنها،? عن|سمع|سأل) (?=(.{3,260}))")
_ENDS = re.compile(r"(?<!و)(?<!\w)عن |وروى|وروي|وعنه |[.؛:]|\bفي \(|\bفي \[")
# What he was to the Imam, said of him where the entry opens; further in, the words are as often a
# story's or another man's.
_WITH = (r"(?:خادم|مولى|مواليا|وكيل|وكلاء|صاحب|بواب|شاعر|كاتب|غلام|رسول|خواص|حواري|لقي|لقى|صحب|أدرك|خدم"
         r"|رأى|كتب إلى|دخل على|وفد على|[إا]تصال ب|بين يدي|قتل مع|استشهد مع|مع|وصية|بدن|عتقاء|خال|عم|ابن عم"
         r"|أخو|أم|بنت|زوج|زوجة)")
OPENING = 130
# He tells it himself: «عن يحيى بن بشار، قال: دخلت على الرضا».
_TOLD = r"قال:? (?:دخلت على|كنت مع|كنت عند|أتيت|كتبت إلى|سألت|سمعت|رأيت|قلت ل)"


def _patterns(k):
    imam = _TITLE + _IMAM[k]
    return (re.compile(r"(?:^|(?<!\w)و(?:عن )?|، ?)" + imam),
            re.compile(r"(?<!\w)" + _WITH + r" ?" + imam),
            re.compile(_TOLD + r" ?" + imam))


_COMPILED = {k: _patterns(k) for k in _IMAM}
_SHARED = re.compile(r"(?:أبي جعفر|أبي الحسن)(?! (?:الأول|الثاني|الثالث|الأخير|الماضي|موسى|الرضا|الباقر"
                     r"|محمد|علي(?!ه)|العسكري|الكاظم|الجواد))")
_WHICH = {5: "الباقر|محمد بن علي بن الحسين|أبي جعفر الأول", 9: "الجواد|أبي جعفر الثاني",
          7: "موسى بن جعفر|الكاظم|أبي الحسن موسى|أبي الحسن الأول|أبي إبراهيم|العبد الصالح",
          8: "الرضا|أبي الحسن الثاني", 10: "أبي الحسن الثالث|الهادي|العسكري|علي بن محمد"}
_COMPANIONS = re.compile(r"(?:من|في|عداد|جملة|بعض) أصحاب[^،.؛]{0,60}")
_BRACKET = re.compile(r"[(\[]([^)\]]{1,40})(?:[)\]]|$)")


def said(entries, proposed):
    """{ordinal: {"how", "book", "words"}} for the proposed Imams the entries' words bear out."""
    out = {}
    for entry in entries:
        book = str(entry.get("source_key") or "").split(":")[0]
        text = re.sub(r"\s+", " ", re.sub(r"[ً-ْـ]", "", entry.get("text_ar") or "")).strip()
        text = re.sub(r"(?<!\w)أبا (?=الحسن|جعفر|عبد الله|محمد|إبراهيم)", "أبي ", text)

        def keep(k, how, words):
            rank = ("listed", "narrated", "with")
            if k in proposed and (k not in out or rank.index(how) < rank.index(out[k]["how"])):
                out[k] = {"how": how, "book": book, "words": words}

        for m in _COMPANIONS.finditer(text):
            for k in imam_generations(m.group(0)):
                keep(k, "listed", m.group(0))
        if book == "ardabili":
            for m in _BRACKET.finditer(text):
                letters = [w for w in re.split(r"[\s.،]+", m.group(1)) if w]
                for w in letters:
                    if w in SIGLA:
                        keep(SIGLA[w], "listed", m.group(0))
        words = re.split(r"[:،.]", text)[0].split()
        name = " ".join(words[:3] if len(words) > 2 and words[1] == "بن" else words[:2]).strip(" :،.")
        name = re.sub("^أبو ", "أبي ", name)     # after «عن» his kunya is written so
        # his name in a chain, with the Imam next after it: «عن عبيد بن عبد الرحمان، عن أبي إبراهيم»
        his = re.compile(r"(?<!\w)عن " + re.escape(name) + r"(?:(?!(?<!\w)عن )[^.؛]){0,45}? عن (?=(.{3,260}))")
        for m in [*_NARRATED.finditer(text), *(his.finditer(text) if name else ())]:
            # blessings stand after the list, so the list is cut and the blessing still seen
            stop = _ENDS.search(m.group(1))
            end = stop.start() if stop else len(m.group(1))
            for k in proposed:
                hit = _COMPILED[k][0].search(m.group(1)) if k in _COMPILED else None
                if hit and hit.start() < end:
                    keep(k, "narrated", (m.group(0) + m.group(1))[:120])
        for k in proposed:
            if k not in _COMPILED:
                continue
            m = _COMPILED[k][1].search(text)
            if m and m.start() < OPENING and not re.search(r"(?<!\w)عن ", text[:m.start()]):
                keep(k, "with", text[max(0, m.start() - 40):m.end() + 40])
            for m in _COMPILED[k][2].finditer(text):
                if name and name in text[max(0, m.start() - 45):m.start()]:
                    keep(k, "with", text[max(0, m.start() - 40):m.end() + 40])
    whole = " ".join(e.get("text_ar") or "" for e in entries)
    return {k: v for k, v in out.items()
            if v["how"] == "listed" or k not in _WHICH or not _SHARED.search(v["words"])
            or re.search(_WHICH[k], whole)}


# al-Khoei files a man under an Imam in one of three plain forms, and no reading proposed it for
# 199 of the men known from him alone: his entry opens with it («زيد مولى هبيرة: الفزاري: من
# أصحاب الصادق عليه السلام»), he cites the list and number («… رجال الشيخ (17)»), or he says who
# counted him («عده البرقي من أصحاب الكاظم»). Elsewhere in an entry «من أصحاب» is as often said of
# somebody he compares him with, and is not read.
_HEADS = r"^[^:]{2,90}:"
_ANOTHER = re.compile(r'رو[ىي]|قال|(?<!\w)عن |ترجمة|"|والد|أخو|أخي|ابنه|أبوه|غير |أن |إن ')
_OPENS = re.compile(_HEADS + r'(?P<mid>[^".]{0,110}?)(?<!\w)(?P<say>من أصحاب [^،.؛:]{3,60})')
_CITED = re.compile(_HEADS + r'(?P<mid>[^".]{0,130}?)(?<!\w)(?P<say>من أصحاب [^،.؛:]{3,60})،? '
                    r"(?:رجال الشيخ \(|ذكره البرقي)")
_COUNTED = re.compile(r"(?<!\w)و?(?:عده|ذكره) (?:البرقي|الشيخ|الشيخ والبرقي|البرقي والشيخ)(?: \(\d+\))?"
                      r"(?: أيضا)?(?: في رجاله)?(?: \(\d+\))?(?: أيضا| تارة)? ?"
                      r"(?P<say>من أصحاب [^،.؛:]{3,60})")


_AGAIN = re.compile(r"^[^.]{0,25}?(?<!\w)و ?\(?(?:أخرى|ثانيا|ثالثة|من|في)\)?[^.\"]{0,40}?"
                    r"(?P<say>(?<!\w)أصحاب [^،.؛:]{3,60})")


def filed_by_khoei(text):
    """{ordinal: his words} for the Imams al-Khoei's own statement puts this man with."""
    text = re.sub(r"\s+", " ", re.sub(r"[ً-ْـ]", "", text or "")).strip()
    out = {}

    def take(words, after=""):
        # «(تارة) من أصحاب علي … و (أخرى) … في أصحاب الحسين»: his second listing of the same man
        more = _AGAIN.search(re.split(r'["؛]|\. ', after)[0])
        if more:
            take(more.group("say"), after[more.end():])
        for k in imam_generations(re.sub(r"(?<!\w)ابن(?= الحسين| علي| محمد| جعفر| موسى)", "بن", words)):
            out.setdefault(k, words)

    m = _OPENS.search(text)
    if m and not _ANOTHER.search(m.group("mid")):
        take(m.group("say"), text[m.end():m.end() + 160])
    m = _CITED.search(text)
    if m and "أقول" not in m.group("mid") and not re.search(r"ترجمة|عمن", m.group("mid")):
        take(m.group("say"), text[m.end():m.end() + 160])
    for m in _COUNTED.finditer(text[:400]):
        if "ترجمة" not in text[max(0, m.start() - 60):m.start()]:
            take(m.group("say"), text[m.end():m.end() + 160])
    return out
