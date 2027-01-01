"""Whom al-Khoei says a man narrated from and who narrated from him, read off his own sentence.

His entries state it in one form: «روى عن X، وY، وروى عنه Z.» The first extraction never read
it — not one of his 15,650 printed entries carries a teacher or a student — and the pages
showed only what his index of chains gives, which left 1,035 of the men known from him alone
with no teacher though he names one.

Only the sentence itself is read, at the head of the entry or of a sentence, and only up to
where his list stops: after the first name each further name opens with «و», so «روى عن خالد
القلانسي، عن أبي عبد الله» gives Khālid and not the Imam. Left out are:

* what follows his «أقول», which discusses the entry and may speak of another man;
* a name he sets against another reading («بدل فلان»), where the copies differ on who it was;
* people he does not name («رجل», «بعض أصحابنا», «من حدثه») and bare kin («أبيه»).
"""
import json
import re
from pathlib import Path

import imams

DATA = Path(__file__).resolve().parent.parent / "data" / "narrators"
_MARKS = re.compile(r"[ً-ْٰ]")
#: «روت عن … وروت عنها» of a woman; «روى معجزة عن», «روى مكاتبة عن» say it as well.
SAID = re.compile(r"(?:^[^:]{2,80}:(?:[^:.]{0,80}:)?|[.،:])\s*(?:و|فقد\s+|وقد\s+)?رو[ىيت]"
                  r"(?:\s+(?:معجزة|دعاء|مكاتبة|توقيعا|بالإجازة))?\s+(عنها?|عن)\s+(?!أنه|ان\b)")
#: «وروى أحمد بن محمد، عن سلمة، عنه»: the pupil is whoever stands next to «عنه».
SAID_BEFORE = re.compile(r"(?:^|[.،:])\s*و?رو[ىيت]\s+(?!عن)([^.:\"]{3,140}?)،?\s+عنها?\s*(?=[.،]|$)")
_ROUTE = re.compile(r"السلام|رضي الله|رحمه|غيره|\bعمن\b|\bممن\b|حدثه|ذكره|بسنده|ب[اإ]سناده|بطريق|أيضا|بعينها|\bهذه\b|\bأنه\b|\bقال\b|\bقد\b|\bعنه\b|رواي|\bفي\b")
_NO_CHAIN = re.compile(r"\s(?:مرسلا|مرفوعا|مقطوعا|بواسطة|بالواسطة)(?!\S)")
#: Slips of the print, each read against the rest of the entry.
_SLIPS = (("هاشم بن بريد: روى الشيخ عن علي", "هاشم بن بريد: روى عن علي"),
          ("فقد روى عن أبي. جعفر", "فقد روى عن أبي جعفر"), ("الحسين بن ثوير، بن أبي فاختة", "الحسين بن ثوير بن أبي فاختة"))
UNNAMED = re.compile(r"^(?:رجل|رجال|بعض|عدة|الجميع$|جماعة|غير|من\s|عمن|ممن|شيخ\s+من|شيخه|جمع|أحد|واحد|كثير(?! بن)|آخر|غلام|"
                     r"مولى\s+له|امرأة|رسول|النبي|أصحاب|جماعات|جميع|هذا|ذلك|ما\s|(?:ها|هم|هما|كتاب|مشايخ|خلق|سائر|فلان|فضلاء|علماء|أكثر|جملة|تلامذ\S*|أثنى|مترضيا|سورة|بعنوان|تأتي|أنه|الرجلين|على|كل|الثقة|سجستان|احدة|رى|الرحمان)(?:\s|$))")
#: Words opening with a wāw that is their own; any other is «and».
_WAW = re.compile(r"^و(?:هب|هيب|هبان|كيل|كيله|اسط|لاء|اصل|ائل|رد|ردان|كيع|ضاح|راق|اقد|ليد|الد|الده|لاد|ابصة|زير|شيكة|لد|رقاء|رقة|ثاب|داعة|حشي|آله)$")
#: «ابنه محمد» names him and is kept as printed; «أبيه» alone does not.
KIN = re.compile(r"^(?:(?:ابن (?:أخي|أخت|عم)|ابن|أخي|عم|أم|أبي|خال|جد|زوج)ها|ابن عم ل.*|أبيه|أبوه|أخيه|أخوه|عمه|جده|خاله|أمه|جدته|عمته|ابنه|ابنته|ابن أخيه|ابن أخته|ابن عمه|"
                 r"أبويه|آبائه|زوجته|مولاه|أخته|ابناه|بنوه|ولده|سبطه|حفيده|ابن ابنه|والده|أبي|جدي)$")
KIN_SAID = {"أبيه": ("أبوه", "His father"), "جده": ("جده", "His grandfather"), "عمه": ("عمه", "His uncle"),
            "أخيه": ("أخوه", "His brother"), "خاله": ("خاله", "His maternal uncle"), "ابنه": ("ابنه", "His son"),
            "أبيها": ("أبوها", "Her father"), "عمها": ("عمها", "Her uncle"), "ابنها": ("ابنها", "Her son")}
#: Another man's father, brother or uncle, said by the man himself: «عن أبيه» after «أحمد» is «والد أحمد».
KIN_OF = {"أبيه": "والد", "أخيه": "أخو", "عمه": "عم", "جده": "جد", "خاله": "خال"}
KIN_SAID.update({his: (his, en) for his, en in list(KIN_SAID.values())})
#: A word that ends a list. Whole words only: «عنبسة», «فيض», «عدي» and «قدامة» are men, not «عن», «في», «عد» and «قد».
STOPS = re.compile(r"^(?:(?:رو[ىيت]|في|عن|قال|ذكر|كان|لم|لا|قد|كذا|كتاب|باب|الحديث|الجزء|له|لهم|عد|تقدم|يأتي|حدث|أجاز|"
                   r"أخرى|صرح|رأى|توفي|مات|الكافي|التهذيب|الاستبصار|الفقيه|الوافي|الوسائل|"
                   r"كذلك|أيضا|بعد|تارة|إلى)(?:ه|ها|هم|هما|نا|ا|وا|ت|ته)?|هو|هي|من|منه|منها|منهم|غيره|غيرهم|غيرهما)(?![ء-ي])")


def _flat(text):
    return " ".join(_MARKS.sub("", text or "").split())


def _through(pupil, above):
    """Who heard him in «أحمد، عن أبيه» or «أحمد، عن عدة من أصحابه»: the one named last."""
    above = re.split(r"،?\sعن\s", above)[-1].strip()
    if above in KIN_OF:
        return pupil if pupil in KIN_SAID or not pupil else KIN_OF[above] + " " + re.sub(r"^أبو ", "أبي ", pupil)
    return above


def _listed(rest, side="", index=False):
    """The names in a list that has just opened, as far as it runs.

    In his index of a name (index) «وأحمد، عن أبيه، وفلان» goes on behind the father: the pupil is
    Aḥmad's father, the teacher Aḥmad himself. A stray comma, «والحسين، بن سعيد», and «ابن أخيه» set
    behind a nephew's name do not end the list either.
    """
    sentence = re.split(r"[.؛:\"«»\[]", rest, maxsplit=1)[0]
    # a bracket is another copy's reading, or a blessing on an Imam: neither is his name
    sentence = re.sub(r"\([^)]*\)?", " ", sentence)
    names = []
    for i, part in enumerate(sentence.split("،")):
        part = " ".join(part.split())
        if not part and index:
            continue
        if not part:
            break
        if i and not part.startswith("و"):
            above = re.match(r"عن (.+?)(?: عنه)?$", part)
            if part.startswith("بن ") and names and " " not in names[-1]:
                names[-1] += " " + part
                continue
            if not index:
                break
            if above:
                if side == "عنه" and names:
                    his, *others = re.split(r"(?<=أبيه) و", above.group(1))
                    names[-1] = _through(names[-1], his)
                    names.extend(others)            # «أحمد، عن أبيه وجعفر بن محمد»
                continue
            if part == "عنه" or part.startswith("أو ") or re.match("^" + _KIN_WORD + "$", part) \
                    or _opening(part.split()[0]) not in OPENINGS:
                continue                # «عمر بن علي، ابن أخيه، وموسى»
        elif i:
            part = re.sub(r"^عن\s+", "", part[1:].strip())
        if STOPS.match(part):
            if index and not re.match("رو[ىيت]", part):      # «، وروى عنه …» opens the other list
                continue
            break
        if index and side == "عنه" and re.search(r"\sعن\s", part):
            pupil, above = re.split(r"\sعن\s", part, maxsplit=1)
            names.append(_through(pupil, re.sub(r"\s+عنه$", "", above)))
            continue
        if _NO_CHAIN.search(part) and not re.search(r"\sبلا\s", part):
            names.append(part)          # not direct: read() sets it aside
            continue
        part = re.split(r"\s+(?:عن|في|مرسلا|كتابه|كتبه|بواسطة|معجزة|حديث|أنه|قال|جميعا|وغيره\S*|إجازة|بلا|مرفوعا|مضمرا|قوله|كثيرا|ذكره|معنى|نسخته|كلاما|يعن[يى]|رضي|رحمه|قدس|تفسير|كامل الزيارات|على|لكن|أو|أيضا|مكاتبة|دعاء|خبر|كما|كذا|بالكوفة|مع|فيما|عمن|هو|مشيخة|التهذيب|الكافي|الفقيه|الاستبصار|بيت|غلامه|كتاب|-)(?:\s|$)",
                        part)[0].strip(" -")
        if re.search(r"\s(?:ابني|ابنا|ابنتي)\s", part):
            if part.startswith("و") is False and names and i and " و" not in part:
                names[-1] = ""           # «الحسين، والحسن ابني سعيد»: the first lacks his father
            names.append(part)
            continue
        if re.search(r"عليهما السلام$", part) and names and " و" not in part \
                and re.match(r"أبي (?:جعفر|عبد الله|الحسن)$", names[-1]):
            names[-1] += " عليه السلام"
        names.extend(_apart(part))
    return names


_KIN_WORD = r"(?:(?:ابن (?:أخي|أخت|عم)|ابن|أخي|عم|أم|أبي|خال|جد)ها|ابن (?:أخيه|أخته|عمه|ابنه)|أبيه|أخيه|أخوه|عمه|خاله|جده|ابنه|حفيده|حفيدته|سبطه)"
_IMAM_TAIL = re.compile(r"\s(?:مولى|غلام|خادم|أخي|أخو|وكيل|صاحب|عم|ابن عم|مسند)\s(?=.*(?:السلام|رسول الله)).*$")
#: Not a man's name whatever else it holds: counts, routes, descriptions, and pairs of brothers
#: («الحسين والحسن ابني سعيد») whose father is printed once for both.
_NOT_ONE = re.compile(r"مورد|رواياته|أحاديث|بواسطة|بطريقه|وصفه|كناه|لقبه|أشياخ|(?:^|\s)(?:ابني|ابنا|ابنتي|أخويه|"
                      r"أصحابنا|كتبا|عنه|لأبي)(?:\s|$)|^(?:سلام الله|خادم|وكيل|غلام|مولى|آل|صاحبه|أهلها|كلا|يروي)(?:\s|$)")


def _tidy(name):
    """The man's own name out of the words that place him: «أبيه علي بن يقطين» → «علي بن يقطين»."""
    name = re.sub(r"^و?عن\s+", "", name)
    if re.search(r"^أم\s|\s(?:بنت|ابنة)\s|^محمد بن الحسين بن علي", name):
        # the blessing is on the Imam who is her father, or his
        name = re.sub(r"\s*عليه(?:ما|م)? السلام$", "", name)
    name = re.sub(r"(\S+\s*)\s" + _KIN_WORD + "$", r"\1", name).strip()
    bare = re.sub("^" + _KIN_WORD + r"\s+", "", name)
    if len(bare.split()) > 1:            # «ابنه محمد» would say less without «ابنه»
        name = bare
    name = re.sub(r"(\S+ بن \S+(?: \S+)*?) من (?:عبد|بني|أهل|ولد)\s.*$", r"\1", name)
    name = _IMAM_TAIL.sub("", name)      # «دلهاث مولى الرضا عليه السلام» is not the Imam
    if name.count(" بن ") > 3:           # the blessing on his forefathers
        name = re.sub(r"\s*عليه(?:ما|م)? السلام$", "", name)
    return re.sub(r"عليه(?:ما|م) السلام", "عليه السلام", name)


