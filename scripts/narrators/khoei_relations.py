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
_SLIPS = (("هاشم بن بريد: روى الشيخ عن علي", "هاشم بن بريد: روى عن علي"),)
UNNAMED = re.compile(r"^(?:رجل|رجال|بعض|عدة|جماعة|غير|من\s|عمن|ممن|شيخ\s+من|شيخه|جمع|أحد|واحد|كثير(?! بن)|آخر|غلام|"
                     r"مولى\s+له|امرأة|رسول|النبي|أصحاب|جماعات|جميع|هذا|ذلك|ما\s|(?:ها|هم|هما|كتاب|مشايخ|خلق|سائر|فلان|فضلاء|علماء|أكثر|جملة|تلامذ\S*|أثنى|مترضيا|سورة|بعنوان|تأتي|أنه|الرجلين|على|كل|الثقة|سجستان|احدة|رى|الرحمان)(?:\s|$))")
#: Words opening with a wāw that is their own; any other is «and».
_WAW = re.compile(r"^و(?:هب|هيب|هبان|كيل|كيله|اسط|لاء|اصل|ائل|رد|ردان|كيع|ضاح|راق|اقد|ليد|الد|الده|لاد|ابصة|زير|شيكة|لد|رقاء|رقة|ثاب|داعة|حشي|آله)$")
#: «ابنه محمد» names him and is kept as printed; «أبيه» alone does not.
KIN = re.compile(r"^(?:(?:ابن (?:أخي|أخت|عم)|ابن|أخي|عم|أم|أبي|خال|جد|زوج)ها|ابن عم ل.*|أبيه|أبوه|أخيه|أخوه|عمه|جده|خاله|أمه|جدته|عمته|ابنه|ابنته|ابن أخيه|ابن أخته|ابن عمه|"
                 r"أبويه|آبائه|زوجته|مولاه|أخته|ابناه|بنوه|ولده|سبطه|حفيده|ابن ابنه|والده|أبي|جدي)$")
KIN_SAID = {"أبيه": ("أبوه", "His father"), "جده": ("جده", "His grandfather"), "عمه": ("عمه", "His uncle"),
            "أخيه": ("أخوه", "His brother"), "خاله": ("خاله", "His maternal uncle"), "ابنه": ("ابنه", "His son"),
            "أبيها": ("أبوها", "Her father"), "عمها": ("عمها", "Her uncle"), "ابنها": ("ابنها", "Her son")}
KIN_SAID.update({his: (his, en) for his, en in list(KIN_SAID.values())})
STOPS = re.compile(r"^(?:رو[ىيت]|في|عن|قال|ذكر|هو|كان|لم|لا|قد|كذا|فيه|كتاب|باب|الحديث|الجزء|له|عد|عنه|هي|تقدم|يأتي|حدث|أجاز|"
                   r"غيره|غيرهم|غيرهما|أخرى|صرح|رأى|توفي|مات|ل[هم]|الكافي|التهذيب|الاستبصار|الفقيه|الوافي|الوسائل|"
                   r"كذلك|أيضا|بعد|تارة|عنهم|عنهما|إلى|منهم|من\b)")


def _flat(text):
    return " ".join(_MARKS.sub("", text or "").split())


