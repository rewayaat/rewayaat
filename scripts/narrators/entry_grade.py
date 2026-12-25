#!/usr/bin/env python3
"""The grade an entry gives the man it is about, read from the entry's own words.

The first extraction marked many plain verdicts «not assessed» — al-Fihrist's «عبد الله بن
سنان، ثقة له كتاب» among them — and nothing read the passage again, so the page said nothing
where the book says «ثقة». The opposite fault stood beside it: «ضعيف بمحمد بن سنان» in the
appendix of Jāmiʿ al-Ruwāt weakens al-Ṭūsī's *route* to a man's book, and was printed as a
verdict on the man.

A verdict word counts only where it is said of him. What is not:
  * a route: «وطريقه إليه ضعيف», «ضعيف بفلان», «وإلى فلان ضعيف»;
  * his sources: «يروي عن الضعفاء», «أخبرنا جماعة من الثقات»;
  * another man: «أخوه فلان ثقة», «ولعله ابن هارون الثقة الآتي»;
  * a negation or a doubt: «لم تثبت وثاقته», «غير ثقة».
A plural or a dual counts only in the forms that take him in: «من ثقات أصحابنا», «كان من
أصحابنا الثقات», «هو وأبوه ثقتان», «وكلهم ثقات».

Where the two sides both stand, or the words are there and none of these forms settles whose
they are, read() says so («unsure») and the caller prints nothing: those entries are read by
hand into scripts/data/narrators/grade_readings.json, as al-Kashshī's reports and all of
al-Khoei's are: he quotes every side, and a rule misread about one entry of his in twenty.
"""
import json
import os
import re

from narrator_schema import normalize_arabic

_L = "\u0621-\u064a"
_B, _E = f"(?<![{_L}])", f"(?![{_L}])"


def _w(body):
    return re.compile(f"{_B}(?:{body}){_E}")


#: How far into an entry the book is still describing the man, before chains and reports.
OPENING = {"ardabili": 260, "khoei": 420, "kashshi": 0}
DEFAULT_OPENING = 420

NOT_HIS = [re.compile(p) for p in (
    # a title, not a verdict: «الشيخ ثقة الدين», «ثقة الإسلام»
    f"{_B}ثقه\\s(?:الدين|الاسلام){_E}",
    # the chain of a report about him: «في كش بسند ضعيف», «كلها ضعيف السند» (Usāma b. Zayd)
    f"{_B}(?:و|ب)?(?:سند|طريق|اسناد)\\sضعيف{_E}", f"{_B}ضعيف\\s(?:السند|الطريق|الاسناد){_E}",
    # his creed, which the madhhab row carries, and not his narrating
    f"{_B}(?:ضعيف|ضعيفا)\\sفي\\sمذهبه{_E}",
    # another narrator, met in a sentence about this one: «والبلوي رجل ضعيف»
    f"{_B}و[{_L}]+\\sرجل\\s(?:ضعيف|ثقه){_E}",
    # a condition, or a copy's variant: «فإن كان ثقة فالحديث صحيح», «وفي بعض النسخ ثقة»
    f"{_B}(?:ان|فان|وان|لو|اذا)\\sكان\\s[^.،]{{0,25}}?(?:ثقه|ضعيف|فضعيف|صحيح){_E}",
    f"{_B}بعض\\sالنسخ\\s(?:ثقه|ضعيف){_E}",
    # routes to his book
    f"{_B}(?:و|ف)?(?:طريق|طريقه|طريقهما|طريقهم|الطريق|السند|سنده|سندها|اسناده)\\s[^.،]{{0,60}}?(?:ضعيف|صحيح|مجهول|موثق){_E}(?:\\s*ب[{_L}]+)?",
    f"{_B}ضعيف\\s*،?\\s*ب(?!ل)[{_L}]{{3,}}",
    f"{_B}(?:و)?(?:الي|اليه)\\s[^.،]{{0,60}}?(?:ضعيف|صحيح|موثق){_E}",
    # whom he narrates from, or who reports his book
    f"{_B}(?:و|ف)?(?:يروي|روي|يحدث|الروايه|اكثر)\\s*(?:كثيرا\\s*)?عن\\s*(?:ال)?(?:ضعفاء|ضعيف|ثقات|ثقه|المجاهيل){_E}",
    f"{_B}عن\\s*(?:ال)?(?:ضعفاء|ضعيف|ثقات|مجاهيل){_E}",
    f"{_B}(?:جماعه|عده|غير واحد|رجال|جمع)\\s*(?:من\\s*)?(?:ال)?ثقات{_E}",
    f"{_B}(?:رواه|رواها|عنه|بروايه|روايه)\\s*(?:ال)?ثقات{_E}",
)]
NEGATED = _w(r"(?:لم|لا|غير|ليس|بلا|دون|عدم|ولم|ولا|وليس|وغير)\s(?:[%s]+\s){0,3}(?:ب|بال|ال|و)?(?:ثقه|ثقته|ثبت|وثاقته|وثاقه|توثيقه|توثيق|يوثق|يوثقه|موثق|ضعفه|تضعيفه|ضعيف)" % _L)
PLURAL_HIS = _w(r"من\s(?:اجل|اجلاء|اعيان|وجوه|خيار|فقهاء)?\s?ثقات(?:نا|\sاصحابنا|\sالاماميه|\sالشيعه|\sالطايفه|\sالصادق|\sالكاظم)?|"
                r"(?:من\s)?اصحابنا(?:\sالكوفيين|\sالقميين|\sالبغداديين)?\sالثقات|"
                r"(?:هذه|هذا)\s(?:الطايفه|الطائفه)\s(?:و[%s]+\s){0,2}وثقاتها|"
                r"(?:و)?(?:كلهم|جميعهم|كانوا جميعهم)\sثقات|(?:و)?(?:هما|كانا|كلاهما)\sثقتان|(?:و)?كانا\sثقتين|"
                r"(?:و)?هو\sوا(?:بوه|خوه)\sثقت(?:ان|ين)|كان\sهو\sوابوه\sثقتين" % _L)