def _apart(part):
    """«بكير بن أعين وزرارة» is two men, and «أبي جعفر وأبي عبد الله عليهما السلام» two Imams."""
    part = re.sub(r"\bعمر وبن\b", "عمرو بن", part)      # a space the digitiser misplaced
    out = [[]]
    for word in part.split():
        if out[-1] and word.startswith("و") and len(word) > 2 and not _WAW.match(word) \
                and out[-1][-1] not in ("بن", "ابن", "أبي", "أبو", "بنت", "عبد", "أم"):
            out.append([word[1:]])
        else:
            out[-1].append(word)
    names = [" ".join(words) for words in out]
    if len(names) > 1 and re.search(r"عليه(?:ما|م) السلام$", names[-1]):
        names[-1] = re.sub(r"\s*عليه(?:ما|م) السلام$", "", names[-1])
        names = [n + " عليه السلام" for n in names]
    return names


def _own_words(text):
    """The entry without what it quotes about somebody else.

    Under Muḥammad b. Sinān he quotes al-Ṭūsī on Muḥammad b. Ziyād, «روى عنه محمد بن سنان».
    A quotation is kept only where it opens with this man's own name.
    """
    mine = text.split(":")[0].split("(")[0].split()[:4]
    parts = text.split('"')
    return "".join(p if i % 2 == 0 or p.replace(":", " ").split()[:len(mine)] == mine else " . "
                   for i, p in enumerate(parts))


def statements(key, profile, text):
    """The same, as the statements index_people builds a page's lists from.

    «وقع بهذا العنوان في إسناد …» opens his index of the chains a name stands in, which the
    pages keep apart from what a book says of a man. What he lists in an entry he calls shared
    between several men is not one man's, so all of it is kept apart the same way: the page says
    the name is shared, and those names are how he tells the men apart.
    """
    flat = _flat(text)
    shared = shared_by_many(text)
    listed = min((m for m in (_INDEX.search(flat), re.search(r"وقع (?:بهذا العنوان|بعنوان|في (?:إ|ا)سناد)", flat)) if m),
                 key=lambda m: m.start(), default=None)
    teachers, students, _ = read(text)
    cut = ([], []) if shared else read(flat[:listed.start()])[:2] if listed else (teachers, students)
    return tuple([{"value": name, "source_book": "khoei",
                   "source_pages": profile.get("source_pages") or [],
                   "key": key if name in said else None, "read": True} for name in names]
                 for names, said in ((teachers, cut[0]), (students, cut[1])))


def _nominative(name):
    return re.sub(r"^أبي\s", "أبو ", name)


#: The words al-Khoei opens a heading with, learnt from the book (learn). A «name» opening with
#: a word no man in his fifteen thousand entries is headed by is a misreading, and is left out.
OPENINGS = set()
_TITLES = {"صاحب", "العبد", "عبد", "العالم", "الرضا", "الصادق", "الباقر", "الكاظم", "الهادي", "العسكري",
           "أمير", "الشيخ", "السيد", "المفيد", "الصدوق", "ابنه", "أخيه", "أخوه", "عمه", "جده", "سبطه", "حفيده",
           "أبيه", "خاله", "فاطمة", "الحسنين"}


def _opening(word):
    """«حسين» and «الحسين», «أياس» and «إياس» are one opening."""
    word = re.sub("[أإآ]", "ا", word).replace("ى", "ي").replace("ابي", "ابو")
    return word[2:] if word.startswith("ال") and len(word) > 4 else word


def learn(headings):
    headings = list(headings)
    OPENINGS.update(_opening(w) for h in headings for w in re.split(r"[()\s:]+", _flat(h))[:1] if w)
    # the reading in the bracket opens a heading too: «النضر (النظر)»
    OPENINGS.update(_opening(w) for h in headings for part in re.findall(r"\(([^)]*)\)", _flat(h))
                    for w in part.split()[:1])


_IMAM_SELF = (r"(?:علي بن الحسين|محمد بن علي|جعفر بن محمد|موسى بن جعفر|موسى|علي بن موسى(?: الرضا)?|علي بن محمد|"
              r"الحسن بن علي|الحسين بن علي)")
_IMAM_CALLED = re.compile(r"^و?(?:عن )?(?:أبي (?:جعفر|عبد الله|الحسن|إبراهيم|محمد)(?: (?:الأول|الثاني|الثالث|الرضا|الماضي|الأخير|"
                          r"العسكري|" + _IMAM_SELF + r"))?|" + _IMAM_SELF + r"|الرضا|الصادق|الباقر|الجواد|الهادي|الكاظم|"
                          r"العسكري|الطيب العسكري|الطيب|الرجل|العبد الصالح|علي|الحسن|الحسين)$")
_INDEXED = re.compile(r"وقع (?:بهذا العنوان|بعنوان)")


def _imams_blessed(text):
    """«أبي جعفر، وأبي الحسن الرضا، عليهم السلام وعن جابر»: the blessing is on each of them, and
    the list runs on behind it. Set apart by its commas it had ended the list there."""
    text = re.sub(r"[،]?\s*(عليه(?:ما|م) السلام)[،]?\s+(?=و?عن\s)", r" \1، ", text)
    text = re.sub(r"،\s*(عليه(?:ما|م) السلام)", r" \1", text)

    def each(m):
        names = m.group(1).split("،")
        out = []
        for name in names:
            name = " ".join(name.split())
            two = re.split(r"\s(?=وأبي\s)", name)
            out.append(" ".join(n + " عليه السلام،" if _IMAM_CALLED.match(n) else n + ("،" if n is two[-1] else "")
                                for n in two).rstrip("،"))
        return "عن " + "، ".join(out) + (" عليه السلام" if not out[-1].endswith("السلام") else "")
    return re.sub(r"(?<!\S)عن ((?:(?!عليه|رو[ىيت])[^.:]){3,200}?،(?:(?!عليه|رو[ىيت])[^.:]){3,80}?) عليه(?:ما|م) السلام", each, text)


def _list_mended(text):
    """In his index of a name («وقع بهذا العنوان») a full stop inside the list is a slip of the
    print: «وابن المنذر. وإبراهيم بن عمر، …»."""
    if not _INDEXED.search(text):
        return text

    def whole(m):
        return m.group(0) if re.search(r"[0-9:]|الجزء|الحديث", m.group(2)) \
            else m.group(1) + re.sub(r"\.\s*و(?!رو[ىي])", "، و", m.group(2))
    text = re.sub(r"(رو[ىي] عن )(.*?)(?=[.،]\s*ورو[ىي] عنه)", whole, text, count=1)
    return re.sub(r"(ورو[ىي] عنه )(.*?)(?=\.\s*(?!و)|$)", whole, text, count=1)


#: Where the entry takes up again after a remark: a full statement of whom he heard and who heard him.
_TAKEN_UP = re.compile(r"[.]\s*(?=و?رو[ىي] عن\s[^.]{3,120}?،\s*ورو[ىي]\s)|(?=وقع (?:بهذا العنوان|بعنوان) في)")


def _without_remarks(text):
    """The entry without what «أقول» opens. A remark on one chain in the middle of an entry had
    ended the reading there, and all he states below it was lost (al-Sindī, ʿAbd Allāh b. al-Ḥasan)."""
    first, *remarks = text.split("أقول")
    out = [first]
    for remark in remarks:
        again = _TAKEN_UP.search(remark)
        if again:
            out.append(remark[again.start():].lstrip(". "))
    return " . ".join(out)


def _punctuated(text):
    """His formulas where the print misplaced a stop: «موردا فقد روى», «فقد، روى», «وروى عنه: فلان»."""
    text = re.sub(r"[.،]?\s*فقد،?\s+(رو[ىي] عن\s)", r". فقد \1", text)
    text = re.sub(r"(ورو[ىي] عنه):\s", r"\1 ", text)
    # «الفقيه» among the Imams is one of them, not the book that ends a list
    return re.sub(r"،? والفقيه(?: العسكري)?(?=[^.:]{0,40}عليهم السلام|\s*\(عليهم السلام)", "", text)


#: Where his index of a name begins: «طبقته في الحديث: وقع بعنوان فلان في إسناد كثير من الروايات،
#: تبلغ ... موردا. فقد روى عن ...», and what can only stand behind it.
_INDEX = re.compile(r"وقع (?:بهذا العنوان|بعنوان|في (?:إ|أ|ا)سناد|[^.،:\"]{3,60}?\.? في (?:إ|أ|ا)سناد)[^:\"]{0,60}?(?:روايات|رواية|موارد|موردا|مورد|موضعا)"
                    r".{0,600}?[.،:\s](?=(?:فقد،? |وقد |و)?رو[ىي] عنه? )")
_INDEX_ENDS = re.compile(r"اختلاف (?:الكتب|النسخ)|أقول|(?<!\S)ثم(?!\S)|(?<!\S)و?رو[ىي] (?!عنه?\s|مضمر|في\s|مرسل|مرفوع)|طبقته في|(?:الكافي|التهذيب|الفقيه|الاستبصار): ")


def _indices(flat):
    """(the entry without his indices of its name, each index by itself).

    An index is a list and nothing else, so it is read by itself: a stray quotation mark, an
    «أقول» or a remark in brackets before it had hidden it whole (al-ʿAbbās b. ʿĀmir, Yūnus)."""
    rest, found, at = [], [], 0
    for m in _INDEX.finditer(flat):
        if m.start() < at or re.search(r"أقول|بقي هنا|(?<!\S)ثم إن|الجزء", m.group(0)):
            continue
        end = _INDEX_ENDS.search(flat, m.end() + 12)
        end = end.start() if end else len(flat)
        part = flat[m.end():end].replace('"', "")
        part = re.sub(r"\((?!\s*عليه)[^()]*\)", " ", part)
        part = re.sub(r"\s-\s*(عليه(?:ما|م)? السلام)\s*-", r" \1", part)
        part = re.sub(r"\s-\s*(?:و?رواي|على|في|كما|إن|أو)[^-]{0,90}?-(?=[\s،.])", " ", part)   # «- ورواياته عنه تبلغ ستين موردا -»
        part = re.sub(r"\s+([،.])", r"\1", part)
        part = re.sub(r"\s(?:عنهما|يسميه [^،.]*)(?=[،.]|\sعنه)", "", part)
        part = re.sub(r"\.\s*،?\s*و(?!رو[ىي])", "، و", part)               # a full stop inside the list
        part = re.sub(r"،(?:\s*،)+", "،", part)
        found.append("وقع بهذا العنوان في إسناد. " + part.strip(" .،") + ".")
        rest.append(flat[at:m.end()] + " . وقع بهذا العنوان في إسناد")      # so that what follows is still taken up
        at = end
    rest.append(flat[at:])
    return " . ".join(rest), found


def read(text):
    """(teachers, students, left out) that this entry states, each as al-Khoei prints it."""
    rest, indices = _indices(_flat(text))
    teachers, students, left = _read(rest, bool(indices))
    for index in indices:
        more = _read(index)
        teachers += [n for n in more[0] if n not in teachers]
        students += [n for n in more[1] if n not in students]
        left += more[2]
    return teachers, students, left