def _listed(rest):
    """The names in a list that has just opened, as far as it runs."""
    sentence = re.split(r"[.؛:\"«»\[]", rest, maxsplit=1)[0]
    # a bracket is another copy's reading, or a blessing on an Imam: neither is his name
    sentence = re.sub(r"\([^)]*\)?", " ", sentence)
    names = []
    for i, part in enumerate(sentence.split("،")):
        part = " ".join(part.split())
        if not part:
            break
        if i:
            if not part.startswith("و"):
                break
            part = re.sub(r"^عن\s+", "", part[1:].strip())
        if STOPS.match(part):
            break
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
    pages keep apart from what a book says of a man. An entry he calls shared between several
    men is not read: its teachers are not one man's.
    """
    flat = _flat(text)
    if "مشترك" in flat:
        return [], []
    listed = re.search(r"وقع (?:بهذا العنوان|بعنوان|في (?:إ|ا)سناد)", flat)
    teachers, students, _ = read(text)
    cut = read(flat[:listed.start()])[:2] if listed else (teachers, students)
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


def read(text):
    """(teachers, students, left out) that this entry states, each as al-Khoei prints it."""
    text = _own_words(_flat(text)).split("أقول")[0]
    for slip, meant in _SLIPS:
        text = text.replace(slip, meant)
    # «روى عن جعفر عن أبيه عليهما السلام» is al-Ṣādiq from his father
    text = re.sub(r"(عن )جعفر(?=،? عن (?:أبيه|آبائه)،? علي?ه(?:ما|م)? السلام)", r"\1جعفر بن محمد عليه السلام", text)
    text = re.sub(r"\(\s*(عليه(?:ما|م)? السلام)\s*\)", r"\1", text)     # an Imam's blessing is kept
    text = re.sub(r"(?<![،.:])\s+(و?رو[ىيت] عنها?\s)", r"، \1", text)        # «X وروى عنه Y», no comma
    against = " ".join(re.findall(r"بدل\s+([^.،]{2,60})", text))
    found = {"عن": [], "عنه": []}
    left = []
    said = list(SAID.finditer(text))
    if len(said) > 1 and all(m.group(1) == "عن" for m in said) and not re.search(r"عنه", text):
        # «روى عن أبي حمزة … وروى عن ابن سنان، وابن محبوب» and no «عنه» anywhere: the second is
        # his pupils with the hāʾ lost in print (ʿAnbasa, al-Naḥḥās). The book does not say which.
        said = said[:1]
    lists = [("عن" if m.group(1) == "عن" else "عنه", _listed(text[m.end():])) for m in said]
    for m in SAID_BEFORE.finditer(text):
        nearest = re.split(r"(?<!\S)عن\s", m.group(1))[-1].strip(" ،")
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
    for row in rows:
        if title in row["books"] and (
                all(names_him(row["name"], text) == "absent" for text in texts)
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


def one_row_each(doc):
    """A man al-Khoei states as teacher or pupil is not listed again from the chains.

    The first reading spelled him in Latin or with «أبي», and the two never met. The stated row
    stays, with the other's books, link and narrations.
    """
    merged = 0
    for side in ("from", "to"):
        kept = []
        for row in doc.get("chain_" + side) or []:
            # a bare word («أحمد») is one man's name only where both rows lead to one page
            twin = next((r for r in doc.get("narrated_" + side) or [] if _same_row(r, row)), None)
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


def say_shared(doc):
    """Say on a page headed by a name several men share that it is one, in al-Khoei's terms."""
    entries = doc.get("entries") or []
    text = entries[0].get("text_ar") or "" if len(entries) == 1 else ""
    said = re.search(r"[^.]*مشترك[^.]*(?:\.|$)", text)
    if not said or entries[0].get("book") != "khoei" or doc.get("display_ar") == "أبو بصير":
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
            if "مشترك" in text and doc.get("display_ar") != "أبو بصير":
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


def imams_read(documents, items):
    """The Imams a man heard in words no pattern reads, each with the words of the entry."""
    pages = {d["person_id"]: d for d in documents}
    count = 0
    for item in items:
        doc, imam = pages.get(item["page"]), imams.BY_ID[item["imam"]]
        if not doc or not any(item["words"] in _flat(e.get("text_ar")) for e in doc.get("entries") or []):
            raise ValueError(f"{item['page']}: the entry does not hold «{item['words']}»")
        rows = [r for r in doc.get("imams_from") or [] if r.get("name_ar") != item.get("instead_of")]
        if not any(r.get("imam_id") == item["imam"] for r in rows):
            rows.append({"name": imam["name_en"], "name_ar": imam["name_ar"], "kind": "imam",
                         "books": ["Muʿjam Rijāl al-Ḥadīth"], "books_ar": ["معجم رجال الحديث"],
                         "stated": True, "unsaid": False, "imam_id": item["imam"]})
            count += 1
        doc["imams_from"] = rows
    return count


def _data(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def finish(documents):
    """The last pass over the pages known from al-Khoei alone, once every row is in place."""
    back = named_back(documents, _data("khoei_rows_older_pages_2026-12-29.json"))
    pages = {d["person_id"] for d in documents}
    heard = [i for i in _data("khoei_imams_read_2026-12-29.json") if i["page"] in pages]
    counts = {"names linked to the man whose entry names him back": back["linked"],
              "links moved to him": back["moved"], "links to a name he calls shared, taken off": back["unlinked"],
              "Imams added from the reading": imams_read(documents, heard),
              "rows his sentence puts on the other side, taken off": 0,
              "teachers and pupils listed twice, made one row": 0,
              "links out of time, left as names": unlink_out_of_time(documents),
              "headings said to be shared by several men": sum(map(say_shared, documents))}
    for doc in documents:
        for row in (r for f in ("narrated_from", "narrated_to") for r in doc.get(f) or []):
            for kin, english in KIN_SAID.values():
                if row.get("name") == kin:
                    row.update(name=english, name_ar=kin)
        entries = doc.get("entries") or []
        if {e.get("book") for e in entries} != {"khoei"} or any(
                "مشترك" in (e.get("text_ar") or "") for e in entries):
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
        counts["teachers and pupils listed twice, made one row"] += one_row_each(doc)
        doc["chain_only_count"] = len(doc.get("chain_from") or []) + len(doc.get("chain_to") or [])
    return counts