#: a grade a Sunnī critic gave, which al-Ardabīlī or al-Khoei only reports: it is not the
#: book's own grade of the man, so it is not printed as one
SUNNI_CRITIC = _w(r"ابن\sحجر|(?:ال)?تقريب|تقريبه|الذهبي|ابن\sمعين|ابن\sنمير|النسايي|الدارقطني|في\sالعامه|عند\sالعامه|عند\sالعامله|قب")
#: a relative named as the subject just before the word: «واخوه علي ثقه» — his, not the man's
RELATIVE = re.compile(f"{_B}(?:و)?(?:اخوه|اخواه|ابوه|ابنه|ابناه|جده|عمه|خاله|بنوه|اخوته|ابن اخيه|ابن عمه|والده|ولده){_E}"
                      f"(?:\\s[{_L}]+){{0,6}}\\s*$")
RELATIVE_DUAL = re.compile(f"{_B}(?:و)?(?:اخوه|ابوه|ابنه)(?:\\s[{_L}]+){{0,4}}\\s*$")
THIQA = _w(r"(?:و|ف)?(?:ثقه|وثقه|وثقوه|ثقتهم|وثقتهم|صحيح الحديث|صحيح الروايه|مسكون الي روايته)")
DAIF = _w(r"(?:و|ف)?(?:ضعيف|ضعيفا|ضعفه|ضعفوه|ضعف جدا)")
VERY = _w(r"ضعيف(?:ا)?\sجدا")
LIAR = _w(r"(?:و|ف)?(?:كذاب|كذابا|وضاع|وضاعا|يضع الحديث|يضع الاحاديث)")
ANY = _w(r"(?:و|ف|ال|وال|بال)?(?:ثقه|ثقات|ثقاتها|ثقتان|ثقتين|وثقه|توثيقه|وثاقته|ضعيف|ضعيفا|ضعفه|ضعفوه|كذاب|وضاع)")
#: al-Khoei's own conclusion, wherever in the entry it stands
KHOEI_FOR = _w(r"(?:و|ف)?(?:هو\s)?يكفي\sفي\s(?:توثيقه|وثاقته|اثبات وثاقته)|فالرجل\sثقه|فهو\sثقه|"
               r"(?:الظاهر|الصحيح|المتحصل)\s(?:ان|انه)\s?(?:الرجل\s)?ثقه|"
               r"ثقه\s?،?\s?لانه\sمن\sمشايخ\sالنجاشي")
KHOEI_OPEN = _w(r"لم\s(?:تثبت|يثبت)\s(?:وثاقته|توثيقه|وثاقه الرجل)|مجهول الحال|لا\sيمكن\sالحكم\sبوثاقته|"
                r"فالرجل\s(?:مجهول|ضعيف|لم)|فهو\s(?:مجهول|ضعيف)|لا\sيعتمد\sعلي")
KHOEI_QUOTES = re.compile(f"{_B}(?:و)?(?:قال|عده|ذكره|وثقه)\\s(?:النجاشي|الشيخ|البرقي)")


def body_of(text):
    return " ".join(normalize_arabic(text or "").split())


def _hits(pattern, body):
    out = []
    for m in pattern.finditer(body):
        before = body[max(0, m.start() - 70):m.start()]
        clause = re.split(r"[.،؛:()\[\]]", before)[-1]
        if RELATIVE.search(clause):
            continue
        out.append(m)
    return out