def _read(text, indexed=False):
    text = _own_words(text)
    for slip, meant in _SLIPS:
        text = text.replace(slip, meant)
    text = _punctuated(_without_remarks(text))
    # «روى عن جعفر عن أبيه عليهما السلام» is al-Ṣādiq from his father
    text = re.sub(r"(عن )جعفر(?=،? عن (?:أبيه|آبائه)،? علي?ه(?:ما|م)? السلام)", r"\1جعفر بن محمد عليه السلام", text)
    text = re.sub(r"\(\s*(عليه(?:ما|م)? السلام)\s*\)", r"\1", text)     # an Imam's blessing is kept
    if re.search(r"(?<!\S)رويا عن", text):       # two brothers under one heading: «رويا عن أبيهما، وروى عنهما»
        text = re.sub(r"(?<!\S)(و?)رويا عن", r"\1روى عن", text)
        text = re.sub(r"(?<!\S)(و?رو[ىي] عنه|أبيه|أخوه|أخيه)ما(?![ء-ي])", r"\1", text)
    text = re.sub(r"(?<!\S)(" + _KIN_WORD + r"):\s", r"\1 ", text)          # «ابن أخيه: علي بن الحسن»
    text = re.sub(r"(?<!\S)بن \(([^)]{3,40})\)(?=\s*(?:[.،]|$))", r"بن \1", text)          # «إسحاق بن (محمد النخعي)»
    text = _list_mended(_imams_blessed(text))
    text = re.sub(r"(?<![،.:])\s+(و?رو[ىيت] عنها?\s)", r"، \1", text)        # «X وروى عنه Y», no comma
    # an index of many chains is his own count; one chain read otherwise does not unsay a name in it
    against = "" if indexed or _INDEXED.search(text) else " ".join(re.findall(r"بدل\s+([^.،]{2,60})", text))
    found = {"عن": [], "عنه": []}
    left = []
    said = list(SAID.finditer(text))
    index = bool(_INDEXED.search(text))
    if len(said) == 2 and all(m.group(1) == "عن" for m in said) and not re.search(r"عنه", text) \
            and not all(re.search(r"السلام|^الأخير", n) or _IMAM_CALLED.match(n) for n in _listed(text[said[0].end():])):
        # «روى عن أبي حمزة … وروى عن ابن سنان، وابن محبوب» and no «عنه» anywhere: the second is
        # his pupils with the hāʾ lost in print (ʿAnbasa, al-Naḥḥās). The book does not say which,
        # but for his index of a name, which always runs «روى عن … وروى عنه …» (Dāwūd b. Farqad).
        if index and re.match(r"[.،:]?\s*(?:فقد )?رو", said[0].group(0)):
            text = text[:said[1].start()] + text[said[1].start():].replace("وروى عن ", "وروى عنه ", 1)
            said = list(SAID.finditer(text))
        elif not index:
            said = said[:1]
    lists = [(side, _listed(text[m.end():], side, index))
             for m in said for side in ["عن" if m.group(1) == "عن" else "عنه"]]
    for m in SAID_BEFORE.finditer(text):
        men = [part.strip(" ،") for part in re.split(r"(?<!\S)عن\s", m.group(1))]
        nearest = men[-1]
        if nearest in KIN_OF and len(men) > 1:      # «وروى أحمد، عن أبيه، عنه» is Aḥmad's father, not his own
            before = re.sub(r"^أبو ", "أبي ", _tidy(re.sub(r"\([^)]*\)", " ", men[-2]).strip()))
            nearest = " ".join(f"{KIN_OF[nearest]} {before}".split())
        if not _ROUTE.search(m.group(1)) and not _NO_CHAIN.search(m.group(1)):
            lists.append(("عنه", _listed(nearest)))
    for side, names in lists:
        for name in names:
            # «روى عنه الصدوق مرسلا»: quoted without a chain, or through another man
            if _NO_CHAIN.search(name):
                left.append((name, "not from him directly"))
                continue
            name = _tidy(name)
            if name in KIN_SAID:         # «روى عن أبيه»: not named, but he says who it was
                if KIN_SAID[name][0] not in found[side]:
                    found[side].append(KIN_SAID[name][0])
            elif _NOT_ONE.search(name):
                left.append((name, "not one man's name"))
            elif not name or name.startswith("عليه") or UNNAMED.match(name) or KIN.match(name):
                left.append((name, "unnamed or kin"))
            elif OPENINGS and _opening(name.split()[0]) not in OPENINGS \
                    and name.split()[0] not in _TITLES:
                left.append((name, "no man is headed by this word"))
            elif len(name.split()) > 13:
                left.append((name, "too long to be one name"))
            elif against and name in against:
                left.append((name, "the copies differ"))
            elif name not in found[side]:
                found[side].append(name)
    return ([_nominative(n) for n in found["عن"]], [_nominative(n) for n in found["عنه"]], left)


def _fold(text):
    text = re.sub("[أإآ]", "ا", _flat(text)).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"(?<!\S)ابن(?!\S)", "بن", re.sub(r"(?<!\S)(?:ابي|ابا)(?!\S)", "ابو", text))


def _above_him(text):
    """What stands behind the first teacher: «روى عن أبيه، *عن فلان عن فلان*»."""
    return [m.span(1) for m in re.finditer(
        r"(?<!\S)و?روي عن (?!ه)[^.]*?(?<!و)(?<!\S)(عن [^.]*?)(?=،? ?و?روي|\.|$)", text)]


def bears_out(name, side, texts):
    """Does al-Khoei's entry say this man is his teacher («from») or pupil («to»)?

    The first reading of the book listed names his entry does not hold, men further up the chain
    than the one he narrated from, and pupils as teachers. Where the entry is whole on the page
    each can be tested: the name must be there, not on the other side of the sentence only, and
    not only behind another teacher.
    """
    name = _fold(name)
    own, other = set(), set()
    for text in texts:
        teachers, students, _ = read(text)
        mine, theirs = (teachers, students) if side == "from" else (students, teachers)
        own |= {_fold(n) for n in mine}
        other |= {_fold(n) for n in theirs}
    if name in own:
        return True
    if name in other:
        return False
    if len(name.split()) < 2:
        return True                # a bare word cannot be tested by where it stands
    places = []
    for text in map(_fold, texts):
        spans = _above_him(text)
        for m in re.finditer(r"(?<!\S)" + re.escape(name) + r"(?![ء-ي])", text):
            places.append(any(a <= m.start() < b for a, b in spans))
    return not (side == "from" and places and all(places))


def tested(rows, side, texts, names_him, title, title_ar):
    """The rows with al-Khoei's name taken off those his entry does not bear out."""
    kept = []
    # «أبوه» is what the page says and «روى عن أبيه» what he wrote
    written = {his: kin for kin, (his, _) in KIN_SAID.items() if kin != his}
    for row in rows:
        kin = written.get(row["name"])
        if title in row["books"] and (
                (not any(re.search(r"(?<!\S)" + kin + r"(?:ما)?(?![ء-ي])", _flat(text)) for text in texts) if kin
                 else not row["name"].startswith(tuple(f"{of} " for of in KIN_OF.values()))
                 and all(names_him(row["name"], text) == "absent" for text in texts))
                or (row.get("name_ar") and not bears_out(row["name_ar"], side, texts))):
            row = dict(row, books=[b for b in row["books"] if b != title],
                       books_ar=[b for b in row["books_ar"] if b != title_ar])
            if not row["books"]:
                continue
        kept.append(row)
    return kept


def unlink_out_of_time(documents, gap=1):
    """A teacher or pupil who kept company with Imams more than a generation off is not linked.

    al-Khoei heads one entry «رشيد» for a man who narrated from the fourth Imam and for one who
    narrated from Muʿāwiya b. ʿAmmār; the name stays as he prints it, without the link.
    """
    when = {d["person_id"]: [i for i in d.get("imam_ordinals") or [] if i] for d in documents}
    count = 0
    for doc in documents:
        books = {e.get("book") for e in doc.get("entries") or []}
        if books != {"khoei"}:
            continue
        mine = when[doc["person_id"]] or [
            int(r["imam_id"][1:]) for r in doc.get("imams_from") or []
            if r.get("stated") and re.match(r"i\d\d$", r.get("imam_id") or "") and r["imam_id"] != "i00"]
        if not mine:
            continue
        for field in ("narrated_from", "narrated_to", "chain_from", "chain_to"):
            for row in doc.get(field) or []:
                his = when.get(row.get("person_id"))
                if his and (min(his) - max(mine) > gap if field.endswith("from")
                            else min(mine) - max(his) > gap):
                    for key in ("person_id", "slug", "display_ar", "display_en", "settled_by"):
                        row.pop(key, None)
                    count += 1
    return count


def _row_name(row):
    for kin, english in KIN_SAID.values():
        if (row.get("name_ar") or row.get("name")) in (kin, kin.replace("أبو", "أبي").replace("أخو", "أخي")) \
                or str(row.get("name")).lower() == english.lower():
            return kin
    return _fold(_tidy(_flat(row.get("name_ar") or row.get("name"))))


def _same_row(one, other):
    """One man in two rows: the same page, or the same name with no two pages to tell apart."""
    a, b = one.get("person_id"), other.get("person_id")
    return a == b if a and b else _row_name(one) == _row_name(other)


CUT_OFF = re.compile(r"(?:^|\s)(?:ابن|بن|أبو|أبي|عبد|\.\.\.)$")


def one_row_each(doc):
    """A man al-Khoei states as teacher or pupil is not listed again from the chains.

    The first reading spelled him in Latin or with «أبي», and the two never met. The stated row
    stays, with the other's books, link and narrations.
    """
    merged = 0
    own = _fold(doc.get("display_ar")).split(" بن ")
    fathers = {" بن ".join(own[1:n]) for n in range(2, len(own) + 1)}
    for side in ("from", "to"):
        kept = []
        for row in doc.get("chain_" + side) or []:
            # a bare word («أحمد») is one man's name only where both rows lead to one page
            twin = next((r for r in doc.get("narrated_" + side) or [] if _same_row(r, row)), None) \
                or next((r for r in doc.get("narrated_" + side) or [] if _one_man(r, row, fathers)), None)
            if not twin:
                kept.append(row)
                continue
            for books in ("books", "books_ar"):
                twin[books] = list(dict.fromkeys((twin.get(books) or []) + (row.get(books) or [])))
            for field in ("narrations", "narration_ids", "person_id", "slug", "display_ar", "display_en"):
                if row.get(field) and not twin.get(field):
                    twin[field] = row[field]
            merged += 1
        doc["chain_" + side] = kept
    return merged


def shared_by_many(text):
    """Whether al-Khoei says the name he heads this entry with is several men's.

    The word alone does not say so: Abān b. Taghlib and Jamīl b. Darrāj have a book written
    together («كتاب مشترك»), and under Zurāra it is Muḥammad b. Ḥumrān who is the shared name.
    """
    flat = _fold(_flat(text))
    heading = re.escape(_fold(flat.split(":")[0]).strip())
    return bool(re.search(rf"(?<!\S)[وف]?(?:هو|هذا|هذه الروايات{'|' + heading if heading else ''})،? مشترك"
                          r"|(?<!\S)او مشترك بينهم", flat))


def say_shared(doc):
    """Say on a page headed by a name several men share that it is one, in al-Khoei's terms."""
    entries = doc.get("entries") or []
    text = entries[0].get("text_ar") or "" if len(entries) == 1 else ""
    said = re.search(r"[^.]*مشترك[^.]*(?:\.|$)", text)
    if not said or not shared_by_many(text) or entries[0].get("book") != "khoei" or doc.get("display_ar") == "أبو بصير":
        return False    # of «أبو بصير» he says whom it means, not that it is anybody's guess
    doc["blurb"] = "Several narrators share this name, al-Khoei says"
    doc["blurb_ar"] = "اسم مشترك بين أكثر من راو عند السيد الخوئي"
    if "التمييز" in said.group(0):
        doc["blurb"] += ", and are told apart by who narrates from them and whom they narrate from"
        doc["blurb_ar"] += "، والتمييز بالراوي والمروي عنه"
    doc["blurb"] += "."
    doc["blurb_ar"] += "."
    return True


def joined_entries():
    """The entries of al-Khoei read here for their own pages and since put on an older book's page.

    What he says in them of teachers and pupils goes with them: al-Rayyān b. Shabīb's joined
    al-Najāshī's, and «روى عن الرضا عليه السلام، وروى عنه إبراهيم بن هاشم» was read on neither.
    """
    return set(json.loads((DATA / "khoei_entries_joined_2026-12-29.json").read_text(encoding="utf-8")))


def names_missed_data():
    return _data("khoei_names_older_pages_2026-12-30.json")


def names_missed(key, missed):
    """(teachers, pupils) he lists in this entry that the older page did not have, as statements() gives them.

    ``missed``: {his entry: {"from"/"to": [[name, he states it of the man]]}}. What stands only in
    his index of the chains a name is found in is kept apart, as everywhere on the pages.
    """
    return tuple([{"value": name, "source_book": "khoei", "source_pages": [],
                   "key": key if stated else None, "read": True}
                  for name, stated in missed.get(key, {}).get(side, ())] for side in ("from", "to"))


def _only_khoei(doc):
    return not doc.get("moved_to") and {e.get("book") for e in doc.get("entries") or []} == {"khoei"}


def _plain(text):
    return _fold(text).replace("عبد الرحمان", "عبد الرحمن")


_LINK = ("person_id", "slug", "display_ar", "display_en")


def named_back(documents, also=()):
    """Link a name on an al-Khoei page to the man whose own entry names this one back.

    al-Khoei records a narration from both ends: «عثمان بن سعيد … وروى عنه إبراهيم بن هاشم», and
    under Ibrāhīm b. Hāshim «وعثمان بن سعيد». A name several men are headed by is his whose entry
    does that, when one alone does. Where al-Khoei says of that heading that it is shared, or two
    do, the name stays as printed. ``also``: rows of other pages to go over, (page, side, name).
    """
    headed, words, called, shared = {}, {}, {}, set()
    by_id = {d["person_id"]: d for d in documents if not d.get("moved_to")}
    for pid, doc in by_id.items():
        for entry in doc.get("entries") or []:
            if entry.get("book") != "khoei":
                continue
            text = _plain(entry.get("text_ar"))
            head = " ".join((_plain(entry.get("heading_ar")) or text.split(":")[0]).split())
            headed.setdefault(head, {})[pid] = True
            words[pid] = words.get(pid, "") + " " + text.partition(":")[2]
            called.setdefault(pid, {_plain(doc.get("display_ar"))}).add(head)
            if shared_by_many(text) and doc.get("display_ar") != "أبو بصير":
                shared.add(pid)

    def names(pid, him):
        return any(n and n in words[pid] and re.search(
            r"(?<!\S)[ول]?" + re.escape(n) + r"(?=[،.])", words[pid]) for n in called.get(him, ()))

    counts = {"linked": 0, "moved": 0, "unlinked": 0}
    also = {(page, side, _plain(name)) for page, side, name in also}
    pages = {page for page, _, _ in also}
    for pid, doc in by_id.items():
        whole = _only_khoei(doc) and pid not in shared
        if not whole and pid not in pages:
            continue
        for field in ("narrated_from", "narrated_to", "chain_from", "chain_to"):
            for row in doc.get(field) or []:
                name = _plain(row.get("name_ar"))
                if "معجم رجال الحديث" not in (row.get("books_ar") or []) or row.get("imam_id") \
                        or not (whole or (pid, field[-4:].strip("_"), name) in also):
                    continue
                now = row.get("person_id")
                if now and (now not in by_id or (now in words and names(now, pid))):
                    continue
                back = [p for p in headed.get(name, ()) if p != pid and names(p, pid)]
                if len(back) != 1 or back[0] == now:
                    continue
                if back[0] in shared:
                    if now:
                        for key in (*_LINK, "settled_by"):
                            row.pop(key, None)
                        counts["unlinked"] += 1
                    continue
                counts["moved" if now else "linked"] += 1
                him = by_id[back[0]]
                row.update({k: him.get(k) for k in _LINK}, settled_by="named back")
    return counts


#: A relative named only by his first name («ابنه علي», «علي ابنه», «أخوه الحسين»). ʿAlī b. Idrīs
#: goes by «ابنه علي» in his father's entry, and every man's son ʿAlī was led to his page.
A_RELATIVE = re.compile(r"^(?:و?(?:ابن|أخو|أخي|عم|خال|جد|حفيد|سبط|أبو|أبي)(?:ه|ها)|(?:ابن (?:أخي|أخت|عم)|ولد)(?:ه|ها))(?:\s+\S+){0,1}$"
                        r"|^\S+\s+(?:ابن|أخو|أخي|عم)(?:ه|ها)$")
_IMAM_NAMED = re.compile(r"^(?:أبي|أبو)\s+(?:عبد الله|جعفر|الحسن)$|^(?:علي|أمير المؤمنين)$")
_BLESSED = r"(?:\s+(?:الأول|الثاني|الثالث|الأخير|الماضي))?\s*\(?\s*(?:صلوات الله عليه|عليه(?:ما|م)? السلام)"


def _unlink(row):
    for key in (*_LINK, "settled_by", "unconfirmed"):
        row.pop(key, None)


def _link(row, him):
    _unlink(row)
    row.update({k: him.get(k) for k in _LINK})


def _runs_together(a, b):
    """Two lineages that agree as far as the shorter goes."""
    return bool(a and b) and a[:len(b)] == b[:len(a)]


def his_relative(doc, name, him):
    """«عبيد ابنه» under Zurāra b. Aʿyan is ʿUbayd b. Zurāra b. Aʿyan: his own lineage says so."""
    page, target = _fold(doc.get("display_ar")).split(), _fold((him or {}).get("display_ar")).split()
    words = [w for w in _fold(name).split() if w != "بن"]
    if len(target) < 3 or target[1] != "بن" or len(page) < 1 or target[0] not in words:
        return False
    above = page[page.index("بن") + 1:] if "بن" in page else []
    if re.search(r"(?<!\S)و?ابنه(?!\S)", _flat(name)):
        return _runs_together(target[2:], page)
    if re.search(r"(?<!\S)و?أخ[وي]ه(?!\S)", _flat(name)):
        return _runs_together(target[2:], above)
    if re.search(r"(?<!\S)و?أب[وي]ه(?!\S)", _flat(name)):
        return _runs_together(target, above)
    return False


def same_man_once(doc, whole):
    """A man on one side of the page twice, linked to one page both times: one row.

    ``whole``: an entry of al-Khoei's was put on this page, and its list repeats men the page
    had. Elsewhere only a name written the same but for its case («أبي بصير», «أبو بصير»)."""
    merged = 0
    for side in ("from", "to"):
        first = {}
        for field in ("narrated_" + side, "chain_" + side):
            kept = []
            for row in doc.get(field) or []:
                pid, name = row.get("person_id"), _fold(row.get("name_ar"))
                key = pid if whole else (field, pid)     # what a book says and what the chains show stay apart
                twin = next((r for r in first.get(key, ()) if whole or _fold(r.get("name_ar")) == name), None) \
                    if pid else None
                if not twin:
                    first.setdefault(key, []).append(row)
                    kept.append(row)
                    continue
                for books in ("books", "books_ar", "spellings_ar"):
                    if twin.get(books) or row.get(books):
                        twin[books] = list(dict.fromkeys((twin.get(books) or []) + (row.get(books) or [])))
                ids = list(dict.fromkeys((twin.get("narration_ids") or []) + (row.get("narration_ids") or [])))
                most = max(twin.get("narrations") or 0, row.get("narrations") or 0)
                if ids:
                    twin["narration_ids"] = ids
                if ids or most:
                    twin["narrations"] = max(most, len(ids))
                merged += 1
            if field in doc:
                doc[field] = kept
    return merged


def links_set(documents, items):
    """Last of all: links a rule took off or never made, each with the words that settle it."""
    pages = {d["person_id"]: d for d in documents if not d.get("moved_to")}
    done = 0
    for item in items:
        if item["page"] not in pages or item["link"] not in pages:
            continue
        row = next((r for f in ("narrated_", "chain_") for r in pages[item["page"]].get(f + item["side"]) or []
                    if item["name"] in (r.get("name_ar"), r.get("name"))), None)
        if row:
            _link(row, pages[item["link"]])
            if item.get("name_ar"):
                row.update(name=item["name_ar"], name_ar=item["name_ar"])
            done += 1
    return done


_BOOKS_AR = {"رجال الطوسي": "Rijāl al-Ṭūsī"}


def copied_entries():
    """(page, entry) of al-Kashshī's group entries, printed a second time on another man's page.

    Whoever asks which page holds an entry passes these over: the page it stood on keeps it.
    """
    return {(i["page"], i["key"]) for i in _data("kashshi_group_entries_2026-12-31.json")}


def last_fixes(documents, items, only=None, shown=False):
    """The reading of random pages: names lost, links and sides that were wrong, over every page.

    Runs when all else is done, since the rules above are what put some of these rows there.
    With `only`, a row is touched if that book alone gives it: another book's word for the same
    name was not what was read. With `shown`, only the row the page prints under that name is
    touched: not one with an Arabic name whose English reads so.
    """
    pages = {d["person_id"]: d for d in documents if not d.get("moved_to")}
    went = {d["person_id"]: d["moved_to"] for d in documents if d.get("moved_to")}
    # a page split off here has no lasting id yet, so it is named by one of its entries
    copies = copied_entries()
    holds = {e["source_key"]: d["person_id"] for d in pages.values() for e in d.get("entries") or []
             if e.get("source_key") and (d["person_id"], e["source_key"]) not in copies}
    now = lambda pid: pages.get(went.get(holds.get(pid, pid), holds.get(pid, pid)))
    counts = {"add": 0, "link": 0, "unlink": 0, "drop": 0, "fold": 0, "name": 0, "move": 0}
    for item in items:
        doc = now(item["page"])
        if not doc:
            continue
        fields = ("imams_from",) if item["side"] == "imams" else ("narrated_" + item["side"], "chain_" + item["side"])
        found = [(f, r) for f in fields for r in doc.get(f) or [] if item["name"] in
                 ((r.get("name_ar") or r.get("name"),) if shown else (r.get("name_ar"), r.get("name")))
                 and (only is None or r.get("books_ar") == [only])]
        him = now(item.get("link"))
        if item["do"] == "add" and item["side"] == "imams":
            _an_imam(doc, item["name"], item.get("imam"))
            counts["add"] += 1
            continue
        if item["do"] == "add":
            if any(him and r.get("person_id") == him["person_id"] or _row_name(r) == _row_name(item)
                   for f in fields for r in doc.get(f) or []):
                continue
            row = {"name": item["name"], "name_ar": item["name"], "kind": "person",
                   "books": ["Muʿjam Rijāl al-Ḥadīth"], "books_ar": ["معجم رجال الحديث"],
                   "stated": False, "unsaid": False}
            if item.get("book") in _BOOKS_AR:      # another book's word, where the Muʿjam's print slips
                row.update(books=[_BOOKS_AR[item["book"]]], books_ar=[item["book"]])
            if him:
                _link(row, him)
            doc.setdefault(fields[1], []).append(row)
            counts["add"] += 1
            continue
        for field, row in found:
            # his Arabic row is there already: it takes this one's book. Without it, the name is put right
            twin = item["do"] == "fold" and next((r for f in fields[::-1] for r in doc.get(f) or []
                                                  if r is not row and r.get("name_ar") == item["into"]), None)
            if item["do"] == "drop" or twin:
                doc[field] = [r for r in doc[field] if r is not row]
                if shown and field.startswith("narrated_"):
                    count = {"from": "teacher_count", "to": "student_count"}[item["side"]]
                    doc[count] = max(0, (doc.get(count) or 0) - 1)
                elif shown:
                    doc["chain_only_count"] = len(doc.get("chain_from") or []) + len(doc.get("chain_to") or [])
                if twin:
                    for key in ("books", "books_ar"):
                        twin[key] = [*(twin.get(key) or []),
                                     *(b for b in row.get(key) or [] if b not in (twin.get(key) or []))]
            elif item["do"] == "unlink":
                _unlink(row)
            elif item["do"] in ("name", "move", "fold"):
                if item.get("name_ar"):
                    row.update(name=item["name_ar"], name_ar=item["name_ar"])
                if him:
                    _link(row, him)
                if item["do"] == "move":
                    doc[field] = [r for r in doc[field] if r is not row]
                    if shown and field.startswith("narrated_"):
                        count = {"from": "teacher_count", "to": "student_count"}[item["side"]]
                        doc[count] = max(0, (doc.get(count) or 0) - 1)
                    there = {"from": "to", "to": "from"}[item["side"]]
                    if not any(_row_name(r) == _row_name(row) or row.get("person_id") and r.get("person_id") == row["person_id"]
                               for f in ("narrated_" + there, "chain_" + there) for r in doc.get(f) or []):
                        doc.setdefault("chain_" + there, []).append(row)
                    doc["chain_only_count"] = len(doc.get("chain_from") or []) + len(doc.get("chain_to") or [])
            elif him:
                _link(row, him)
            counts[item["do"]] += 1
    return counts