def read(text, book):
    """('thiqa'|'daif'|'very_weak'|'kadhdhab'|None, how) for the entry's man.

    how is 'read' (a form that is said of him), 'unsure' (verdict words stand that no form
    here settles, or both sides do) or 'silent' (no verdict word stands at all)."""
    whole = body_of(text)
    if not ANY.search(whole) and not THIQA.search(whole) and not KHOEI_FOR.search(whole):
        return None, "silent"
    if book == "khoei":
        for_him, open_ = KHOEI_FOR.search(whole), KHOEI_OPEN.search(whole)
        if for_him and not open_:
            return "thiqa", "read"
        if open_:
            return None, "unsure"
    body = whole[:OPENING.get(book, DEFAULT_OPENING)]
    if book == "khoei" and not KHOEI_QUOTES.search(body):
        return None, "unsure"
    for pattern in NOT_HIS:
        body = pattern.sub(" ، ", body)
    if SUNNI_CRITIC.search(body):
        return None, "unsure"
    negated = bool(NEGATED.search(body))
    plural = PLURAL_HIS.search(body)
    for_him = bool(_hits(THIQA, body)) or bool(plural)
    liar, weak = _hits(LIAR, body), _hits(DAIF, body)
    if negated or (for_him and (liar or weak)):
        return None, "unsure"
    if for_him:
        return "thiqa", "read"
    if liar:
        return "kadhdhab", "read"
    if weak:
        return ("very_weak" if VERY.search(body) else "daif"), "read"
    return None, "unsure"


BY_HAND = {"kashshi", "khoei"}


def _readings():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "narrators",
                        "grade_readings.json")
    with open(path) as handle:
        return {r["source_key"]: r["grade"] for r in json.load(handle)["readings"]}


READINGS = _readings()


def own_grade(key, text):
    """The grade to print for an entry no extraction graded, or None."""
    if key in READINGS:
        return READINGS[key]
    book = key.split(":")[0]
    return None if book in BY_HAND else read(text, book)[0]


#: How far past a rijālī's name al-Khoei or al-Ardabīlī is still quoting him.
QUOTE_REACH = 420
_SAYS = {"for": _w(r"(?:و|ف|ال|وال)?(?:ثقه|ثقات|ثقتان|ثقتين|وثقه|وثقوه|ثقتهم|وثقتهم|اوثق|موثق|ثبت|مامون|"
                   r"صحيح\s(?:الحديث|الروايه)|توثيقه?|وثاقته|لا\sيطعن\sعليه)|اجمعت\sالعصابه|(?<!ال)صدوق"),
         "against": _w(r"(?:و|ف|ال|وال)?(?:ضعيف|ضعيفا|ضعفه|ضعفوه|كذاب|كذابا|يكذب|وضاع|مضطرب|غال|متهم|مطعون|"
                       r"غمز|ملعون|لا\sيعبا|لا\sيلتفت|مختلط|مخلط|فاسد|منكر|مناكير|يضع)|يعرف\sوينكر|طعن")}


def quotes_verdict(text, name, others, leaning):
    """Whether a compiler's entry quotes this rijālī *grading* the man, and not merely naming
    him. al-Khoei opens every entry with «قال النجاشي», so Abān b. ʿUthmān's «ثقة» was printed
    «quoting Rijāl al-Najāshī», who grades him nowhere: al-Khoei rests it on the consensus
    al-Kashshī reports."""
    body, name = body_of(text), body_of(name)
    stops = [body_of(o) for o in others if body_of(o) not in name and name not in body_of(o)]
    stops += ["قال العلامه", "وقال ابن داود", "قال الوحيد"]
    for found in re.finditer(_B + "(?:و|ب|ل|ك)?" + re.escape(name) + _E, body):
        after = body[found.end():found.end() + QUOTE_REACH]
        cut = min([after.find(s) for s in stops if s in after] + [len(after)])
        own = re.search(_B + "اقول" + _E, after)
        cut = min(cut, own.start() if own else cut)
        if _SAYS[leaning].search(after[:cut]) or \
                re.search(_B + "(?:وثقه|ضعفه|توثيق|تضعيف)\\s*$", body[:found.start()]):
            return True
        # The verdict first and the authority after it: «ثقة، روى عن…، ذكره النجاشي»,
        # «ثقة، رجال الشيخ (22)».
        before = body[max(0, found.start() - 150):found.start()]
        cited = name == body_of("رجال الشيخ") or re.search("(?:ذكره|قاله|وثقه)\\s*$", before)
        if cited and _SAYS[leaning].search(before) and "مشايخ" not in before[-12:]:
            return True
    return False