def others_names_off(documents):
    """«Also named» is his own names: not one no entry of his gives, when it heads another's page.

    Abū al-Safātij, «إسحاق بن عبد الله», was also «إسحاق بن عبد الله بن الحارث», «... بن علي» and
    «... بن أبي طلحة», three men with pages of their own. The English of the same page goes too."""
    live = [d for d in documents if not d.get("moved_to")]
    flat = lambda text: " ".join(re.sub(r"[()،,.:؛\"\[\]\d]", " ", _fold(text)).split())
    heads = {}
    for doc in live:
        for name in [doc.get("display_ar")] + [e.get("heading_ar") for e in doc.get("entries") or []]:
            if name:
                heads.setdefault(flat(name), set()).add(doc["person_id"])
    by_id, off = {d["person_id"]: d for d in live}, 0
    for doc in live:
        if not doc.get("entries"):
            continue
        his = " " + " ".join(flat(e.get("text_ar")) for e in doc["entries"]) + " "
        gone = {}
        for name in doc.get("names_ar") or []:
            words = flat(name)
            owners = heads.get(words, set())
            if len(words.split()) >= 3 and owners and doc["person_id"] not in owners and f" {words} " not in his:
                gone[name] = owners
        if gone:
            english = {(by_id[p].get("display_en") or "").casefold() for owners in gone.values() for p in owners}
            english -= {(doc.get("display_en") or "").casefold(), ""}
            doc["names_ar"] = [n for n in doc["names_ar"] if n not in gone]
            doc["names_en"] = [n for n in doc.get("names_en") or [] if n.casefold() not in english]
            off += len(gone)
    return off


def names_off_everywhere(documents, held, waiting=()):
    """A name taken off `names_ar` leaves the list the page prints and the words the search reads.

    The page prints `also_named`, made before the names are cleaned: Samura b. Jundab's kept
    «هذا الصحابي النذل السفاك» after it had left `names_ar`. A name the page still gives as a
    variant, a guess or a group's name stays in the search. `waiting` are names not yet approved
    for removal: they stay as they are.
    """
    key, off = lambda name: " ".join(_fold(name or "").split()), 0
    keep = {(w["page"], key(w["name"])) for w in waiting}
    for doc in documents:
        gone = {key(n) for n in held.get(doc["person_id"]) or []} - {key(n) for n in doc.get("names_ar") or []}
        gone = {n for n in gone - {key(doc.get("display_ar")), ""} if (doc["person_id"], n) not in keep}
        if doc.get("moved_to") or not gone:
            continue
        also = doc.get("also_named") or {}
        if also.get("names"):
            kept = [n for n in also["names"] if key(n.get("ar")) not in gone]
            off += len(also["names"]) - len(kept)
            also["names"] = kept
        still = {key(n.get("ar")) for kind in also.values() for n in kind if isinstance(n, dict)}
        still |= {key(n.get("value")) for n in doc.get("names_group_ar") or []}
        if doc.get("normalized_ar"):
            doc["normalized_ar"] = [n for n in doc["normalized_ar"] if key(n) not in gone or key(n) in still]
    return off


# A remark or a spelling note that was read as a name: «هذا الصحابي النذل السفاك», «الحسن-مكبّرا»,
# «أحمد بن هلال العبرتائي الضعيف», «سفيان الثوري ليس»; a hyphen stands in no Arabic name of the books.
_REMARK = re.compile(
    r"-|(?<!\S)(?:هذا|المذكور|المزبور|المتقدم|متقدم|المترجم|المعدود|مكبرا|مصغرا|استاذنا|واستاذنا|النذل|السفاك|المدلس"
    r"|المنافق|الملعون|لعنه|رحمهما|يقال|ليس|قال|وقال|فقال|دخل|توفى|توفي|ينسب|كان|او)(?!\S)"
    r"|(?<!\S)العنوان$|^هو (?!بن)|\S \S+ (?:الثقه|الضعيف)(?!\S)|^(?:المامون علي|رجل من) ")


def remarks_off(documents):
    """«Also named» holds names: not what a book says of the man, nor how his name is spelt.

    The name the page is headed by stays, whatever it holds."""
    off = 0
    for doc in documents:
        if doc.get("moved_to"):
            continue
        names = doc.get("names_ar") or []
        kept = []
        for name in names:
            remark = None if name == doc.get("display_ar") else _REMARK.search(_fold(name))
            if not remark:
                kept.append(name)
                continue
            off += 1                 # a whole lineage before the remark is his, and stays
            before = " ".join(name.split()[:len(_fold(name)[:remark.start()].split())])
            if len(before.split()) > 3 and "-" not in before and before not in names and before not in kept:
                kept.append(before)
        if names:
            doc["names_ar"] = kept
    return off


def relatives_once(documents, items):
    """«أبوه» beside his father's own name on one side of the page: one row, under the name.

    Only rows linked by the reading of the relatives. What either book said is kept: the books of
    both, and «said by a book» if either was."""
    pages, folded = {d["person_id"]: d for d in documents if not d.get("moved_to")}, 0
    went = {d["person_id"]: d["moved_to"] for d in documents if d.get("moved_to")}
    kin = {}
    for item in items:
        if item["do"] == "link" and item["why"].startswith(("a relative named by kinship", "the same relative")):
            page, him = went.get(item["page"], item["page"]), went.get(item["link"], item["link"])
            kin.setdefault((page, item["side"], him), set()).add(item["name"])
    for (page, side, him), names in kin.items():
        doc = pages.get(page)
        rows = [(f, r) for f in ("narrated_" + side, "chain_" + side) for r in (doc or {}).get(f) or []
                if r.get("person_id") == him]
        if len(rows) < 2:
            continue
        by_kin = [x for x in rows if x[1].get("name_ar") in names or x[1].get("name") in names]
        if not by_kin:
            continue
        kept = next((r for _, r in rows if r.get("name_ar") and not any(r is k for _, k in by_kin)), None)
        if kept is None:
            kept = by_kin[0][1]
            kept.update(name=pages[him].get("display_name") or pages[him]["display_ar"], name_ar=pages[him]["display_ar"])
        gone = [r for _, r in by_kin if r is not kept]
        for row in gone:
            for field in ("books", "books_ar", "spellings_ar", "narration_ids"):
                if kept.get(field) or row.get(field):
                    kept[field] = list(dict.fromkeys((kept.get(field) or []) + (row.get(field) or [])))
            if kept.get("narrations") or row.get("narrations"):
                kept["narrations"] = max(kept.get("narrations") or 0, row.get("narrations") or 0,
                                         len(kept.get("narration_ids") or []))
            kept["stated"] = bool(kept.get("stated") or row.get("stated"))
        said = any(f.startswith("narrated_") for f, r in rows if r is kept or any(r is g for g in gone))
        for field in ("narrated_" + side, "chain_" + side):
            if field in doc:
                doc[field] = [r for r in doc[field] if not any(r is g for g in gone)]
        if said and not any(r is kept for r in doc.get("narrated_" + side) or []):
            doc["chain_" + side] = [r for r in doc["chain_" + side] if r is not kept]
            doc.setdefault("narrated_" + side, []).append(kept)
        folded += len(gone)
    return folded


def relatives_names_off(documents, items):
    """«علي ابنه», «ولده», «أخوه داود» among a man's own names: his son's or brother's, off his page."""
    pages, done = {d["person_id"]: d for d in documents if not d.get("moved_to")}, 0
    for item in items:
        doc = pages.get(item["page"]) or {}
        his = _fold(item["name"])           # the printed vowels go only after this pass
        if his in map(_fold, doc.get("names_ar") or []):
            doc["names_ar"] = [n for n in doc["names_ar"] if _fold(n) != his]
            for kind, names in (doc.get("also_named") or {}).items():
                doc["also_named"][kind] = [n for n in names if _fold(n.get("ar") or "") != _fold(item["name"])]
            done += 1
    return done


def two_men_apart(documents, items):
    """One row under two men's names («حماد بن عثمان» with «العرزمي» among its spellings): two rows.

    ``items``: the name that is another man's, the name the row keeps, and his page where a book says who he is.
    """
    pages = {d["person_id"]: d for d in documents if not d.get("moved_to")}
    done = 0
    for item in items:
        doc, odd = pages.get(item["page"]), _fold(item["name"])
        fields = ("narrated_" + item["side"], "chain_" + item["side"])
        rows = [(f, r) for f in fields for r in (doc or {}).get(f) or []]
        for field, row in rows:
            spelt = [row.get("name_ar"), *(row.get("spellings_ar") or [])]
            if odd not in map(_fold, filter(None, spelt)) or _fold(item["stays"]) not in map(_fold, filter(None, spelt)):
                continue
            row["spellings_ar"] = [s for s in row.get("spellings_ar") or [] if _fold(s) != odd]
            if _fold(row.get("name_ar") or "") == odd:
                row.update(name=item["stays"], name_ar=item["stays"])
            if not any(r is not row and _fold(r.get("name_ar") or "") == odd for _, r in rows):
                other = {"name": item["name"], "name_ar": item["name"], "kind": "person", "books": row.get("books"),
                         "books_ar": row.get("books_ar"), "stated": row.get("stated", False), "unsaid": False}
                if item.get("link") in pages:
                    _link(other, pages[item["link"]])
                doc[field].append(other)
            done += 1
    return done


def bare_names_apart(documents):
    """«عبد الله» beside «عبد الله بن أحمد» and «عبد الله بن سنان» is not known to be either of them.

    Al-Khoei prints each name as the chain has it. A shorter one was taken for a spelling of a
    fuller one, though the same list has another man it begins as well.
    """
    done = 0
    words = lambda name: tuple(_fold(name or "").split())
    begins = lambda short, full: len(short) < len(full) and full[:len(short)] == short
    for doc in documents:
        if doc.get("moved_to") or not _only_khoei(doc):
            continue
        for side in ("from", "to"):
            fields = ("narrated_" + side, "chain_" + side)
            held = [(f, r, {words(n): n for n in [*(r.get("spellings_ar") or []), r.get("name_ar")] if words(n)})
                    for f in fields for r in doc.get(f) or []]
            for field, row, names in held:
                for short, spelt in list(names.items()):
                    if not any(begins(short, n) for n in names) or not any(
                            begins(short, n) for _, other, theirs in held if other is not row for n in theirs):
                        continue
                    del names[short]
                    fullest = names[max(names, key=len)]
                    if words(row.get("name_ar")) == short:
                        row.update(name=fullest, name_ar=fullest)
                    row["spellings_ar"] = [s for s in row.get("spellings_ar") or [] if words(s) != short]
                    if not any(short in theirs for _, other, theirs in held if other is not row):
                        doc[field].append({"name": spelt, "name_ar": spelt, "kind": "person", "books": row.get("books"),
                                           "books_ar": row.get("books_ar"), "stated": False, "unsaid": False})
                    done += 1
    return done


#: «عن أبي بصير», «عن أبيه محمد», «روى عنه أخيه جعفر»: the case the sentence needed, not the name's own.
_CASES = (("أبي", "أبو"), ("أبيه", "أبوه"), ("أبيها", "أبوها"), ("أخيه", "أخوه"))


def names_tidied(documents):
    """On his pages: a name in its own case, and no spelling on a row that another row now holds."""
    done = 0
    for doc in documents:
        if doc.get("moved_to") or not _only_khoei(doc):
            continue
        for side in ("from", "to"):
            rows = [r for f in ("narrated_", "chain_") for r in doc.get(f + side) or []]
            for row in rows:
                name = row.get("name_ar") or ""
                first, _, rest = name.partition(" ")
                right = dict(_CASES).get(first)
                if right and (rest or first != "أبي") and not rest.startswith("بن "):      # not Ubayy b. Kaʿb
                    right = f"{right} {rest}".strip()
                    if row.get("name") == name:
                        row["name"] = right
                    row["name_ar"] = right
                    done += 1
            for row in rows:
                kept = [s for s in row.get("spellings_ar") or [] if not _BLESSING.search(_flat(s))
                        and not any(o is not row and _fold(o.get("name_ar") or "") == _fold(s) for o in rows)]
                if len(kept) != len(row.get("spellings_ar") or []):
                    row["spellings_ar"] = kept
                    done += 1
    return done


def links_corrected(documents, items):
    """Names led to the wrong man, on any page: relatives by a first name, and the list read."""
    pages = {d["person_id"]: d for d in documents if not d.get("moved_to")}
    went = {d["person_id"]: d["moved_to"] for d in documents if d.get("moved_to")}
    listed = {}
    for i in items:
        listed.setdefault((_plain(i["name"]) or i["name"], i["from"]), []).append(i)
    counts = {"relatives": 0, "corrected": 0, "followed": 0}
    for pid, doc in pages.items():
        for field in ("narrated_from", "narrated_to", "chain_from", "chain_to"):
            for row in doc.get(field) or []:
                if not row.get("person_id"):
                    continue
                if row["person_id"] in went and went[row["person_id"]] in pages:
                    _link(row, pages[went[row["person_id"]]])       # the page two were joined on
                    counts["followed"] += 1
                name = row.get("name_ar") or row.get("name") or ""
                item = next((i for i in listed.get((_plain(name) or name, row["person_id"]), ())
                             if pid in i.get("pages", [pid])), None)
                if item:
                    _link(row, pages[item["to"]]) if item["to"] else _unlink(row)
                    counts["corrected"] += 1
                elif A_RELATIVE.match(_flat(name)) and row.get("books") \
                        and not his_relative(doc, name, pages.get(row["person_id"])):
                    _unlink(row)
                    counts["relatives"] += 1
    return counts


#: The Imam a name settles by itself. «أبي جعفر», «أبي الحسن», «محمد بن علي», «العسكري» are two or more.
_IMAM_IS = {"علي": "i01", "أمير المؤمنين": "i01", "الحسن بن علي": "i02", "الحسن": "i02", "الحسين بن علي": "i03", "الحسين": "i03",
            "علي بن الحسين": "i04", "الباقر": "i05", "الصادق": "i06", "أبو عبد الله": "i06", "جعفر بن محمد": "i06",
            "أبو عبد الله جعفر بن محمد": "i06", "الكاظم": "i07", "موسى بن جعفر": "i07", "أبو إبراهيم": "i07",
            "العبد الصالح": "i07", "أبو الحسن موسى": "i07", "أبو الحسن موسى بن جعفر": "i07", "أبو الحسن الأول": "i07",
            "أبو الحسن الماضي": "i07", "الرضا": "i08", "أبو الحسن الرضا": "i08", "علي بن موسى": "i08",
            "علي بن موسى الرضا": "i08", "أبو الحسن علي بن موسى": "i08", "أبو الحسن علي بن موسى الرضا": "i08",
            "أبو جعفر الثاني": "i09", "الجواد": "i09", "أبو الحسن الثالث": "i10", "الهادي": "i10", "علي بن محمد": "i10",
            "أبو الحسن العسكري": "i10", "الطيب العسكري": None}
#: Whom a shared kunya may be: it is not said again where one of them is on the page already.
_MAY_BE = {"أبو الحسن": {"i04", "i07", "i08", "i10"}, "أبو جعفر": {"i05", "i09"}, "العسكري": {"i10", "i11"},
           "محمد بن علي": {"i05", "i09"}, "أبو جعفر محمد بن علي": {"i05", "i09"}}
_BLESSING = re.compile(r"\s*\(?عليه(?:ما|م)? السلام\)?$")


def _an_imam(doc, name, imam=None):
    """The Imam put among the Imams he heard, unless one is there under that name already."""
    name = _nominative(_BLESSING.sub("", _flat(name)))
    imam = imam or _IMAM_IS.get(name)
    rows = doc.setdefault("imams_from", [])
    there = {r.get("imam_id") for r in rows}
    if imam in there if imam else (there & _MAY_BE.get(name, set())
                                   or any(_BLESSING.sub("", _flat(r.get("name_ar"))) == name for r in rows)):
        return
    known = imams.BY_ID[imam] if imam else {"name_en": name, "name_ar": name}
    rows.append({"name": known["name_en"], "name_ar": known["name_ar"], "kind": "imam",
                 "books": ["Muʿjam Rijāl al-Ḥadīth"], "books_ar": ["معجم رجال الحديث"],
                 "stated": True, "unsaid": False, **({"imam_id": imam} if imam else {})})


def rows_corrected(documents, items):
    """The first reading's rows, each read against al-Khoei's entry and put right (the data file)."""
    pages = {d["person_id"]: d for d in documents}
    done = 0
    for item in items:
        doc = pages.get(item["page"])
        if not doc:
            continue
        field = "chain_" + item["side"]
        rows = doc.get(field) or []
        if item["do"] == "add":              # stated in the entry, and lost on the way to the page
            if not any(_row_name(r) == _row_name(item) for f in (field, "narrated_" + item["side"])
                       for r in doc.get(f) or []):
                added = {"name": item["name"], "name_ar": item["name"], "kind": "person",
                         "books": ["Muʿjam Rijāl al-Ḥadīth"], "books_ar": ["معجم رجال الحديث"],
                         "stated": False, "unsaid": False}
                if item.get("link") in pages:
                    _link(added, pages[item["link"]])
                doc[field] = rows + [added]
                done += 1
            continue
        row = next((r for r in rows if (r.get("name_ar") or r.get("name")) == item["name"]
                    and r.get("books_ar") == ["معجم رجال الحديث"]), None)
        if not row:
            continue
        done += 1
        if item["do"] == "rename":
            _unlink(row)
            row.update(name=item["name_ar"], name_ar=item["name_ar"], kind="person")
            if item.get("link") in pages:
                _link(row, pages[item["link"]])
            continue
        doc[field] = [r for r in rows if r is not row]
        if item["do"] == "other side":
            across = "chain_" + ("to" if item["side"] == "from" else "from")
            if not any(_row_name(r) == _row_name(row) for r in doc.get(across) or []):
                doc.setdefault(across, []).append(row)
        elif item["do"] == "imam":
            _an_imam(doc, item["name"], item.get("imam"))
    return done


def imams_apart(doc):
    """«أبي عبد الله عليه السلام» in a list of teachers is the Imam, not a man of that kunya."""
    texts = [_flat(e.get("text_ar")) for e in doc.get("entries") or [] if e.get("book", "khoei") == "khoei"]
    blessed = {_fold(_BLESSING.sub("", n)) for t in texts for n in read(t)[0] if _BLESSING.search(n)}
    plain = {_fold(n) for t in texts for n in read(t)[0] if not _BLESSING.search(n)}
    moved = 0
    for field in ("narrated_from", "chain_from"):
        kept = []
        for row in doc.get(field) or []:
            name = _flat(row.get("name_ar"))
            bare = _BLESSING.sub("", name)
            if row.get("books_ar") == ["معجم رجال الحديث"] and _IMAM_CALLED.match(re.sub("^أبو ", "أبي ", bare)) and (
                    bare != name or (_fold(bare) in blessed and _fold(bare) not in plain)
                    or (_IMAM_NAMED.match(bare) and any(
                        re.search(re.escape(bare.split(None, 1)[-1]) + _BLESSED, t) for t in texts))):
                _an_imam(doc, name)
                moved += 1
                # «أبي الحسن» had been taken for a spelling of a man in the same list: he stays
                own = [n for n in row.get("spellings_ar") or []
                       if _fold(_BLESSING.sub("", _flat(n))) not in blessed and _fold(n) in plain]
                if own:
                    full = max(own, key=len)
                    row.update(name=full, name_ar=full, spellings_ar=[n for n in own if n != full])
                    kept.append(row)
            else:
                kept.append(row)
        if field in doc or kept:
            doc[field] = kept
    return moved


def _bare(name):
    """The name without the word of kinship before it: «ابنه محمد» and «محمد» are one row."""
    return re.sub("^" + _KIN_WORD + r"\s+", "", _flat(name))


def _one_man(stated, row, lineage):
    """Is this row, read from the same sentence, the stated man over again?"""
    if row.get("books_ar") != ["معجم رجال الحديث"]:
        return False
    a, b = (_fold(_bare(r.get("name_ar"))).split() for r in (stated, row))
    if not a or not b:
        return False
    if a[:len(b)] == b or b[:len(a)] == a:
        return True
    # «أبوه» and his father's own name
    return stated.get("name_ar") in ("أبوه", "أبيه") and " ".join(b) in lineage


def imams_read(documents, items):
    """The Imams a man heard in words no pattern reads, each with the words of the entry."""
    pages = {d["person_id"]: d for d in documents}
    count = 0
    for item in items:
        doc, imam = pages.get(item["page"]), imams.BY_ID[item["imam"]]
        if not doc or not any(item["words"] in _flat(e.get("text_ar")) for e in doc.get("entries") or []):
            raise ValueError(f"{item['page']}: the entry does not hold «{item['words']}»")
        rows = [r for r in doc.get("imams_from") or [] if r.get("name_ar") != item.get("instead_of")]
        for row in rows:
            if row.get("imam_id") == item["imam"]:
                row["_by_his_words"] = True
        if not any(r.get("imam_id") == item["imam"] for r in rows):
            rows.append({"name": imam["name_en"], "name_ar": imam["name_ar"], "kind": "imam",
                         "books": ["Muʿjam Rijāl al-Ḥadīth"], "books_ar": ["معجم رجال الحديث"],
                         "stated": True, "unsaid": False, "imam_id": item["imam"], "_by_his_words": True})
            count += 1
        doc["imams_from"] = rows
    return count


#: What the first reading wrote in English for an Imam, on the pages of the older books too.
_IMAM_IN_ENGLISH = [(re.compile(p, re.I), i) for p, i in (
    (r"^imam ali(?: \(as his scribe\))?$", "i01"), (r"^abu al-hasan al-awwal$", "i07"),
    (r"^(?:imam )?musa al-kadhim$|^musa ibn ja'far \((?:imam )?al-kadhim\)$", "i07"),
    (r"^al-reza$|^abu al-hasan al-thani$", "i08"), (r"^imam abu ja'far al-thani\b", "i09"),
    (r"^abu al-hasan the first\b|^abu al-hasan musa al-kadhim$", "i07"),
    (r"^ali b\. al-husayn \(as\)$", "i04"), (r"^abu ja'far (?:the second|ii)\b", "i09"),
    (r"^(?:imam )?ab[uū] al-[hḥ]asan (?:al-thalith|the third)\b|^abu al-hasan master of '?askar$", "i10"),
    (r"^imam al-hasan al-'askari$", "i11"),
    (r"^imam al-qa'im\b", "i12"))]


#: Words of a reading for an Imam it does not name, or for ʿAlī in a report handed down without
#: its chain («Amir al-Mu'minin» among the teachers of al-Riḍā's companions): no man to list.
_NOBODY_IN_ENGLISH = re.compile(
    r"^ali \(as\)$|^amir al-mu'min|^(?:ahadahuma \()?one of the two\b|^imams \(plural\)$|^mursal \(imam\)$"
    r"|^the (?:imams|jurist|scholar|imam of the time)\b|^al-rajul \(the imam\)$|^unspecified\b"
    r"|^one who informed him\b|^abu al-hasan \(musa\) - disputed$", re.I)


def imams_in_english(documents):
    """«al-Reza» in Latin letters among a man's teachers is the Imam, and goes to the Imams' list.
    Among his pupils it is the reading's slip: the man wrote for him, or heard from him."""
    count = 0
    for doc in documents:
        for field in ("narrated_from", "chain_from", "narrated_to", "chain_to"):
            for row in list(doc.get(field) or []):
                if row.get("name_ar") or row.get("person_id"):
                    continue
                if _NOBODY_IN_ENGLISH.match(_flat(row.get("name"))):
                    doc[field] = [r for r in doc[field] if r is not row]
                    count += 1
                    continue
                which = next((i for p, i in _IMAM_IN_ENGLISH if p.match(_flat(row.get("name")))), None)
                if not which:
                    continue
                doc[field] = [r for r in doc[field] if r is not row]
                count += 1
                held = doc.get("imams_from") or []
                if field.endswith("to") or any(r.get("imam_id") == which for r in held):
                    continue
                imam = imams.BY_ID[which]
                doc["imams_from"] = held + [dict(row, name=imam["name_en"], name_ar=imam["name_ar"],
                                                 kind="imam", imam_id=which)]
    return count


#: An Imam named in full, though in an order or a case the roster does not list. Never a kunya alone.
_IMAM_IN_FULL = {"النبي": "i00", "رسول الله": "i00", "امير المومنين": "i01", "ابو جعفر محمد بن علي الباقر": "i05",
                 "جعفر بن محمد": "i06", "موسي بن جعفر": "i07", "ابو الحسن موسي الكاظم": "i07",
                 "العبد الصالح موسي بن جعفر": "i07", "ابو ابراهيم موسي بن جعفر": "i07", "ابو ابراهيم الكاظم": "i07",
                 "ابو الحسن علي بن موسي الرضا": "i08", "الرضا علي بن موسي": "i08", "محمد بن علي الرضا": "i09",
                 "ابو الحسن علي بن محمد": "i10", "ابو محمد الحسن بن علي العسكري": "i11",
                 "ابو محمد الحسن بن علي": "i11", "الحسن بن علي بن محمد": "i11",
                 "ابو جعفر محمد بن علي بن موسي": "i09"}
_PRAISE = re.compile(r"\s*(?:[(\[](?:مرسلا|بالقراءة|In |Not )[^)\]]*[)\]]|\(?\s*(?:عليه(?:ما|م)? السلام|صلي الله عليه.*?)\s*\)?)\s*$")


def imam_rows(documents):
    """The Imams' lists read alike: a full name leads to its Imam, a kunya is written one way."""
    count = 0
    for doc in documents:
        for field in ("imams_from", "imams_to"):
            kept, at = [], {}
            for row in doc.get(field) or []:
                if not row.get("imam_id") and row.get("name_ar"):
                    plain = _fold(_MARKS.sub("", row["name_ar"]).replace("ى", "ي").replace("ؤ", "و"))
                    while _PRAISE.search(plain):
                        plain = _PRAISE.sub("", plain)
                    if plain in _IMAM_IN_FULL:
                        imam = imams.BY_ID[_IMAM_IN_FULL[plain]]
                        row = dict(row, name=imam["name_en"], name_ar=imam["name_ar"], imam_id=imam["id"])
                    elif plain in ("ابو جعفر", "ابو الحسن"):
                        row = dict(row, name={"ابو جعفر": "Abū Jaʿfar", "ابو الحسن": "Abū al-Ḥasan"}[plain],
                                   name_ar=plain.replace("ابو", "أبو"))
                key = row.get("imam_id") or row.get("name_ar") or row.get("name")
                if key in at:
                    for part in ("books", "books_ar"):
                        at[key][part] = list(dict.fromkeys([*(at[key].get(part) or []), *(row.get(part) or [])]))
                    at[key]["stated"] = bool(at[key].get("stated") or row.get("stated"))
                    count += 1
                    continue
                at[key] = row
                kept.append(row)
            if doc.get(field):
                doc[field] = kept
    return count


#: What names one Imam only, beyond _IMAM_IS; «أبو جعفر» or «أبو الحسن» alone never does.
_ONE_IMAM = {"أبو الحسن الثاني": "i08", "أبو الحسن الأخير": "i10", "أبو الحسن الهادي": "i10",
             "أبو محمد العسكري": "i11", "أبو إبراهيم موسى": "i07", "أبو جعفر الجواد": "i09"}
#: A name on the page under which the kunya he prints is already told.
_TOLD_BY = {**_MAY_BE, "أبو محمد": {"i11"}, "موسى": {"i07"}, "أبو جعفر محمد بن علي": {"i05", "i09"},
            "الرجل": {"i07", "i08", "i10", "i11"}}


def imams_heard(documents, exceptions=()):
    """An Imam in his own list of a man's teachers is on the page, whichever rule let him go.

    «روى عن أبي جعفر، وأبي عبد الله عليهما السلام»: the second was shown and the first dropped,
    since «أبي جعفر» may be two Imams. It says so by staying a name without a link. Only whom the
    man heard himself: «روى عن رجل، عن أبي عبد الله» gives none, nor does «مرفوعا».
    """
    added = 0
    read_so = {(x["page"], x["name"]): x.get("imam") for x in exceptions if "name" in x}
    by_hand = {x["page"]: x["add"] for x in exceptions if "add" in x}
    for doc in documents:
        page = doc.get("person_id")
        if doc.get("moved_to") or (page, "*") in read_so:
            continue
        if page in by_hand:
            before = len(doc.get("imams_from") or [])
            _an_imam(doc, by_hand[page])
            added += len(doc["imams_from"]) - before
        for entry in doc.get("entries") or []:
            if entry.get("book") != "khoei":
                continue
            for teacher in read(entry.get("text_ar"))[0]:
                if not _BLESSING.search(teacher):
                    continue
                name = _nominative(_BLESSING.sub("", _flat(teacher))).strip()
                if not _IMAM_CALLED.match(re.sub("^أبو ", "أبي ", name)):
                    continue
                imam = _IMAM_IS.get(name) or _ONE_IMAM.get(name) or _IMAM_IN_FULL.get(_fold(name))
                if (page, name) in read_so:
                    imam = read_so[page, name]
                    if not imam:
                        continue
                rows = doc.get("imams_from") or []
                there = {r.get("imam_id") for r in rows}
                if any(_fold(_BLESSING.sub("", _flat(r.get("name_ar")))) == _fold(name) for r in rows) \
                        or (imam in there if imam else
                            there & _TOLD_BY.get(name, set()) or name in ("موسى", "الرجل")):
                    continue
                before = len(rows)
                _an_imam(doc, name, imam)
                if len(doc["imams_from"]) > before:
                    doc["imams_from"][-1]["stated"] = not _INDEXED.search(_flat(entry.get("text_ar")))
                    added += 1
    return added


def one_name_once(documents):
    """One name, letter for letter, twice in one list and led nowhere: two spellings of its
    English («Ibn Adaynah», «Ibn Adhina») had kept «ابن أذينة» as two rows."""
    count = 0
    for doc in documents:
        for field in ("narrated_from", "narrated_to", "chain_from", "chain_to"):
            first, kept = {}, []
            for row in doc.get(field) or []:
                name = _fold(row.get("name_ar") or "")
                if len(name.split()) < 2 or row.get("person_id") or row.get("imam_id") or name not in first:
                    kept.append(row)
                    if not row.get("person_id") and not row.get("imam_id"):
                        first.setdefault(name, row)
                    continue
                for key in ("books", "books_ar", "narration_ids"):
                    if row.get(key):
                        first[name][key] = list(dict.fromkeys([*(first[name].get(key) or []), *row[key]]))
                if first[name].get("narration_ids"):
                    first[name]["narrations"] = len(first[name]["narration_ids"])
                count += 1
            if doc.get(field):
                doc[field] = kept
    return count


_KINSMAN = re.compile("^(?:عن )?(?:أبيه|أخيه|عمه|جده|خاله) (?=.+ بن )")


def _full_name(name):
    """A name with its father, by one spelling and without the kinship it was cited by, or None:
    «أخيه علي بن مهزيار» is «علي بن مهزيار». A bare «الدهقان» may be another man each time."""
    plain = re.sub(r"\bابن\b(?!$)", "بن", _flat(name).replace("الرحمان", "الرحمن"))
    plain = re.sub("^بن ", "ابن ", plain)
    plain = _KINSMAN.sub("", plain)
    return _fold(plain) if re.search(r"^(?!ابن )\S.* بن \S", plain) else None


def one_full_name_once(documents):
    """A full name twice on one side of a page is one row: the one led to a man, where only
    one man is. Where the two lead to different men both stay."""
    count = 0
    for doc in documents:
        for side in ("from", "to"):
            fields = ("narrated_" + side, "chain_" + side)
            by = {}
            for row in [r for f in fields for r in doc.get(f) or []]:
                name = None if row.get("imam_id") else _full_name(row.get("name_ar") or "")
                if name:
                    by.setdefault(name, []).append(row)
            gone = set()
            for rows in by.values():
                if len(rows) < 2 or len({r["person_id"] for r in rows if r.get("person_id")}) > 1:
                    continue
                first, led = rows[0], next((r for r in rows if r.get("person_id")), None)
                if led and not first.get("person_id"):
                    first.update({k: led[k] for k in _LINK if led.get(k)})
                if _KINSMAN.match(_flat(first.get("name_ar"))):
                    plain = next((r for r in rows if not _KINSMAN.match(_flat(r.get("name_ar")))), first)
                    first.update({k: plain[k] for k in ("name", "name_ar") if plain.get(k)})
                for row in rows[1:]:
                    _joined(first, row)
                    gone.add(id(row))
                    count += 1
            for field in fields:
                if gone and doc.get(field):
                    doc[field] = [r for r in doc[field] if id(r) not in gone]
    return count


_OBLIQUE = {"أبيه": "أبوه", "أخيه": "أخوه"}


def one_father(documents):
    """«أبيه» and «أبوه» in one list are one father, and he is written «أبوه» wherever he stands."""
    count = 0
    for doc in documents:
        for field in ("narrated_from", "narrated_to", "chain_from", "chain_to"):
            kept, first = [], {}
            for row in doc.get(field) or []:
                name = _flat(row.get("name_ar"))
                if name in _OBLIQUE or name in _OBLIQUE.values():
                    name = _OBLIQUE.get(name, name)
                    row["name_ar"] = name
                    there = first.get(name)
                    if there and (not there.get("person_id") or not row.get("person_id")
                                  or there["person_id"] == row["person_id"]):
                        if row.get("person_id") and not there.get("person_id"):
                            there.update({k: row[k] for k in _LINK if row.get(k)})
                        _joined(there, row)
                        count += 1
                        continue
                    first.setdefault(name, row)
                kept.append(row)
            if doc.get(field):
                doc[field] = kept
    return count


def _joined(first, row):
    """What the second row of one man adds to the first."""
    for key in ("books", "books_ar", "narration_ids"):
        if row.get(key):
            first[key] = list(dict.fromkeys([*(first.get(key) or []), *row[key]]))
    if first.get("narration_ids"):
        first["narrations"] = len(first["narration_ids"])


def tanqih_row_joined(documents):
    """The Tanqīḥ's name for a man al-Khoei's list already leads to is his second row, not a second man."""
    count = 0
    for doc in documents:
        if {e.get("book") for e in doc.get("entries") or []} != {"khoei"}:
            continue
        for side in ("from", "to"):
            rows = [r for f in ("narrated_" + side, "chain_" + side) for r in doc.get(f) or [] if r.get("person_id")]
            for row in [r for r in rows if r.get("books_ar") == ["تنقيح المقال"]]:
                first = next((r for r in rows if r is not row and r["person_id"] == row["person_id"]), None)
                if not first:
                    continue
                _joined(first, row)
                rows = [r for r in rows if r is not row]
                for field in ("narrated_" + side, "chain_" + side):
                    if doc.get(field):
                        doc[field] = [r for r in doc[field] if r is not row]
                count += 1
    return count


def _data(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def namesakes_put_right(documents, items):
    """A name one copy's misprint gave to another man («أبو حمزة» in the entry of Abū Ḍamra) had
    drawn other men's teachers and pupils to him: each led to the man al-Khoei heads by it."""
    pages = {d["person_id"]: d for d in documents if not d.get("moved_to")}
    count = 0
    for doc in pages.values():
        for field in ("narrated_from", "narrated_to", "chain_from", "chain_to"):
            for row in doc.get(field) or []:
                item = next((i for i in items if i["from"] == row.get("person_id") and i["to"] in pages
                             and _fold(i["name"]) == _fold(row.get("name_ar"))
                             and doc["person_id"] in i.get("only", [doc["person_id"]])), None)
                if item and item["to"] != doc["person_id"]:
                    _link(row, pages[item["to"]])
                    count += 1
    return count


def _tells_him(name):
    """Two words at least that are his own: «المفضل بن عمر», not «أبو بصير» or «أحمد»."""
    words = [w for w in _fold(name).split() if w not in ("بن", "ابو", "عبد")]
    return len(words) > 1


def one_row_a_man(documents):
    """On each side of a page a man stands once, with every book that gives him.

    A row led to his page and another led to the same page are one. So are two rows printing one
    name, where neither is led anywhere, or where one is and the name is full enough to be his.
    One name led to two men stays two rows. The first row stands: what a book says comes before
    what an index of chains shows.
    """
    count = 0
    for doc in documents:
        if doc.get("moved_to"):
            continue
        for side in ("from", "to"):
            fields = ("narrated_" + side, "chain_" + side)
            rows = [(f, r) for f in fields for r in doc.get(f) or []]
            led = {}
            for _, row in rows:
                if row.get("person_id") and row.get("name_ar"):
                    led.setdefault(_fold(row["name_ar"]), set()).add(row["person_id"])
            first, gone = {}, set()
            for _, row in rows:
                name, pid = _fold(row.get("name_ar") or ""), row.get("person_id")
                if not pid and name and len(led.get(name, ())) == 1 and _tells_him(name):
                    pid = next(iter(led[name]))
                key = pid or (name and "name " + name) or id(row)
                twin = first.setdefault(key, row)
                if twin is row:
                    continue
                spelt = [twin.get("name_ar"), *(twin.get("spellings_ar") or []),
                         row.get("name_ar"), *(row.get("spellings_ar") or [])]
                spelt = list({_fold(n): n for n in reversed(spelt) if n}.values())[::-1]
                for part in ("books", "books_ar"):
                    twin[part] = list(dict.fromkeys((twin.get(part) or []) + (row.get(part) or [])))
                if not twin.get("name_ar") and row.get("name_ar"):
                    twin.update(name=row.get("name") or row["name_ar"], name_ar=row["name_ar"])
                if len(spelt) > 1:
                    twin["spellings_ar"] = spelt
                if row.get("person_id") and not twin.get("person_id"):
                    twin.update({k: row[k] for k in _LINK if row.get(k)})
                ids = list(dict.fromkeys((twin.get("narration_ids") or []) + (row.get("narration_ids") or [])))
                most = max(twin.get("narrations") or 0, row.get("narrations") or 0, len(ids))
                if ids:
                    twin["narration_ids"] = ids
                if most:
                    twin["narrations"] = most
                gone.add(id(row))
                count += 1
            if gone:
                for field in fields:
                    if field in doc:
                        doc[field] = [r for r in doc[field] or [] if id(r) not in gone]
        doc["chain_only_count"] = len(doc.get("chain_from") or []) + len(doc.get("chain_to") or [])
    return count


def passages_off(documents, items):
    """An older book's entry printed under this man's name with the words of another man's entry."""
    wrong, count = {i["entry"] for i in items}, 0
    for doc in documents:
        entries = doc.get("entries") or []
        kept = [e for e in entries if e.get("source_key") not in wrong]
        if kept and len(kept) < len(entries):
            count += len(entries) - len(kept)
            doc["entries"] = kept
    return count


def arabic_given(documents, items):
    """A name the first reading wrote in English only, given the Arabic its entry prints.

    ``same``: the entry's Arabic name is on that side of the page already, so the English one is
    the same man over again and goes, unless it alone is led to a page.
    """
    copies = copied_entries()
    at = {e.get("source_key"): d for d in documents if not d.get("moved_to") for e in d.get("entries") or []
          if (d.get("person_id"), e.get("source_key")) not in copies}
    counts = {"given": 0, "already there": 0}
    for item in items:
        doc = at.get(item["entry"]) or {}
        fields = ("narrated_" + item["side"], "chain_" + item["side"])
        for field in fields:
            for row in list(doc.get(field) or []):
                if row.get("name") != item["name"] or row.get("name_ar"):
                    continue
                printed = [r for f in fields for r in doc.get(f) or [] if _fold(_nominative(item["ar"])) in
                           {_fold(_nominative(n)) for n in [r.get("name_ar"), *(r.get("spellings_ar") or [])] if n}]
                if printed and not row.get("person_id"):
                    doc[field] = [r for r in doc[field] if r is not row]
                    counts["already there"] += 1
                else:
                    row["name_ar"] = _nominative(item["ar"])
                    counts["given"] += 1
    return counts


def kunyas_of_imams(documents):
    """«روى عن أبي عبد الله وأبي الحسن عليهما السلام», in whichever book: the Imam, and no man of that
    kunya. Which Imam is not said where the kunya is shared. A name al-Khoei also lists without the
    blessing (al-Barqī's «أبي عبد الله», his father) stays as it is."""
    count = 0
    for doc in documents:
        if doc.get("moved_to"):
            continue
        texts, plain = [_flat(e.get("text_ar")) for e in doc.get("entries") or []], None
        for field in ("narrated_from", "chain_from"):
            for row in list(doc.get(field) or []):
                called = re.match(r"^[أا]ب[يىو] (عبد الله|جعفر|الحسن)$", _BLESSING.sub("", _flat(row.get("name_ar"))))
                if not called or row.get("kind") == "imam":
                    continue
                said = re.compile(r"رو[ىي] (?:هو )?عن [^.:\"]{0,60}?[أا]ب[يى] " + called[1] + _BLESSED)
                if not any(said.search(t) for t in texts):
                    continue
                if plain is None:
                    plain = {_fold(_nominative(n)) for e in doc["entries"] if e.get("book") == "khoei"
                             for n in read(e.get("text_ar"))[0] if not _BLESSING.search(n)}
                name = "أبو " + called[1]
                if _fold(name) in plain:
                    continue
                before = len(doc.get("imams_from") or [])
                _an_imam(doc, name)
                if len(doc["imams_from"]) > before:
                    doc["imams_from"][-1].update(books=row.get("books"), books_ar=row.get("books_ar"))
                doc[field] = [r for r in doc[field] if r is not row]
                count += 1
    return count


def imam_rows_put_right(documents, items):
    """Among the Imams: a client of one, «a man, from him», two in one row. Each settled by its words."""
    count = 0
    for doc in documents:
        for row in list(doc.get("imams_from") or []) if not doc.get("moved_to") else ():
            item = None if row.get("imam_id") else items.get(row.get("name_ar") or row.get("name"))
            if not item:
                continue
            doc["imams_from"] = [r for r in doc["imams_from"] if r is not row]
            count += 1
            if item.get("man"):
                rows = [r for f in ("narrated_from", "chain_from") for r in doc.get(f) or []]
                if not any(_row_name(r) == _row_name(row) for r in rows):
                    doc.setdefault("chain_from", []).append({**row, "kind": "person"})
            for imam in item.get("imams", ()):
                before = len(doc["imams_from"])
                known = imam in imams.BY_ID
                _an_imam(doc, imams.BY_ID[imam]["name_ar"] if known else imam, imam if known else None)
                if len(doc["imams_from"]) > before:
                    doc["imams_from"][-1].update(books=row.get("books"), books_ar=row.get("books_ar"))
    return count


def finish(documents):
    """The last pass over the pages known from al-Khoei alone, once every row is in place."""
    import book_routes                      # it reads with this module's own reader
    routes = book_routes.read_routes(documents)
    read_over = rows_corrected(documents, _data("khoei_rows_corrected_2026-12-29.json"))
    missed = names_missed_data()
    back = named_back(documents, _data("khoei_rows_older_pages_2026-12-29.json") + [
        [d["person_id"], side, name] for d in documents for e in d.get("entries") or []
        for side, names in missed.get(e.get("source_key"), {}).items() for name, _ in names])
    pages = {d["person_id"] for d in documents}
    heard = [i for i in _data("khoei_imams_read_2026-12-29.json") if i["page"] in pages]
    links = links_corrected(documents, _data("relation_link_corrections.json"))
    passages = passages_off(documents, _data("passages_of_others_2026-12-30.json"))
    counts = {**{f"names on the route to his books: {did}": n for did, n in routes.items()},
              "rows put right after reading": read_over,
              "passages of another man's entry, taken off": passages,
              "relatives by a first name, no longer led to a namesake": links["relatives"],
              "links to the wrong man, corrected": links["corrected"],
              "links to a joined page, taken to the page itself": links["followed"],
              "Imams taken out of the teachers": 0,
              "names linked to the man whose entry names him back": back["linked"],
              "links moved to him": back["moved"], "links to a name he calls shared, taken off": back["unlinked"],
              "Imams added from the reading": imams_read(documents, heard),
              "rows his sentence puts on the other side, taken off": 0,
              "teachers and pupils listed twice, made one row": 0,
              "links out of time, left as names": unlink_out_of_time(documents),
              "headings said to be shared by several men": sum(map(say_shared, documents))}
    counts["links set by the entry's words"] = links_set(documents, _data("khoei_links_set_2026-12-29.json"))
    for did, count in last_fixes(documents, _data("khoei_last_fixes_2026-12-29.json")).items():
        counts[f"rows put right at the last reading: {did}"] = count
    for did, count in last_fixes(documents, _data("khoei_tanqih_rows_2026-12-30.json")).items():
        counts[f"rows read against the Tanqīḥ's own text: {did}"] = count
    for did, count in last_fixes(documents, _data("older_tanqih_rows_2026-12-30.json"), "تنقيح المقال").items():
        counts[f"older pages' rows read against the Tanqīḥ's own text: {did}"] = count
    for did, count in last_fixes(documents, _data("older_rows_fixed_2026-12-30.json")).items():
        counts[f"older pages' rows put right one by one: {did}"] = count
    held = {d["person_id"]: list(d.get("names_ar") or []) for d in documents if not d.get("moved_to")}
    counts["other men's names taken off «also named»"] = others_names_off(documents)
    counts["remarks and spelling notes taken off «also named»"] = remarks_off(documents)
    counts["a relative listed by kinship and by name, made one row"] = relatives_once(
        documents, _data("older_rows_fixed_2026-12-30.json"))
    counts["a relative's name among his own, taken off"] = relatives_names_off(
        documents, _data("names_of_relatives_2026-12-30.json"))
    counts["names taken off, taken off the page's own list and the search too"] = names_off_everywhere(
        documents, held, _data("names_awaiting_approval_2026-12-30.json"))
    counts["rows under two men's names, made two"] = two_men_apart(documents, _data("rows_of_two_men_2026-12-30.json"))
    counts["bare names no longer taken for one fuller name of several"] = bare_names_apart(documents)
    counts["names put in their own case, and spellings another row holds taken off"] = names_tidied(documents)
    joined = joined_entries()
    for doc in documents:
        for row in (r for f in ("narrated_from", "narrated_to") for r in doc.get(f) or []):
            for kin, english in KIN_SAID.values():
                if row.get("name") == kin:
                    row.update(name=english, name_ar=kin)
        entries = doc.get("entries") or []
        counts["one man listed twice, made one row"] = counts.get("one man listed twice, made one row", 0) \
            + same_man_once(doc, any(e.get("source_key") in joined or e.get("source_key") in missed for e in entries))
        if any(e.get("book") == "khoei" for e in entries):
            counts["Imams taken out of the teachers"] += imams_apart(doc)
        if {e.get("book") for e in entries} != {"khoei"} or any(
                shared_by_many(e.get("text_ar")) for e in entries):
            continue
        said = {"from": set(), "to": set()}
        for entry in entries:
            teachers, students, _ = read(entry.get("text_ar"))
            said["from"] |= {_fold(n) for n in teachers}
            said["to"] |= {_fold(n) for n in students}
        for side, other in (("from", "to"), ("to", "from")):
            rows = doc.get("chain_" + side) or []
            # rows out of the served chains carry no book: those are the narrations themselves
            kept = [r for r in rows if not r.get("books") or _row_name(r) in said[side]
                    or _row_name(r) not in said[other]]
            counts["rows his sentence puts on the other side, taken off"] += len(rows) - len(kept)
            doc["chain_" + side] = kept
        for field in ("narrated_from", "narrated_to", "chain_from", "chain_to"):
            if field in doc:             # «سعدان بن», «مروان بن»: the first reading broke off
                doc[field] = [r for r in doc[field] or [] if not CUT_OFF.search(_flat(r.get("name_ar")))]
        counts["teachers and pupils listed twice, made one row"] += one_row_each(doc)
        doc["chain_only_count"] = len(doc.get("chain_from") or []) + len(doc.get("chain_to") or [])
    counts["Imams written in English among the teachers, put with the Imams"] = imams_in_english(documents)
    counts["Imams in his list of teachers that no row showed, added"] = imams_heard(
        documents, _data("imams_heard_exceptions_2026-12-30.json"))
    counts["names printed twice in one list, made one row"] = one_name_once(documents)
    counts["full names printed twice on one side, made one row"] = one_full_name_once(documents)
    counts["fathers written two ways, made one row"] = one_father(documents)
    counts["the Tanqīḥ's second row for a man already linked, joined to the first"] = tanqih_row_joined(documents)
    counts["names a misprint led to another man, put right"] = namesakes_put_right(
        documents, _data("wrong_namesakes_2026-12-30.json"))
    counts["Imams by their kunya among the teachers, put with the Imams"] = kunyas_of_imams(documents)
    counts["rows among the Imams that were not one Imam, put right"] = imam_rows_put_right(
        documents, _data("imam_rows_put_right_2026-12-30.json")["rows"])
    for did, count in arabic_given(documents, _data("english_names_2026-12-30.json")).items():
        counts[f"names read in English only, their Arabic {did}"] = count
    counts["a man on one side of a page twice, made one row"] = one_row_a_man(documents)
    # read on the pages as served, so after every pass above
    for name in ("older_rows_fixed_2026-12-31.json", "older_rows_fixed_2027-01-01.json"):
        for did, count in last_fixes(documents, _data(name), shown=True).items():
            label = f"older pages' English rows put right: {did}"
            counts[label] = counts.get(label, 0) + count
    return counts
