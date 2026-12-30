#!/usr/bin/env python3
"""The last reading of a narrator's teachers and pupils, once every page is built.

Three things are settled here that no single page can settle on its own, because each needs
the other men's pages, the served chains, or both.

1. **Who a short name is.** «ربعي», «فضالة», «ابن فضال» name nobody in particular, so the join
   leaves them as text, and the same man then stands twice in a list: once linked, once as the
   bare word an index printed. Read against this man's own company — the men his other rows
   already reach and the men the served chains put beside him — a short name usually fits
   exactly one of them. When it does, it is linked to him and folded into his row; when it fits
   two, or none, it is left as the book printed it.

2. **Who cannot have met.** A pupil who died a century and more after his teacher, or three
   Imams' generations away, did not hear from him: al-Ṣadūq (d. 381) is not Ḥammād b. ʿĪsā's
   (d. 209) pupil, whatever an index's summary of a chain implies. An index row of that kind
   is dropped; a book's own statement keeps its words and loses only the link, because the
   name it prints may mean another man of that name.

3. **Which way round.** An index row the served chains contradict outright — the man the
   index calls a pupil stands as the teacher in every chain they share, three times or more —
   is moved to the other list.

4. **What no entry says.** The «named with him, but not in the entry we hold» rows either
   move to the isnād list, where the served chains confirm them, or are not printed.

Nothing here touches the fourteen; their rows are settled elsewhere.
"""
import glob
import json
import os
import re
from collections import Counter, defaultdict

from narrator_schema import normalize_arabic

STATS = Counter()

SIDES = {"narrated_from": "from", "chain_from": "from", "unsaid_from": "from",
         "narrated_to": "to", "chain_to": "to", "unsaid_to": "to"}
OTHER = {"narrated_from": "narrated_to", "narrated_to": "narrated_from",
         "chain_from": "chain_to", "chain_to": "chain_from",
         "unsaid_from": "unsaid_to", "unsaid_to": "unsaid_from"}

IMAM_ORDER = ["the Prophet", "ʿAlī", "al-Ḥasan", "al-Ḥusayn", "al-Sajjād", "al-Bāqir",
              "al-Ṣādiq", "al-Kāẓim", "al-Riḍā", "al-Jawād", "al-Hādī", "al-ʿAskarī", "the Mahdī"]

#: Words that join a name and say nothing about whose it is.
_GLUE = {"بن", "ابن", "بنت", "ابو", "ابي", "ابا", "ام", "عبد"}
#: «ابنه محمد», «أخيه الحسين»: a man named by his kinship to someone, whom no name resolves.
_KIN = {"ابنه", "اخيه", "ابيه", "جده", "عمه", "خاله", "امه", "ابنته", "اخته", "زوجته",
        "غلامه", "مولاه", "ابنيه", "اخوه", "ابوه", "عمه"}

#: A pupil cannot outlive his teacher by more than this and have heard from him as a man.
#: Ibn Shammūn, who lived to 114, outlived al-Kāẓim by 75 years.
MOST_YEARS_APART = 110
#: The year each Imam died: the books place a man by the Imams he kept company with, and the
#: Imams are not evenly spaced — al-Riḍā (203) and al-ʿAskarī (260) are 57 years apart, so
#: three Imams on, Saʿd b. ʿAbd Allāh still heard from Ibrāhīm b. Hāshim. Distances are
#: measured in these years, not in Imams. The twelfth's is taken as the Lesser Occultation's end.
IMAM_DIED = [11, 40, 50, 61, 95, 114, 148, 183, 203, 220, 254, 260, 329]
#: A pupil whose first Imam died this many years after his teacher's last did not hear from
#: him: ʿAlī (40) is not Ḥammād b. ʿĪsā's (al-Ṣādiq, 148) teacher, 108 years on. These
#: govern the Imam rows (index_people.out_of_reach), where the Imam's own dates are certain.
PUPIL_TOO_LATE = 90
#: A teacher whose first Imam died this many years after his pupil's last is too late to have
#: taught him: al-Faḍl b. Shādhān (al-Hādī, 254) did not teach Shuʿayb al-ʿAqarqūfī (al-Kāẓim, 183).
TEACHER_TOO_LATE = 60
#: Between two ordinary men the Imams a page files each under are the weaker evidence: a
#: man is often filed under one Imam of a long career (al-Khashshāb under al-ʿAskarī alone),
#: or under the wrong one (al-Haytham b. Abī Masrūq under al-Bāqir), and the reading audit
#: upheld five pairings that the 90/60 margins ruled out. Their own death years decide when
#: both are known; the Imams only at margins no misfiling explains.
MEN_PUPIL_TOO_LATE = 150
MEN_TEACHER_TOO_LATE = 150
#: How many steps the served chains must hold one way, and none the other, to overrule an
#: index's direction.
OVERRULE = 3


# --- the words of a name ---------------------------------------------------------------

from functools import lru_cache


@lru_cache(maxsize=200_000)
def _words(name):
    return tuple(_words_uncached(name))


def words(name):
    return list(_words(name or ""))


def _words_uncached(name):
    """«الحسن بن علي بن فضال» → ['حسن', 'بن', 'علي', 'بن', 'فضال']: folded, «ابن» as «بن»,
    the article off, brackets and blessings gone."""
    name = re.sub(r"\([^()]*\)", " ", name or "")
    out = []
    for word in normalize_arabic(name).split():
        word = "بن" if word == "ابن" else word
        if word.startswith("ال") and len(word) > 3:
            word = word[2:]
        out.append(word)
    return out


def _arabic(row):
    """The row's Arabic name, or None — also for a man named only by kinship («ابنه محمد»),
    which no placement may read as a name."""
    for name in (row.get("name_ar"), row.get("name")):
        if name and re.search(r"[؀-ۿ]", name):
            return None if set(normalize_arabic(name).split()) & _KIN else name
    return None


def fits(short, full):
    """Whether a short name is a fair way to write a fuller one.

    «ربعي» fits «ربعي بن عبد الله بن الجارود»; «ابن فضال» fits «الحسن بن علي بن فضال»; «الحلبي»
    fits «عبيد الله بن علي الحلبي»; «إبراهيم عمر اليماني» fits «إبراهيم بن عمر اليماني». The
    short name's own words must all stand in the full one, in order, and its first word must
    be one the full name could be cited by: the ism, a kunya, a «بن X» that is his, or a nisba.
    """
    s, f = words(short), words(full)
    if not s or not f or len(s) > len(f):
        return False
    core = [w for w in s if w not in ("بن",)]
    full_core = [w for w in f if w != "بن"]
    position = 0
    for word in core:
        try:
            position = full_core.index(word, position) + 1
        except ValueError:
            return False
    if s[0] == "بن":                       # «ابن فضال»: a «بن X» of his
        return any(f[i] == "بن" and f[i + 1:i + 1 + len(s) - 1] == s[1:] for i in range(len(f)))
    if s[0] in ("ابو", "ابي", "ابا"):        # a kunya must be his kunya, not a word inside
        return f[:len(s)] == s
    if len(core) == 1:
        # one word: his ism, or his last word (a nisba or the name he is known by) — but not
        # the tail of a kunya or a nasab: «ضريس» is not ʿAbd al-Malik b. Aʿyan «أبو الضريس»
        if core[0] == full_core[0]:
            return True
        return core[0] == f[-1] and (len(f) < 2 or f[-2] not in _GLUE)
    if "بن" in s:
        # «X بن Y» makes Y his father: the nasab as written must be the start of his, and
        # only what follows it may skip ahead — «الحسين بن حماد» is not al-Ḥusayn b. Saʿīd
        # b. Ḥammād, whose grandfather Ḥammād was.
        last = len(s) - 1 - s[::-1].index("بن")
        head = s[:last + 2]
        if f[:len(head)] != head:
            return False
        rest, position = s[last + 2:], len(head)
        for word in rest:
            try:
                position = f.index(word, position) + 1
            except ValueError:
                return False
        return True
    return core[0] == full_core[0] or f[:1] == ["بن"]


_ALL_WORDS = {}


def _all_words(doc):
    """Every word of every name he goes by, once per man: a cheap first test before fits()."""
    pid = doc.get("person_id")
    if pid not in _ALL_WORDS:
        _ALL_WORDS[pid] = {w for n in _names_of(doc) for w in words(n)}
    return _ALL_WORDS[pid]


#: «صفوان بن يحيى بياع السابري ومحمد بن سنان وزكريا ابن آدم»: a chapter of al-Kashshī on three men
_AND_ANOTHER = re.compile(r"(?<!بن)(?<!أبو)(?<!أبي)(?<!ابو)(?<!ابي)\s+و(?=\S{3,}\s+ا?بن\s)")


def _his_alone(name):
    return _AND_ANOTHER.split(name, maxsplit=1)[0] if name else name


def _names_of(doc):
    """His headings and kunyas, and those aliases that can only be his.

    An alias that is a plain nasab must begin with his own ism and father: Muḥammad b. Aḥmad
    b. Yaḥyā's aliases hold «أحمد بن محمد» and «محمد بن يحيى», which are other men's nasabs,
    and three rows of al-Sindī b. al-Rabīʿ's pupils were folded into him on them. A kunya, a
    laqab or an «ابن X» — «أبو سمينة», «الأعمش», «ابن فضال» — is kept as it is.
    """
    pid = doc.get("person_id")
    if pid in _NAMES:
        return _NAMES[pid]
    own = [_his_alone(n) for n in [doc.get("display_ar")] + list(doc.get("headings_ar") or [])] \
        + list(doc.get("kunyahs_ar") or [])
    stems = {tuple(words(n)[:3]) for n in own if n and len(words(n)) >= 3 and words(n)[1] == "بن"}
    names = list(own)
    for alias in map(_his_alone, doc.get("names_ar") or []):
        w = words(alias)
        if len(w) >= 3 and w[1] == "بن" and tuple(w[:3]) not in stems:
            continue
        names.append(alias)
    _NAMES[pid] = [n for n in dict.fromkeys(names) if n]
    return _NAMES[pid]


_NAMES = {}


# --- dates -----------------------------------------------------------------------------

def dated_by(life):
    """The Imams that place him in time: those the books list him under, but one of the books
    itself calls a mistake (al-Ṭūsī of Abū Mikhnaf under ʿAlī) is shown and not counted."""
    life = life or {}
    named, rejected = life.get("imams") or [], set(life.get("imams_rejected") or [])
    return [i for i in named if i not in rejected] or named


def _span(doc):
    """(year his first Imam died, year his last died), and the year he died himself."""
    life = (doc or {}).get("life") or {}
    order = [IMAM_ORDER.index(i) for i in dated_by(life) if i in IMAM_ORDER]
    years = (IMAM_DIED[min(order)], IMAM_DIED[max(order)]) if order else None
    return years, life.get("died")


def cannot_have_heard(teacher, pupil):
    """True when the dates the pages hold rule out one hearing from the other."""
    (t_years, t_died), (p_years, p_died) = _span(teacher), _span(pupil)
    if t_died and p_died and (p_died - t_died > MOST_YEARS_APART
                              or t_died - p_died > MOST_YEARS_APART):
        return True
    if t_died and p_died:
        return False                    # both deaths known and within reach: settled
    # One death year against the other's Imams: al-Ṭūsī (d. 460) is not the pupil of a man
    # last filed under al-Hādī (254). A man rarely outlives his last Imam by more than sixty
    # years, and a pupil his teacher by more than ninety, so 150 is safe.
    if p_died and t_years and p_died - t_years[1] > 150:
        return True
    if t_died and p_years and p_years[0] - t_died > 120:
        return True
    if t_years and p_years and (p_years[0] - t_years[1] > MEN_PUPIL_TOO_LATE
                                or t_years[0] - p_years[1] > MEN_TEACHER_TOO_LATE):
        return True
    return False


def teacher_after_pupil(teacher, pupil):
    """True when the dates put the 'teacher' clearly after the 'pupil'."""
    (t_years, t_died), (p_years, p_died) = _span(teacher), _span(pupil)
    if t_years and p_years and t_years[0] > p_years[1]:
        return True
    return bool(t_died and p_died and t_died - p_died > 40)


# --- the passes ------------------------------------------------------------------------

def _link(row, man):
    row["person_id"] = man["person_id"]
    if man.get("slug"):
        row["slug"] = man["slug"]
    for field in ("display_ar", "display_en"):
        if man.get(field):
            row[field] = man[field]


def _unlink(row):
    for key in ("person_id", "slug", "display_ar", "display_en", "settled_by", "narrations",
                "narration_ids"):
        row.pop(key, None)


def _fold(rows):
    """One row per man in a list, the first keeping its place and taking the others' books."""
    out, seen = [], {}
    for row in rows:
        pid = row.get("person_id")
        if pid and pid in seen:
            kept = seen[pid]
            for field in ("books", "books_ar"):
                for book in row.get(field) or []:
                    if book not in kept.setdefault(field, []):
                        kept[field].append(book)
            if row.get("narration_ids"):
                kept["narration_ids"] = sorted(set(kept.get("narration_ids") or [])
                                               | set(row["narration_ids"]))
                kept["narrations"] = len(kept["narration_ids"])
            elif row.get("narrations") and not kept.get("narrations"):
                kept["narrations"] = row["narrations"]
            kept["stated"] = kept.get("stated") or row.get("stated")
            spellings = kept.setdefault("spellings_ar", [])
            for name in (_arabic(kept), _arabic(row)):
                if name and name not in spellings:
                    spellings.append(name)
            STATS["rows folded into the same man's row"] += 1
            continue
        if pid:
            seen[pid] = row
        out.append(row)
    return out


def his_company(doc, beside):
    """The men he is known to stand with: those his rows already reach, and the served chains'."""
    company = {row.get("person_id") for field in SIDES for row in doc.get(field) or []
               if row.get("person_id")}
    company |= set((beside or {}).get("beside") or {})
    company.discard(doc.get("person_id"))
    return {pid for pid in company if pid and not pid.startswith("i")}


#: A namesake outside his company this much more cited than the one inside it is who a
#: reader takes the short name for, and the company's man is not a safe guess.
FAMOUS = 10


def bearers_by_word(documents):
    """First word of a name → the men who have it among their names, for famous_namesake."""
    out = {}
    for doc in documents:
        if (doc.get("kind") or "") == "imam":
            continue
        for word in _all_words(doc):
            out.setdefault(word, []).append(doc)
    return out


#: Isms too common to name anyone alone.
COMMON_ISMS = {"احمد", "محمد", "علي", "حسن", "حسين", "جعفر", "ابراهيم", "موسي", "اسحاق",
               "اسماعيل", "عبد", "عمر", "عثمان", "يحيي", "يعقوب", "يوسف", "سليمان", "داود",
               "عيسي", "هارون", "سعد", "سعيد", "خالد", "زياد", "عباس", "قاسم", "فضل", "حسن",
               "عمرو", "مالك", "حمزه", "حماد", "عبد الله", "عبيد", "منصور", "يونس", "صالح"}
#: How many well-cited men must answer to a name before it needs the chains' confirmation.
CITED = 20


def shared_name(name, bearers):
    core = [w for w in words(name) if w not in _GLUE]
    holders = [other for other in bearers.get(core[-1], [])
               if (other.get("chain_count") or 0) >= CITED
               and any(fits(name, full) for full in _names_of(other))]
    return len(holders) >= 2


def famous_namesake(name, chosen, bearers):
    core = [w for w in words(name) if w not in _GLUE]
    mine = chosen.get("chain_count") or 0
    for other in bearers.get(core[-1], []):
        if other is chosen or (other.get("chain_count") or 0) < max(50, FAMOUS * max(mine, 1)):
            continue
        if any(fits(name, full) for full in _names_of(other)):
            return True
    return False


def place_short_names(doc, beside, by_id, bearers=None):
    """Link each unlinked name that fits exactly one man of his company, then fold."""
    bearers = bearers or {}
    company = [by_id[pid] for pid in his_company(doc, beside) if pid in by_id]
    own = set(words(doc.get("display_ar")))
    for field in SIDES:
        rows = doc.get(field) or []
        changed = False
        for row in rows:
            if row.get("person_id") or row.get("kind") == "imam":
                continue
            name = _arabic(row)
            if not name or not [w for w in words(name) if w not in _GLUE]:
                continue
            if words(name) == list(own):
                continue
            core = [w for w in words(name) if w not in _GLUE]
            if len(core) == 1 and len(words(name)) == 1 and core[0] in COMMON_ISMS:
                STATS["a bare common ism, left"] += 1     # «أحمد» names nobody
                continue
            first = core[0]
            who = {man["person_id"] for man in company
                   if first in _all_words(man)
                   and any(fits(name, full) for full in _names_of(man))}
            if len(who) == 1 and famous_namesake(name, by_id[next(iter(who))], bearers):
                # «ابن أبي عمير» in ʿAlī b. al-Ḥakam's list: the only one of his company it
                # fits is Abū Hārūn al-Makfūf, Mūsā b. Abī ʿUmayr; a reader means Muḥammad.
                STATS["short names a famous namesake outside his company also fits, left"] += 1
            elif len(who) == 1 and shared_name(name, bearers) \
                    and ((beside or {}).get("beside") or {}).get(next(iter(who)), 0) < CONFIRMED:
                # «أحمد بن محمد» is Ibn ʿĪsā, al-Barqī, al-Bazanṭī…: one of them being in his
                # company is not enough; the chains must stand the two together as well
                STATS["a name several cited men bear, not confirmed by the chains, left"] += 1
            elif len(who) == 1:
                _link(row, by_id[who.pop()])
                row["settled_by"] = "company"
                held = ((beside or {}).get("ids") or {}).get(row["person_id"]) or []
                if held and not row.get("narration_ids"):
                    row["narration_ids"], row["narrations"] = held, len(held)
                STATS["short names placed by the company he keeps"] += 1
                changed = True
            elif len(who) > 1:
                # Two men of his company fit. One already on this list is the one meant —
                # the folded «حميد» beside an identified Ḥumayd b. Ziyād — and failing that,
                # one the chains put beside him far more often than the other: Samāʿa's
                # «أبو بصير» is the one he stands with 150 times.
                on_list = {r.get("person_id") for r in rows if r.get("person_id")} & who
                shared = (beside or {}).get("beside") or {}
                ranked = sorted(who, key=lambda q: -shared.get(q, 0))
                if len(on_list) == 1:
                    pick = on_list.pop()
                    STATS["names two men fit, given to the one already on the list"] += 1
                elif shared.get(ranked[0], 0) >= 5 and \
                        shared.get(ranked[0], 0) >= 5 * max(shared.get(ranked[1], 0), 1):
                    pick = ranked[0]
                    STATS["names two men fit, given to the one the chains stand him with"] += 1
                else:
                    STATS["short names that fit two men of his company, left"] += 1
                    continue
                _link(row, by_id[pick])
                row["settled_by"] = "company"
                held = ((beside or {}).get("ids") or {}).get(pick) or []
                if held and not row.get("narration_ids"):
                    row["narration_ids"], row["narrations"] = held, len(held)
                changed = True
        if changed:
            doc[field] = _fold(rows)


def _one_letter_apart(a, b):
    """«ناحية»/«ناجية», «محمد بو يوسف»/«محمد بن يوسف»: one letter substituted, added or lost."""
    if a == b or abs(len(a) - len(b)) > 1 or min(len(a), len(b)) < 4:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def fold_misspellings(doc):
    """A bare name one letter off a man already on the same list is that man, misprinted.

    Not on a page al-Khoei alone fills: his index of a name sets down both «الحسن بن أحمد» and
    «محسن بن أحمد», «عمار بن مروان» and «عمارة بن مروان», because the chains have both.
    """
    if {e.get("book") for e in doc.get("entries") or []} == {"khoei"}:
        return
    for field in SIDES:
        rows = doc.get(field) or []
        linked = [r for r in rows if r.get("person_id")]
        changed = False
        for row in rows:
            if row.get("person_id") or not _arabic(row):
                continue
            mine = " ".join(words(_arabic(row)))
            for other in linked:
                spellings = [other.get("name"), other.get("name_ar"), other.get("display_ar")] \
                    + list(other.get("spellings_ar") or [])
                if any(n and re.search(r"[؀-ۿ]", n) and _one_letter_apart(mine, " ".join(words(n)))
                       for n in spellings):
                    row["person_id"] = other["person_id"]
                    STATS["misprints of a man already on the list, folded"] += 1
                    changed = True
                    break
        if changed:
            doc[field] = _fold(rows)


def place_the_only_bearer(doc, by_id, bearers):
    """A name of two words or more that only one man of the whole index answers to.

    The join does this already, but on the name as printed, so «قاسم بن سليمان» missed
    «القاسم بن سليمان» over the article. Read through fits() it reaches him; the dates must
    not rule him out.
    """
    for field, side in SIDES.items():
        rows = doc.get(field) or []
        changed = False
        for row in rows:
            name = _arabic(row)
            if row.get("person_id") or not name or row.get("kind") == "imam":
                continue
            core = [w for w in words(name) if w not in _GLUE]
            if len(core) < 2:
                continue
            fitting = {other["person_id"] for other in bearers.get(core[-1], [])
                       if other is not doc and any(fits(name, full) for full in _names_of(other))}
            if len(fitting) != 1:
                continue
            man = by_id[fitting.pop()]
            teacher, pupil = (man, doc) if side == "from" else (doc, man)
            if cannot_have_heard(teacher, pupil):
                continue
            _link(row, man)
            row["settled_by"] = "only bearer"
            STATS["names only one man of the index answers to, placed"] += 1
            changed = True
        if changed:
            doc[field] = _fold(rows)


def check_dates(doc, by_id, beside):
    """Drop index rows the dates rule out, unlink a book's own, and turn round the reversed."""
    before = (beside or {}).get("before") or {}     # men printed before him: his pupils
    after = (beside or {}).get("after") or {}       # men printed after him: his teachers
    moves = {field: [] for field in SIDES}
    for field, side in SIDES.items():
        kept = []
        for row in doc.get(field) or []:
            man = by_id.get(row.get("person_id"))
            if not man or row.get("kind") == "chain":
                kept.append(row)
                continue
            teacher, pupil = (man, doc) if side == "from" else (doc, man)
            pid = man["person_id"]
            index_row = not field.startswith("narrated")
            # the served chains overrule an index's direction outright
            this_way = after.get(pid, 0) if side == "from" else before.get(pid, 0)
            that_way = before.get(pid, 0) if side == "from" else after.get(pid, 0)
            # the chains overrule an index's direction where they run the other way three
            # times or more and five to one: one stray contrary step (a misread «عنه») no
            # longer shields Saʿd b. ʿAbd Allāh among al-Ṣaffār's teachers
            if index_row and that_way >= OVERRULE and that_way >= 5 * this_way:
                moves[OTHER[field]].append(row)
                STATS["index rows the served chains turn round"] += 1
                continue
            # The dates are not allowed to overrule the chains: where the served chains
            # stand the two together twice or more, the dates are the likelier error.
            held = ((beside or {}).get("beside") or {}).get(pid, 0)
            if held < 2 and cannot_have_heard(teacher, pupil):
                if index_row:
                    STATS["index rows the dates rule out, dropped"] += 1
                    continue
                _unlink(row)
                STATS["book rows the dates rule out, unlinked"] += 1
            elif index_row and teacher_after_pupil(teacher, pupil) and that_way > this_way:
                moves[OTHER[field]].append(row)
                STATS["index rows the dates and chains turn round"] += 1
                continue
            kept.append(row)
        doc[field] = kept
    for field, rows in moves.items():
        if rows:
            doc[field] = _fold(list(doc.get(field) or []) + rows)


# --- rows that are not a man -----------------------------------------------------------

_NOT_A_NAME = re.compile(
    r"^(some|several|many|a group|groups?|general|unknown|unnamed|anonymous|citation|"
    r"narrators?|weak|the (sunnis?|people|companions)|his companions|people|others?)\b"
    r"|\b(narrators?|companions|groups?|scholars|people|placeholder)\b.*$|^unknown narrator",
    re.I)
_SENTENCE = re.compile(r"(يبلغ|عددهم|زهاء|كثيرة|جماعة من|عدة من)")


#: An unnamed man is not a name a reader can look up: «عن رجل», which the reading glossed as
#: "A man (rajul)", "A man (from Ibn Abi Umayr)", "A shaykh from his grandchildren". The gloss had
#: no Arabic, so the Arabic page printed it in English.
_UNNAMED = re.compile(r"^(an?|one|some) (man|woman|person|men|shaykh)\b|^someone\b", re.I)


_HEDGED = re.compile(r"\([^)]*\b(?:implied|context|likely|probably|possibly|perhaps|presumably"
                     r"|i\.e\.|unclear|unnamed|apparently|mentioned|referring|refers)\b[^)]*\)", re.I)
_BARE_RELATIVE = re.compile(r"^(?:(?:his|her|their|the)\s+)?(?:father|son|brother|uncle|grandfather"
                            r"|sons|brothers)$", re.I)


def not_a_name(row):
    """A model's description of who narrated ("Some of the companions", "Weak narrators",
    "General and Specialized groups") or a sentence about a count of shaykhs."""
    name = (row.get("name") or "").strip()
    if not name or row.get("person_id") or row.get("kind") == "imam":
        return False
    if _UNNAMED.search(name) or normalize_arabic(row.get("name_ar") or "").strip() in ("رجل", "عن رجل"):
        return True
    if not re.search(r"[؀-ۿ]", name):
        # the extraction's own hedges and pointers, kept as names: «al-Shaykh al-Tusi
        # (implied context)», «Abdullah (likely ibn Abbas or similar)», «His brother»
        if not row.get("name_ar") and (_HEDGED.search(name) or _BARE_RELATIVE.match(name)):
            return True
        return bool(_NOT_A_NAME.search(name)) and not re.search(r"\bibn\b|\bbin\b|\babu\b", name, re.I)
    return len(normalize_arabic(name).split()) >= 5 and bool(_SENTENCE.search(normalize_arabic(name)))


def drop_non_names(doc):
    for field in SIDES:
        rows = doc.get(field) or []
        kept = [row for row in rows if not not_a_name(row)]
        STATS["rows that are not a man's name, dropped"] += len(rows) - len(kept)
        doc[field] = kept


def _load_routes():
    here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "narrators")
    out = {}
    for path in sorted(glob.glob(os.path.join(here, "route_rows_*.json"))):
        with open(path, encoding="utf-8") as handle:
            for row in json.load(handle)["rows"]:
                # A row with no man yet is found by the name it prints.
                other = row.get("other") or "name:" + _kunya_fold(row["name"])
                out[(row["page"], row["field"], other)] = row
    return out


#: Rows read against the books' own words, each with its quote:
#: scripts/data/narrators/route_rows_*.json. A row resting on a route or a story's isnād, or
#: on a misread list, is turned, unlinked or dropped; one the book prints but the chains place
#: generations apart is kept and marked; a bare name both men's pages tie together is linked.
ROUTES = None  # read on first use: the name fold it needs is defined further down


def reviewed_routes(doc):
    global ROUTES
    if ROUTES is None:
        ROUTES = _load_routes()
    pid = doc.get("person_id")
    moves = {field: [] for field in SIDES}
    for field in SIDES:
        kept = []
        for row in doc.get(field) or []:
            other = row.get("person_id") or "name:" + _kunya_fold(row.get("name_ar") or "")
            routed = ROUTES.get((pid, field, other))
            action = routed and routed["action"]
            if not routed:
                kept.append(row)
            elif action == "turn":
                moves[OTHER[field]].append(row)
                STATS["rows a reviewed route turns round"] += 1
            elif action == "doubt":
                row["chain_doubt"] = True
                kept.append(row)
                STATS["rows a reviewed reading marks doubtful"] += 1
            elif action == "link":
                row.update({k: routed[k] for k in ("person_id", "slug", "display_ar", "display_en")})
                if routed.get("narration_ids"):
                    row["narration_ids"] = routed["narration_ids"]
                    row["narrations"] = len(routed["narration_ids"])
                kept.append(row)
                STATS["bare names a reviewed reading links"] += 1
            elif action == "unlink" and field.startswith("narrated"):
                _unlink(row)
                kept.append(row)
                STATS["book rows a reviewed route unlinks"] += 1
            else:
                STATS["index rows a reviewed reading drops"] += 1
        doc[field] = kept
    for field, rows in moves.items():
        if rows:
            doc[field] = _fold(list(doc.get(field) or []) + rows)


def drop_himself(doc):
    """A man is not his own teacher or pupil. 17 rows across the site named the page's own man:
    «أحمد بن محمد بن عيسى» under Ibn ʿĪsā, «عبد الله بن بكير» under Ibn Bukayr — an entry's
    words read as a list, or the reading pairing «Abu Ja'far al-Thani» with al-Bazanṭī's own
    name. Dropped where the row is linked to him, or prints his own name in full (three words or
    more, so that a bare «محمد بن عيسى» another man also bears is not taken) — linked or not: the
    two linked cases were a second page of the same man, al-Bazanṭī's «أبي نصير» (al-Khoei's
    misprint note) and Ayyūb b. Nūḥ's own kunya «أبو الحسين النخعي»."""
    pid = doc.get("person_id")
    own = {_kunya_fold(n) for n in [doc.get("display_ar")] + list(doc.get("headings_ar") or []) if n}
    own = {n.replace("ابن ", "بن ") for n in own}
    for field in SIDES:
        rows = doc.get(field) or []
        kept = []
        for row in rows:
            said = _kunya_fold(row.get("name_ar") or "").replace("ابن ", "بن ")
            if row.get("person_id") == pid or (len(said.split()) >= 3 and said in own):
                STATS["rows naming the page's own man, dropped"] += 1
                continue
            kept.append(row)
        doc[field] = kept


_VIA = re.compile(r"\([^)]*\bvia\b[^)]*\)", re.I)
_LATIN_NOTE = re.compile(r"\s*\([^)]*[A-Za-z][^)]*\)")


def drop_via_rows(doc):
    """«علي بن إبراهيم (via his father)», «الكليني (via one intermediary)»: the reading of the
    book noted that the man is reached through someone else, and the row still listed him as a
    direct teacher or pupil — 238 rows. Gone, unless the chains here put the two side by side."""
    for field in SIDES:
        rows = doc.get(field) or []
        kept = [r for r in rows if r.get("narration_ids")
                or not _VIA.search(f"{r.get('name_ar') or ''} {r.get('name') or ''}")]
        STATS["rows the book reaches «via» someone else, dropped"] += len(rows) - len(kept)
        doc[field] = kept


#: The words that make a man in an entry's text one link of a printed line.
_AN = "عن"
_HIM = {"عنه", "عنهما"}
_TOLD = {"روى", "روي", "يروي", "وروى", "وروي", "ويروي"}


def _tokens(text):
    return [normalize_arabic(w).strip() for w in re.findall(r"[ء-يٱ-ۓ]+", text or "")]


def _bare(word):
    return word[1:] if word.startswith("و") and len(word) > 2 else word


def _places(tokens, name):
    """Where the name stands in the tokens: (start, end) of each time it is printed whole."""
    n = len(name)
    for at in range(len(tokens) - n + 1):
        if _bare(tokens[at]) == name[0] and tokens[at + 1:at + n] == name[1:]:
            yield at, at + n


def _his_names(doc):
    out = []
    for n in [doc.get("display_ar")] + list(doc.get("headings_ar") or []):
        t = _tokens(n)
        if len(t) >= 2:
            out.append(t[:3] if len(t) >= 3 else t)
    return out


def _names_him(tokens, at, names, backward=False):
    """Does the text name the page's man starting at `at` (or ending there, backward)?"""
    for n in names:
        piece = tokens[at - len(n):at] if backward else tokens[at:at + len(n)]
        if piece and [_bare(piece[0])] + piece[1:] == n:
            return True
    return False


#: How many words one link of a line may run to before the line is taken to have ended.
_LINK_WORDS = 9
#: Words that end a printed line or open a new one: a narration's text, a book reference.
_LINE_ENDS = {"قال", "قالا", "قالوا", "حدثنا", "حدثني", "اخبرنا", "اخبرني", "الكافي", "التهذيب",
              "الاستبصار", "الفقيه", "الجزء", "باب", "الحديث", "."}


def _next_link(tokens, at):
    """From a «عن» at `at`, the link after it: (start, end), or None where the line ends."""
    if at >= len(tokens) or tokens[at] != _AN:
        return None
    for j in range(at + 1, min(len(tokens), at + 1 + _LINK_WORDS)):
        if tokens[j] == _AN or tokens[j] in _HIM:
            return at + 1, j
        if tokens[j] in _LINE_ENDS:
            return None
    return None


def _prev_link(tokens, at):
    """Before a «عن» at `at`, the link ending there: (start, end), or None."""
    if at < 1 or tokens[at] != _AN:
        return None
    for j in range(at - 1, max(-1, at - 1 - _LINK_WORDS), -1):
        if tokens[j] == _AN or tokens[j] in _TOLD or tokens[j] in _HIM or tokens[j] in _LINE_ENDS:
            return j + 1, at
    return None


def _reading(tokens, start, end, side, names):
    """One place a name stands in his entry, read for the side the row puts him on. Only a
    printed line that reaches the page's man counts: by his name, by «عنه», or, for a teacher,
    a line his own entry opens with «روى عن». Returns 'beside' (no one between), 'apart' (a man
    or more between), 'list' (named outside any line), or None (a line that never reaches him,
    which says nothing about the pair: a Kashshī report about another man)."""
    if side == "to":
        if end < len(tokens) and tokens[end] in _HIM:
            return "beside"
        if end >= len(tokens) or tokens[end] != _AN:
            return "list" if not (start and tokens[start - 1] == _AN) else None
        between, at = 0, end
        while True:
            link = _next_link(tokens, at)
            if not link:
                return None
            s, e = link
            if _names_him(tokens, s, names):
                return "beside" if not between else "apart"
            if e < len(tokens) and tokens[e] in _HIM:
                # the next link narrates «عنه»: from him, so this man is one place further off
                return "apart"
            between += 1
            at = e
    if not start or tokens[start - 1] != _AN:
        return "list" if not (end < len(tokens) and tokens[end] == _AN) else None
    between, at = 0, start - 1
    while True:
        before = tokens[at - 1] if at else ""
        if before in _TOLD or before in _HIM:
            # «روى عن X» opening a line in his own entry, «… عنه، عن X»: the page's man
            return "beside" if not between else "apart"
        link = _prev_link(tokens, at)
        if not link:
            return None
        s, e = link
        if _names_him(tokens, s, names):
            return "beside" if not between else "apart"
        if s and tokens[s - 1] in _TOLD | _HIM:
            return None    # «روى محمد بن يحيى عن …», «روى عنه فلان عن …»: another man's line
        between += 1
        at = s - 1
        if at < 0 or tokens[at] != _AN:
            return None


def route_only_rows(doc, beside=None):
    """An index row no chain here confirms, whose man his own entries print only as a link in a
    line with someone between: a ṭarīq or a quoted isnād, not a hearing. Dāwūd b. al-Ḥuṣayn's
    Fihrist route «ورواه حميد بن زياد، عن القاسم بن إسماعيل القرشي، عنه», quoted again by al-Khoei,
    had made Ḥumayd his pupil; al-Ṭūsī's «روى عن أبيه، عن أبان بن عثمان، عن أبي بصير» made Abān
    and Abū Baṣīr teachers of Khalīfa b. al-Ṣabbāḥ. The row stays where the entries also name
    the man in a list or next to him."""
    tokens = []
    for e in doc.get("entries") or []:
        tokens += _tokens(e.get("text_ar")) + ["."]
    if not tokens:
        return
    names = _his_names(doc)
    shared = (beside or {}).get("beside") or {}
    together = (beside or {}).get("together") or {}
    for field, side in SIDES.items():
        if field.startswith("narrated"):
            continue
        kept = []
        for row in doc.get(field) or []:
            name = _tokens(row.get("name_ar"))
            if (not row.get("person_id") or row.get("stated") or row.get("narration_ids")
                    or row.get("narrations") or shared.get(row["person_id"]) or len(name) < 2):
                kept.append(row)
                continue
            # Shown apart, with the count of lines between: already, on a served page, or
            # later in this run, where weigh_index_rows marks it. Reading only the mark made
            # the dry run on served pages skip rows the build then dropped: Ibrāhīm b. Hāshim
            # under Muʿāwiya b. ʿAmmār, apart in 224 chains, which the audit read as right.
            if row.get("apart_in") or together.get(row["person_id"], 0) >= APART_MARK:
                kept.append(row)
                continue
            seen = {_reading(tokens, s, e, side, names) for s, e in _places(tokens, name)} - {None}
            if seen == {"apart"}:
                STATS["index rows his entries print only with a man between, dropped"] += 1
                continue
            kept.append(row)
        doc[field] = kept


def clean_notes(doc):
    """An English note never belongs in an Arabic name («أحمد بن أبي عبد الله (his nephew?)»,
    shown on the Arabic page), and a linked row's man is the link, not the reader's guess."""
    for field in SIDES:
        for row in doc.get(field) or []:
            for key in ("name_ar", "name") if row.get("person_id") else ("name_ar",):
                value = row.get(key)
                if value and re.search(r"[\u0600-\u06FF]", value) or (key == "name" and row.get("person_id")):
                    cleaned = _LATIN_NOTE.sub("", value or "").strip()
                    if cleaned and cleaned != value:
                        row[key] = cleaned
                        STATS["English notes taken out of a printed name"] += 1


#: An English name's words, folded the way transliterations differ: «Sa'id», «Saeid», «Said».
def _en_word(word):
    import unicodedata
    word = unicodedata.normalize("NFKD", word)
    word = "".join(c for c in word if not unicodedata.combining(c)).lower()
    word = re.sub(r"[ʿʾ'‘’`.\-]", "", word)
    word = {"bin": "ibn", "b": "ibn", "ben": "ibn"}.get(word, word)
    for a, b in (("ee", "i"), ("oo", "u"), ("ou", "u"), ("e", "i"), ("o", "u")):
        word = word.replace(a, b)
    return re.sub(r"(.)\1", r"\1", word)


def _en_split(name):
    """The name's English words, one per Arabic word: «Abdullah» is «عبد الله»."""
    name = re.sub(r"\(.*?\)|\[.*?\]", "", name or "")
    name = re.sub(r"\b(['ʿ‘]?(?:Abd|Ubayd|Ubaid))(?:u|a|i)?l?lah\b", r"\1 Allah", name, flags=re.I)
    name = re.sub(r"\b(['ʿ‘]?Abd)(?:u|a)?r[- ]?Rah?man\b", r"\1 al-Rahman", name, flags=re.I)
    name = re.sub(r"\b[Aa]l[- ]", "al", name)
    return [t for t in name.split() if _en_word(t)]


def _en_words(name):
    return [_en_word(t) for t in _en_split(name)]


_FOLD_AR = {"ابن": "بن", "ابي": "ابو", "ابا": "ابو"}


def _letters_find(doc_words, row_name, words, en):
    """Where a name holds words the corpus never pairs («Abu Marim», «Ibn Jabla»): the words it
    does pair must stand in the entry exactly as paired, and each unknown word, in its place,
    must agree with the English letter for letter. At most half the words may be unknown."""
    raw, ours = _en_split(row_name), _en_words(row_name)
    options = [{_FOLD_AR.get(a, a) for a, _ in words[w].most_common(3)} if w in words else None
               for w in ours]
    unknown = sum(o is None for o in options)
    if len(ours) < 2 or not unknown or unknown * 2 > len(ours):
        return None
    found = {}
    for at in range(len(doc_words) - len(ours) + 1):
        window = doc_words[at:at + len(ours)]
        first = window[0][1:] if window[0].startswith("و") and window[0][1:] else window[0]
        window = [first] + window[1:]
        for word, option, english in zip(window, options, raw):
            if option is not None:
                if _FOLD_AR.get(word, word) not in option:
                    break
            elif not en.same_man(en.skeleton_en(english), en.skeleton_ar(word), 0.85):
                break
        else:
            found.setdefault(" ".join(_FOLD_AR.get(w, w) for w in window), " ".join(window))
    return next(iter(found.values())) if len(found) == 1 else None


def english_to_arabic(documents):
    """Each English name word's Arabic, learned from the names this corpus holds in both:
    a page's two headings and every list row that carries both. Only names whose words
    pair one for one are read."""
    words = defaultdict(Counter)
    for doc in documents:
        pairs = [(doc.get("display_en"), doc.get("display_ar"))]
        pairs += [(r.get("name"), r.get("name_ar")) for f in SIDES for r in doc.get(f) or []]
        for english, arabic in pairs:
            if not english or not arabic or re.search(r"[\u0600-\u06FF]", english):
                continue
            ours, theirs = _en_words(english), normalize_arabic(arabic).split()
            if len(ours) == len(theirs):
                for one, other in zip(ours, theirs):
                    words[one][other] += 1
    return words


LIST_SPELLINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "..", "data", "narrators", "list_spellings.json")


def with_list_spellings(words):
    """The learned table, with the spellings the books' lists use and no heading of ours does."""
    out = defaultdict(Counter, {word: Counter(found) for word, found in words.items()})
    for word, found in json.load(open(LIST_SPELLINGS))["words"].items():
        # Beside the commonest reading, whatever its count: the entry's own text decides.
        top = out[word].most_common(1)
        out[word] = Counter({a: 1 for a, _ in top})
        out[word].update(found)
    return out


def _entry_words(doc):
    """The entries' words as printed (vowel marks off) and as folded for matching, in step."""
    text = " ".join(e.get("text_ar") or "" for e in doc.get("entries") or [])
    text = re.sub(r"[\u064B-\u0652\u0640\u0670]", "", text)
    printed, folded = [], []
    for word in re.findall(r"[\u0621-\u064A\u0671-\u06D3]+", text):
        fold = normalize_arabic(word).strip()
        if fold and len(fold.split()) == 1:
            printed.append(word)
            folded.append(fold)
    return printed, folded


def _as_printed(arabic, printed, folded):
    """The name in the entry's own spelling: «عيسى», «سماعة», not the folded «عيسي», «سماعه»."""
    want = arabic.split()
    for at in range(len(folded) - len(want) + 1):
        window = folded[at:at + len(want)]
        first = window[0][1:] if window[0] != want[0] and window[0].startswith("و") else window[0]
        if [first] + window[1:] == want:
            words = printed[at:at + len(want)]
            if first != window[0]:
                words = [words[0][1:]] + words[1:]
            return " ".join(words)
    return arabic


def arabic_for_english_rows(doc, words):
    """A name the reading gave only in English («Husayn ibn Said», «Abu Marim») printed Latin
    on the Arabic page and could never be linked, for the resolver reads Arabic: 4,395 rows on
    1,737 pages (2026-12-12). Its Arabic is composed word by word and kept only where the page's
    own entry prints exactly that name and the two agree letter for letter as the English chain
    links are held to (chain_links_en.same_man). What the entry does not print stays English."""
    import itertools
    import chain_links_en as en
    text = None
    for field in SIDES:
        for row in doc.get(field) or []:
            name = row.get("name") or ""
            if row.get("name_ar") or row.get("person_id") or not name \
                    or re.search(r"[\u0600-\u06FF]", name):
                continue
            ours = _en_words(name)
            if not ours:
                continue
            if text is None:
                printed, folded = _entry_words(doc)
                text = " " + " ".join(folded) + " "
            if any(w not in words for w in ours):
                arabic = _letters_find(folded, name, words, en)
                if arabic:
                    row["name_ar"] = _as_printed(arabic, printed, folded)
                    STATS["English-only names found in their entry by their letters"] += 1
                continue
            options = [[a for a, _ in words[w].most_common(3)] for w in ours]
            # al-Khoei's lists join their names with «و»: «وعبد الله بن غالب».
            found = {" ".join(c) for c in itertools.product(*options)
                     if f" {' '.join(c)} " in text or f" و{' '.join(c)} " in text}
            # «عبد الله بن غالب» and «عبد الله ابن غالب», «أبو وليد» and «أبي وليد», are one
            # name in two cases or spellings, not two candidates.
            same = {re.sub(r"(?<=\S) ابن ", " بن ", re.sub(r"\bاب[يا]\b", "ابو", f)) for f in found}
            if len(same) != 1:
                continue
            arabic = min(found, key=lambda f: (" ابن " in f[1:], f))
            if len(arabic.split()) == 1 and len(arabic) < 4:
                continue
            bare = re.sub(r"\(.*?\)|\[.*?\]", "", name).strip()
            if not en.same_man(en.skeleton_en(bare), en.skeleton_ar(arabic), en.AGREE):
                continue
            row["name_ar"] = _as_printed(arabic, printed, folded)
            STATS["English-only names given the Arabic their entry prints"] += 1


def bare_nisba(doc, by_id):
    """A bare «العبيدي» joined to a man who does not bear it (Ibn Faḍḍāl, through a mention
    group): it goes to the man in the same list who does, or loses its link."""
    for field in SIDES:
        rows = doc.get(field) or []
        changed = False
        for row in rows:
            word = normalize_arabic(row.get("name_ar") or "").strip()
            man = by_id.get(row.get("person_id"))
            if not man or row.get("narration_ids") or len(word.split()) != 1 or not word.startswith("ال"):
                continue
            if word in _bears_words(man):
                continue
            others = {r.get("person_id") for r in rows if r is not row and r.get("person_id")
                      and r.get("person_id") in by_id and word in _bears_words(by_id[r["person_id"]])}
            if len(others) == 1:
                other = by_id[others.pop()]
                row.update({"person_id": other["person_id"], "slug": other.get("slug"),
                            "display_ar": other.get("display_ar"), "display_en": other.get("display_en")})
                STATS["a bare nisba moved to the man in the list who bears it"] += 1
            else:
                _unlink(row)
                STATS["a bare nisba its man does not bear, unlinked"] += 1
            row.pop("spellings_ar", None)
            changed = True
        if changed:
            doc[field] = _join_same_man(rows)


def _bears_words(man):
    names = [man.get("display_ar") or ""] + list(man.get("names_ar") or []) + list(man.get("headings_ar") or [])
    return {w for n in names for w in normalize_arabic(n).split()}


def both_sides_by_entry(doc):
    """A man a book's entry names on one side, listed on the other by an index alone: the entry
    wins. Al-Najāshī says the Bazūfarīs took Aḥmad b. Idrīs's book from him; the Tanqīḥ's index
    had them among his teachers."""
    stated = {side: {r.get("person_id") for f, s_ in SIDES.items() if s_ == side
                     for r in doc.get(f) or [] if r.get("person_id") and r.get("stated")}
              for side in ("from", "to")}
    for field, side in SIDES.items():
        other = "to" if side == "from" else "from"
        rows = doc.get(field) or []
        kept = [r for r in rows if not (r.get("person_id") in stated[other]
                                        and r.get("person_id") not in stated[side]
                                        and not r.get("narration_ids") and not r.get("stated"))]
        STATS["index rows on the side opposite a book's entry, dropped"] += len(rows) - len(kept)
        doc[field] = kept


# --- «named with him, but not in the entry we hold» ------------------------------------
#
# A book was credited with the pairing, and the entry we hold does not name the man: 2,348
# rows, 94% of them Jāmiʿ al-Ruwāt. The attribute audit upheld 8 of 422 such names against
# the passage. Read beside «narrates from», the section looked like a second list of the
# same claim. What the served chains confirm (two steps or more) moves to «In the same
# isnād», which is where the evidence for it now lies; the rest is not printed.
CONFIRMED = 2


def fold_unsaid(doc, beside):
    shared = (beside or {}).get("beside") or {}
    before = (beside or {}).get("before") or {}
    after = (beside or {}).get("after") or {}
    moved = {"chain_from": [], "chain_to": []}
    for field in ("unsaid_from", "unsaid_to"):
        for row in doc.get(field) or []:
            pid = row.get("person_id")
            if not pid or shared.get(pid, 0) < CONFIRMED:
                STATS["unchecked rows no chain confirms, not printed"] += 1
                continue
            # the chains decide the direction where they clearly can; otherwise the book's
            teachers, pupils = after.get(pid, 0), before.get(pid, 0)
            if teachers >= 3 * max(pupils, 1) or (teachers and not pupils):
                side = "chain_from"
            elif pupils >= 3 * max(teachers, 1) or (pupils and not teachers):
                side = "chain_to"
            else:
                side = "chain_from" if field == "unsaid_from" else "chain_to"
            held = ((beside or {}).get("ids") or {}).get(pid) or []
            row = dict(row, unsaid=False, narrations=len(held) or shared[pid],
                       narration_ids=held)
            moved[side].append(row)
            STATS["unchecked rows the chains confirm, moved to the isnād list"] += 1
        doc[field] = []
    for field, rows in moved.items():
        if rows:
            doc[field] = _fold(list(doc.get(field) or []) + rows)


#: An unconfirmed index row whose two men the chains here hold together this often, never side
#: by side, says so on the page: Ḥammād b. ʿĪsā and ʿAlī b. Ibrāhīm share 418 narrations, every
#: one with Ibrāhīm b. Hāshim between them.
APART_MARK = 5


def weigh_index_rows(doc, beside):
    """An index row the served chains never put side by side with him.

    Read against 1,286 sampled rows, rows resting on a book's index of chains alone were wrong
    45% of the time, against 7% where the chains here also stand the two together — mostly a
    man two or three places away, the index summarising a longer line. Where the chains hold
    the two in the same narrations but never side by side, that is most likely what it is;
    where they say nothing either way, nothing confirms it. Both stay, marked unconfirmed, and
    the page lists them apart from the men it counts.
    """
    shared = (beside or {}).get("beside") or {}
    together = (beside or {}).get("together") or {}
    for field in ("chain_from", "chain_to"):
        kept = []
        for row in doc.get(field) or []:
            pid = row.get("person_id")
            if not pid or row.get("kind") == "chain" or shared.get(pid):
                kept.append(row)
                continue
            # Shown apart, not dropped, even where the chains hold the two together and
            # never side by side: three in four such rows were wrong in the spot test, and
            # the fourth is a man the book names whom a reader should still be able to find.
            row["unconfirmed"] = True
            if together.get(pid, 0) >= APART_MARK:
                row["apart_in"] = together[pid]
            STATS["index rows the chains hold apart, never side by side, shown apart"
                  if together.get(pid, 0) >= 2
                  else "index rows no chain here confirms, shown apart"] += 1
            kept.append(row)
        doc[field] = kept


def one_way(doc, beside):
    """A man on both lists keeps the side the chains favour three to one, unless a book's
    entry states the other: Aḥmad b. Muḥammad b. ʿĪsā takes from Ibn Abī ʿUmayr 128 times
    and gives to him once."""
    after = (beside or {}).get("after") or {}
    before = (beside or {}).get("before") or {}
    ids = {side: {r.get("person_id") for f, s_ in SIDES.items() if s_ == side
                  for r in doc.get(f) or [] if r.get("person_id")} for side in ("from", "to")}
    for pid in ids["from"] & ids["to"]:
        teacher, pupil = after.get(pid, 0), before.get(pid, 0)
        if teacher >= 3 and teacher >= 3 * max(pupil, 1):
            wrong = "to"
        elif pupil >= 3 and pupil >= 3 * max(teacher, 1):
            wrong = "from"
        else:
            continue
        for field, side in SIDES.items():
            if side != wrong or field.startswith("narrated"):
                continue
            rows = doc.get(field) or []
            doc[field] = [r for r in rows if r.get("person_id") != pid]
            STATS["a man on both lists, kept on the side the chains favour"] += len(rows) - len(doc[field])


def beyond_his_reach(doc, iid):
    """The same test index_people.out_of_reach makes of an Imam row, in years, and also the
    man's own death against the Imam's imamate."""
    try:
        ordinal = int(iid[1:])
    except ValueError:
        return False
    if ordinal >= len(IMAM_DIED):
        return False
    life = doc.get("life") or {}
    order = [IMAM_ORDER.index(i) for i in dated_by(life) if i in IMAM_ORDER]
    if order and (IMAM_DIED[min(order)] - IMAM_DIED[ordinal] > PUPIL_TOO_LATE
                  or IMAM_DIED[ordinal] - IMAM_DIED[max(order)] > TEACHER_TOO_LATE):
        return True
    died = life.get("died")
    # His own death against the Imam's: Jābir b. Yazīd died in 128, 88 years after ʿAlī; Ibn
    # Shammūn, who lived 114 years, died 75 after al-Kāẓim.
    return bool(died and (IMAMATE_BEGAN.get(iid, 0) > died
                          or died - IMAM_DIED[ordinal] > HEARD_AS_A_BOY))


#: How long after an Imam's death a man who heard him may die.
HEARD_AS_A_BOY = 85


#: Titles of one Imam that no narrator answers to. «الفقيه», «العالم», «الرجل» and «الماضي»
#: alone are said of more than one of them, and are left as the book prints them.
_IMAM_TITLES = {
    "العبد الصالح", "العبد الصالح موسي بن جعفر", "الماضي الاخير", "ابي الحسن الاول",
    "ابي الحسن الثاني", "ابي الحسن الثالث", "ابي الحسن الماضي", "ابي الحسن الاخير",
    "ابي الحسن صاحب العسكر", "ابي الحسن علي بن محمد صاحب العسكر", "ابي جعفر الثاني"}


def imam_titles(doc):
    """A teacher the lists call by an Imam's title. Khoei's index has many in English alone
    («al-'Abd al-Salih»), whose Arabic is found only after the Imams were set apart, so they
    stood among the teachers as men nobody could place. imams_out_of_the_lists moves them."""
    import imams
    for field, side in SIDES.items():
        if side != "from":
            continue
        for row in doc.get(field) or []:
            if row.get("person_id") or not row.get("name_ar"):
                continue
            title = re.sub(r"^ابو ", "ابي ", normalize_arabic(row["name_ar"]))
            if title in _IMAM_TITLES:
                row["person_id"], = imams.identify(title)
                STATS["teachers named by an Imam's title, given to the Imam"] += 1


def imams_out_of_the_lists(doc, by_id):
    """One of the fourteen linked in an ordinary list. Among his pupils: none of them took
    from a narrator, so the link goes (Najāshī's «علي بن موسى بن جعفر» among Aḥmad b.
    Muḥammad b. ʿĪsā's pupils is the Kamandānī). Among his teachers: he moves to the Imams."""
    for field, side in SIDES.items():
        kept = []
        for row in doc.get(field) or []:
            pid = row.get("person_id") or ""
            if not pid.startswith("i"):
                kept.append(row)
                continue
            if side == "to":
                _unlink(row)
                STATS["an Imam linked among his pupils, unlinked"] += 1
                kept.append(row)
                continue
            if beyond_his_reach(doc, pid) and not row.get("stated"):
                # Jābir b. Yazīd (al-Bāqir, al-Ṣādiq) linked to ʿAlī: not an Imam he heard
                STATS["an Imam linked among his teachers he could not have heard, dropped"] += 1
                continue
            imams = doc.setdefault("imams_from", [])
            if not any(r.get("imam_id") == pid for r in imams):
                imam = by_id.get(pid) or {}
                imams.append({"name": imam.get("display_en") or row.get("name"),
                              "name_ar": imam.get("display_ar") or row.get("name_ar"),
                              "kind": "imam", "imam_id": pid, "slug": imam.get("slug"),
                              "books": row.get("books") or [], "books_ar": row.get("books_ar") or [],
                              "stated": bool(row.get("stated")), "unsaid": False})
            STATS["an Imam linked among his teachers, moved to the Imams"] += 1
        doc[field] = kept


#: The year each Imam's imamate began: the death of the one before.
IMAMATE_BEGAN = {f"i{n:02d}": (IMAM_DIED[n - 1] if n else 0) for n in range(13)}


_NO_IMAM = "من لم يرو عن واحد من"


def imams_tusi_rules_out(doc):
    """Al-Ṭūsī files him among «من لم يرو عن واحد من الأئمة» — of Aḥmad b. Idrīs, «لحقه عليه
    السلام ولم يرو عنه» — and only an index says he narrated from an Imam: the index row goes.
    His ṭabaqa (a companion of al-ʿAskarī) is the book's, and stays."""
    if not any(_NO_IMAM in normalize_arabic(g.get("value") or "")
               for g in doc.get("generations") or [] if g.get("book") == "tusi"):
        return
    rows = doc.get("imams_from") or []
    kept = [r for r in rows if r.get("stated") or r.get("narration_ids") or r.get("narrations")]
    STATS["Imam rows an index alone gives a man al-Ṭūsī says narrated from none, dropped"] += len(rows) - len(kept)
    doc["imams_from"] = kept


def imams_after_his_death(doc):
    """An Imam whose imamate began after the man died is not one he narrated from: Yūnus b.
    ʿAbd al-Raḥmān (d. 208) and al-Hādī (from 220). Only an index's row; a book's stays."""
    died = ((doc.get("life") or {}).get("died"))
    if not died:
        return
    rows = doc.get("imams_from") or []
    kept = [r for r in rows if r.get("stated") or not r.get("imam_id")
            or IMAMATE_BEGAN.get(r["imam_id"], 0) <= died]
    STATS["Imams whose imamate began after he died, dropped"] += len(rows) - len(kept)
    doc["imams_from"] = kept


# --- the rijāl audit of the top fifty, 2026-12-10 ----------------------------------------

#: Between two men whose death years are both known, a gap past this with no chain holding
#: them side by side is a ṭarīq, not a hearing: al-Ṣadūq (d. 381) and al-Najāshī (d. 450)
#: stood among al-Ṣaffār's (d. 290) pupils because Jāmiʿ al-Ruwāt lists the men of the
#: routes by which his books came down. A man heard as a boy may outlive his teacher by
#: seventy-five years (Ibn Shammūn); eighty-five is past that.
UNCHAINED_YEARS_APART = 85


def remap_retired(doc, moved):
    """A row pointing at a page that was merged away points at the man it joined. 199 rows
    did not: al-Nawfalī listed al-Sakūnī twice, once by his id and once by a retired one."""
    for field in SIDES:
        rows = doc.get(field) or []
        changed = False
        for row in rows:
            pid = row.get("person_id")
            seen = set()
            while pid in moved and pid not in seen:
                seen.add(pid)
                pid = moved[pid]
            if pid != row.get("person_id"):
                row["person_id"] = pid
                row.pop("slug", None)
                changed = True
                STATS["rows naming a retired page, pointed at the man it joined"] += 1
        if changed:
            doc[field] = _fold(rows)


def _order(beside, pid):
    """(chains printing him ahead of pid, chains printing pid ahead of him), in one line."""
    return (((beside or {}).get("ahead_of") or {}).get(pid, 0),
            ((beside or {}).get("behind") or {}).get(pid, 0))


def _sides_say(beside, pid):
    """'from' when the chains make pid his teacher, 'to' when his pupil, None when they do not
    settle it: side by side first, then the order the lines print them in."""
    after = ((beside or {}).get("after") or {}).get(pid, 0)
    before = ((beside or {}).get("before") or {}).get(pid, 0)
    later, earlier = _order(beside, pid)
    t = after + later      # pid after him in the line: his teacher
    p = before + earlier   # pid before him: his pupil
    # One line is not enough: a single misread name in it («محمد بن جعفر» read as Ibn Baṭṭa)
    # turns a pair round, and the indexes are right about direction 96 times in 100.
    if t >= 2 and not p:
        return "from", t
    if p >= 2 and not t:
        return "to", p
    if t >= OVERRULE and t >= 5 * p:
        return "from", t
    if p >= OVERRULE and p >= 5 * t:
        return "to", p
    return None, 0


def one_side_only(doc, beside):
    """A man on both his lists stays on the side the chains put him. Ibn Abī ʿUmayr's page
    had Aḥmad b. Muḥammad b. ʿĪsā as teacher and pupil: the lines print Aḥmad ahead of him
    143 times and behind him never. A book's own row is overruled only by three chains or
    more, five to one."""
    ids = {side: {r.get("person_id") for f, s_ in SIDES.items() if s_ == side
                  for r in doc.get(f) or [] if r.get("person_id")} for side in ("from", "to")}
    for pid in ids["from"] & ids["to"]:
        side, weight = _sides_say(beside, pid)
        if not side:
            continue
        wrong = "to" if side == "from" else "from"
        for field, s_ in SIDES.items():
            if s_ != wrong:
                continue
            rows = doc.get(field) or []
            kept = [r for r in rows if r.get("person_id") != pid
                    or (r.get("stated") and weight < OVERRULE)]
            if len(kept) != len(rows):
                STATS["a man on both lists, kept only where the chains put him"] += len(rows) - len(kept)
            doc[field] = kept


#: Two men who died this close together are contemporaries, and each may have heard the other
#: (mudabbaj): the order of a few lines does not turn an index row between them. Al-Ṣaffār
#: (d. 290) and Saʿd b. ʿAbd Allāh (d. 299), al-Bazanṭī (221) and Ṣafwān b. Yaḥyā (210).
CONTEMPORARIES = 20


def turn_by_order(doc, beside, by_id=None):
    """An index row the lines contradict, and none supports, turns round: Ibn Muskān's index
    gives ʿAbd al-Karīm as his teacher, and every line holding both prints ʿAbd al-Karīm
    ahead of him. A book's own words are not turned, only an index's summary of them."""
    moves = {field: [] for field in SIDES}
    for field, side in SIDES.items():
        kept = []
        for row in doc.get(field) or []:
            pid = row.get("person_id")
            if not pid or row.get("stated") or field.startswith("narrated"):
                kept.append(row)
                continue
            said, _ = _sides_say(beside, pid)
            mine = (doc.get("life") or {}).get("died")
            his = (((by_id or {}).get(pid) or {}).get("life") or {}).get("died")
            if mine and his and abs(mine - his) <= CONTEMPORARIES:
                said = None
            if said and said != side:
                moves[OTHER[field]].append(row)
                STATS["index rows the order of the chains turns round"] += 1
                continue
            kept.append(row)
        doc[field] = kept
    for field, rows in moves.items():
        if rows:
            doc[field] = _fold(list(doc.get(field) or []) + rows)


def flag_dates(doc, by_id, beside):
    """A row the chains hold side by side that the two men's death years rule out keeps its
    place, marked: the printed chain is evidence and the reader should see it, but a link has
    likely dropped between them (decided 2026-12-11). A row no chain holds, between two men
    dead more than UNCHAINED_YEARS_APART apart, is a route's man, and loses its link."""
    held = (beside or {}).get("beside") or {}
    for field, side in SIDES.items():
        kept = []
        for row in doc.get(field) or []:
            man = by_id.get(row.get("person_id"))
            if not man:
                kept.append(row)
                continue
            teacher, pupil = (man, doc) if side == "from" else (doc, man)
            t_died = (teacher.get("life") or {}).get("died")
            p_died = (pupil.get("life") or {}).get("died")
            if not (t_died and p_died):
                kept.append(row)
                continue
            gap = p_died - t_died
            if row.get("narration_ids") or held.get(man["person_id"], 0):
                if gap > MOST_YEARS_APART or gap < -MOST_YEARS_APART:
                    row["date_doubt"] = True
                    STATS["chained rows the death years rule out, kept and marked"] += 1
            elif gap > UNCHAINED_YEARS_APART or gap < -MOST_YEARS_APART:
                if field.startswith("narrated"):
                    _unlink(row)
                    STATS["book rows no chain holds, a route's man by the dates, unlinked"] += 1
                else:
                    STATS["index rows no chain holds, a route's man by the dates, dropped"] += 1
                    continue
            kept.append(row)
        doc[field] = kept


#: A bare shared name in a book's list is the man of that name the chains put beside this man,
#: where they put one this many times and three times the next (chain_tamyiz.NAMES).
LEAST_BESIDE, BESIDE_RATIO = 3, 3


# The authors whose books carry the entries, and later scholars they quote: on the page of a
# companion of the Imams, a row naming one of them is the book's own route to the text or a
# citation («أخبرنا به الشيخ أبو عبد الله المفيد»), never a pupil. Folded, with death years.
AUTHORITIES = {"النجاشي": 450, "الشيخ ابو عبد الله المفيد": 413, "ابو عبد الله المفيد": 413,
               "الشيخ المفيد": 413, "المفيد": 413, "الطوسي": 460, "الشيخ الطوسي": 460,
               "ابن الغضائري": 411, "العلامه": 726, "العلامه الحلي": 726, "ابن داود": 707,
               "علي بن عيسي الاربلي": 692, "الاربلي": 692, "ابن شهراشوب": 588}


def _kunya_fold(name):
    folded = normalize_arabic(name or "").strip()
    for old in ("ابي ", "ابا "):
        if folded.startswith(old):
            folded = "ابو " + folded[len(old):]
    return folded


def drop_later_authorities(doc):
    if not (doc.get("life") or {}).get("imams"):
        return
    for field in SIDES:
        rows = doc.get(field) or []
        kept = [r for r in rows if r.get("person_id")
                or normalize_arabic(r.get("name_ar") or r.get("name") or "").strip() not in AUTHORITIES]
        STATS["a later author's route on a companion's page, dropped"] += len(rows) - len(kept)
        doc[field] = kept


_HIS_SON = re.compile(r"^(\S+)(?: .*)? ابنه$")


def name_his_son(doc, bearers_full, by_id):
    """«أحمد ابنه» on Muḥammad b. Khālid al-Barqī's page is «أحمد بن محمد بن خالد»: read off
    the page's own name, the son's name built as long as it will go and still find one page —
    «أحمد بن محمد بن الحسن» fits several men, «… بن أحمد بن الوليد» one."""
    own = [w for w in normalize_arabic(doc.get("display_ar") or "").split() if w != "بن"]
    if len(own) < 2:
        return
    for field in SIDES:
        rows = doc.get(field) or []
        changed = False
        for row in rows:
            said = re.sub(r"[()]", "", normalize_arabic(row.get("name_ar") or row.get("name") or "")).strip()
            match = None if row.get("person_id") else _HIS_SON.match(said)
            if not match:
                continue
            found = set()
            for length in range(len(own), 1, -1):
                key = " بن ".join([match.group(1)] + own[:length])
                found = {pid for name, pids in bearers_full.items()
                         if name == key or name.startswith(key + " ") for pid in pids}
                if found:
                    break
            if len(found) == 1 and by_id.get(next(iter(found))):
                man = by_id[next(iter(found))]
                row.update({"person_id": man["person_id"], "slug": man.get("slug"),
                            "display_ar": man.get("display_ar"), "display_en": man.get("display_en")})
                STATS["«X ابنه» read off the page's own name"] += 1
                changed = True
        if changed:
            doc[field] = _join_same_man(rows)


def full_name_bearers(documents):
    """Every folded name a live page is headed by in a book, or was given in the alias review,
    kunyas in one case, to the pages bearing it. Not names_ar: it holds every spelling a mention
    was read with, so Muḥammad b. Khālid «bore» «أحمد بن محمد بن عيسى» and «أحمد ابنه»."""
    out = defaultdict(set)
    for doc in documents:
        if doc.get("moved_to") or not doc.get("person_id"):
            continue
        reviewed = [n.get("ar") for n in ((doc.get("also_named") or {}).get("names") or [])
                    if isinstance(n, dict)]
        for name in [doc.get("display_ar")] + list(doc.get("headings_ar") or []) + reviewed:
            if name:
                out[_kunya_fold(name)].add(doc["person_id"])
    return out


def name_rows_by_chains(doc, beside, by_id, bearers_full=None):
    """A book's «حماد» or «محمد بن الحسن» under a man, given to the one of that name who stands
    beside him in the chains. Saʿd b. ʿAbd Allāh's pupil «محمد بن الحسن» in the Fihrist was
    al-Ṣaffār, his contemporary; Ibn al-Walīd stands before Saʿd in the chains, al-Ṣaffār never.
    A row a chain already holds is the chains' own and is left; so is a row naming someone not
    in the table. A row re-pointed onto a man already listed joins his row."""
    import chain_tamyiz
    counts = (beside or {}).get("beside") or {}
    for field in SIDES:
        rows = doc.get(field) or []
        changed = False
        for row in rows:
            if row.get("narration_ids"):
                continue
            name = chain_tamyiz._bare(row.get("name_ar") or row.get("name") or "")
            men = chain_tamyiz.NAMES.get(name) if name else None
            if not men and not row.get("person_id") and bearers_full:
                # an unlinked name more than one page bears: «أبي علي الأشعري», the kunya of
                # Aḥmad b. Idrīs and of Muḥammad b. ʿĪsā al-Ashʿarī
                said = _kunya_fold(row.get("name_ar") or row.get("name") or "")
                bearers = bearers_full.get(said) if len(said.split()) >= 2 and "ابنه" not in said else None
                men = bearers if bearers and 1 < len(bearers) <= 8 else None
            if not men or (row.get("person_id") and row["person_id"] not in men):
                continue
            score = {m: counts.get(m, 0) for m in men}
            ranked = sorted(score, key=lambda m: -score[m])
            best, second = ranked[0], (score[ranked[1]] if len(ranked) > 1 else 0)
            man = by_id.get(best)
            if (best == row.get("person_id") or not man or score[best] < LEAST_BESIDE
                    or score[best] < BESIDE_RATIO * max(second, 1)):
                continue
            STATS["book names given to the man of that name the chains put beside him"
                  if row.get("person_id") else
                  "unidentified book names identified by the man the chains put beside him"] += 1
            row.update({"person_id": best, "slug": man.get("slug"), "display_ar": man.get("display_ar"),
                        "display_en": man.get("display_en"), "settled_by": "chains"})
            changed = True
        if changed:
            doc[field] = _join_same_man(rows)


def _join_same_man(rows):
    """One row per man, in the order first met, its books and narrations together."""
    out, at = [], {}
    for row in rows:
        pid = row.get("person_id")
        if not pid or pid not in at:
            if pid:
                at[pid] = row
            out.append(row)
            continue
        kept = at[pid]
        for key in ("books", "books_ar"):
            kept[key] = list(dict.fromkeys((kept.get(key) or []) + (row.get(key) or [])))
        kept["stated"] = bool(kept.get("stated") or row.get("stated"))
        ids = sorted(set(kept.get("narration_ids") or []) | set(row.get("narration_ids") or []))
        if ids:
            kept["narration_ids"], kept["narrations"] = ids, len(ids)
        # a row that names him outright outranks the chains' reading of a bare name
        if not row.get("settled_by") and kept.get("settled_by") == "chains":
            kept.pop("settled_by")
    return out


#: A teacher and pupil whose usual places in the chains (links from the Imam who closes them,
#: isnad_neighbours "place") stand this many apart are not one step apart: Ibn ʿĪsā (4) from
#: Dāwūd al-Raqqī (1), Ṭalḥa b. Zayd (1) to al-Ḥusayn b. Saʿīd (4).
PLACES_APART = 3
#: Measured 2026-12-11 on a blind reading of 40 rows: the generations rule was right 30 times of
#: 35 (one direct, four unclear). Its mirror, a teacher who stands two links further out than his
#: pupil, was right once in five, so it is not used: a reversed pair is turn_by_order's, by the
#: chains' own order.


#: Al-Khoei's Muʿjam lists who narrates from whom as the chains of the four books print them.
#: Measured 2026-12-11: of 53 rows the place rule took that the top-50 audit had let stand, 44
#: were his — Ibn ʿĪsā from Yāsir al-Khādim, from ʿAbd Allāh b. Sinān — and al-Tahdhīb and
#: al-Istibṣār are not in our corpus, so «no chain holds it» says nothing against them.
CHAIN_INDEX = "Muʿjam Rijāl al-Ḥadīth"


def flag_places(doc, neighbours, beside):
    """The death-year rule for the many men no book dates. A row no chain holds, whose two men's
    usual places put them PLACES_APART generations apart, is a route's man: an entry's row loses
    its link and keeps its words; an index row goes."""
    held = (beside or {}).get("beside") or {}
    mine = (beside or {}).get("place")
    if mine is None:
        return
    for field, side in SIDES.items():
        kept = []
        for row in doc.get(field) or []:
            other = row.get("person_id")
            his = (neighbours.get(other) or {}).get("place") if other else None
            if his is None or row.get("narration_ids") or held.get(other):
                kept.append(row)
                continue
            teacher, pupil = (his, mine) if side == "from" else (mine, his)
            if pupil - teacher >= PLACES_APART:
                if CHAIN_INDEX in (row.get("books") or []):
                    # al-Khoei read the pair off a chain of the four books, which our corpus
                    # does not all hold: printed evidence, marked and kept (as flag_dates)
                    row["place_doubt"] = True
                    STATS["al-Khoei's chain rows generations apart by their places, kept and marked"] += 1
                elif field.startswith("narrated"):
                    _unlink(row)
                    STATS["book rows no chain holds, generations apart by their places, unlinked"] += 1
                else:
                    STATS["index rows no chain holds, generations apart by their places, dropped"] += 1
                    continue
            kept.append(row)
        doc[field] = kept


#: How many of a compiler's chains must open with a man before he is taken for a shaykh.
#: Al-Kāfī suspends a chain from the one before (taʿlīq) constantly and prints no «حدثنا»
#: to tell the two apart, so ʿUthmān b. ʿĪsā, Ḥanān b. Sudayr and Yūnus open a few of its
#: chains each; al-Kulaynī's shaykhs open hundreds (ʿAlī b. Ibrāhīm 3,909, al-ʿAṭṭār 3,423,
#: Ḥumayd b. Ziyād 271). Al-Ṣadūq, Ibn Qūlawayh and al-Ṭūsī open every chain with «حدثنا»
#: or «أخبرنا», so two will do.
LEAST_OPENINGS = {"n001052": 20, "n067140": 3}


def compiler_rows(documents, neighbours, by_id):
    """The compiler as his shaykhs' pupil, and his shaykhs as his teachers. A compiler is never
    printed in his own chains, so no index lists al-Kulaynī under ʿAlī b. Ibrāhīm, and his own
    page had none of the men he heard al-Kāfī from. isnad_neighbours reads them from the man
    each of his chains opens with. A shaykh the dates rule out is a suspended chain (taʿlīq)
    the ʿidda test missed — Ibn Abī ʿUmayr (d. 217) opens 42 of al-Kāfī's chains bare — and is
    left off."""
    for shaykh_id, table in neighbours.items():
        heard = table.get("compiled_by") or {}
        shaykh = by_id.get(shaykh_id)
        if not heard or not shaykh or shaykh.get("moved_to"):
            continue
        for compiler_id, ids in heard.items():
            compiler = by_id.get(compiler_id)
            if not compiler:
                continue
            if len(ids) < LEAST_OPENINGS.get(compiler_id, 2):
                STATS["a compiler's chains opening with a man too seldom to be his shaykh, left off"] += 1
                continue
            t_died = (shaykh.get("life") or {}).get("died")
            c_died = (compiler.get("life") or {}).get("died")
            if cannot_have_heard(shaykh, compiler) or (
                    t_died and c_died and c_died - t_died > UNCHAINED_YEARS_APART):
                STATS["a compiler's chains opening with a man he could not have heard, left off"] += 1
                continue
            for page, other, field in ((shaykh, compiler, "chain_to"),
                                       (compiler, shaykh, "chain_from")):
                rows = list(page.get(field) or [])
                rows.append({
                    "name": other.get("display_en"), "name_ar": other.get("display_ar"),
                    "display_en": other.get("display_en"), "display_ar": other.get("display_ar"),
                    "person_id": other["person_id"], "slug": other.get("slug"),
                    "books": [], "books_ar": [], "narrations": len(ids),
                    "narration_ids": list(ids), "kind": "chain", "stated": False,
                    "unsaid": False, "compiler": True,
                })
                page[field] = _fold(rows)
            STATS["a compiler heard from his shaykh, added to both pages"] += 1


#: An Imam's page: the ordinals of the fourteen as `life.imams` names them.
_IMAM_AT = {name: i for i, name in enumerate(IMAM_ORDER)}
_IMAM_ID_AT = {"i00": 0, "i01": 1, "i02": 2, "i03": 3, "i04": 4, "i05": 5, "i06": 6, "i07": 7,
               "i08": 8, "i09": 9, "i10": 10, "i11": 11, "i12": 12}


def imam_students_too_late(doc, by_id):
    """A man the chains print straight after an Imam, whom the books place only with Imams two
    or more after him: Aḥmad al-Barqī (al-Jawād, al-Hādī) under al-Ṣādiq, in «أحمد بن أبي عبد
    الله عن أبي عبد الله ع». The printed chain is kept, marked: a link has dropped."""
    at = _IMAM_ID_AT.get(doc.get("person_id"))
    if at is None:
        return
    for field in ("chain_to", "narrated_to"):
        for row in doc.get(field) or []:
            man = by_id.get(row.get("person_id"))
            known = [_IMAM_AT[n] for n in dated_by((man or {}).get("life")) if n in _IMAM_AT]
            if known and min(known) >= at + 2:
                row["era_doubt"] = True
                STATS["an Imam's pupils the books place only with later Imams, marked"] += 1


ABU_BASIR = "n015052"            # Yaḥyā b. al-Qāsim (b. Abī al-Qāsim) Abū Baṣīr al-Asadī
# al-Khoei's own notes on the kunya: the list entry («يكنى به جماعة»), the note on «محمد بن
# أحمد بن يحيى عن أبي بصير», and «أبو بصير الأسدي». None of them is a man a list row means.
ABU_BASIR_NOTES = {"n015039", "n015051", "n066491"}
_BARE_ABU_BASIR = re.compile(r"^(?:ابو|أبو|ابي|أبي|ابا|أبا) بصير$")


def khoei_abu_basir(doc, by_id):
    """A bare «أبو بصير» in al-Khoei's lists is Yaḥyā b. al-Qāsim, on al-Khoei's own word.

    al-Khoei, under Abū Baṣīr: «ذكرنا في ترجمة يحيى بن القاسم، أن أبا بصير عندما أطلق،
    فالمراد به هو: يحيى بن أبي القاسم، وعلى تقدير الاغماض فالامر يتردد بينه وبين ليث بن
    البختري المرادي، الثقة … وأما غيرهما فليس بمعروف بهذه الكنية». So in rows read from his
    Muʿjam the compiler has said whom he means. 139 of them stood unlinked, and twelve were
    linked to his note on a later Abū Baṣīr, who narrates only to Muḥammad b. Aḥmad b. Yaḥyā
    (rijāl audit 2026-12-12). Runs before the dates are checked, so a row the dates rule out
    is still marked. Rows a chain names with Layth are left where they are.
    """
    man = by_id.get(ABU_BASIR)
    if not man or doc.get("person_id") in {ABU_BASIR, "n000902"}:
        return
    for field in ("chain_from", "chain_to", "narrated_from", "narrated_to"):
        for row in doc.get(field) or []:
            name = re.sub("[\u064b-\u0652]", "", row.get("name_ar") or "").strip()
            books = row.get("books_ar") or []
            if (not _BARE_ABU_BASIR.match(name) or "معجم رجال الحديث" not in books
                    or (row.get("person_id") and row["person_id"] not in ABU_BASIR_NOTES)):
                continue
            row.update({"person_id": ABU_BASIR, "slug": man.get("slug"),
                        "display_ar": man.get("display_ar"), "display_en": man.get("display_en")})
            STATS["bare «أبو بصير» in al-Khoei's lists linked to Yaḥyā, on his word"] += 1


def run(documents, neighbours):
    """All three passes over every page. `neighbours` is isnad_neighbours.build's table."""
    by_id = {d["person_id"]: d for d in documents if d.get("person_id")}
    moved = {d["person_id"]: d["moved_to"] for d in documents
             if d.get("person_id") and d.get("moved_to")}
    bearers = bearers_by_word(documents)
    bearers_full = full_name_bearers(documents)
    english_words = english_to_arabic(documents)
    list_words = with_list_spellings(english_words)
    compiler_rows(documents, neighbours, by_id)
    for doc in documents:
        if (doc.get("kind") or "") == "imam":
            imam_students_too_late(doc, by_id)
            continue
        if doc.get("moved_to"):
            continue
        beside = neighbours.get(doc.get("person_id"))
        remap_retired(doc, moved)
        drop_non_names(doc)
        drop_himself(doc)
        drop_via_rows(doc)
        route_only_rows(doc, beside)
        clean_notes(doc)
        arabic_for_english_rows(doc, english_words)
        arabic_for_english_rows(doc, list_words)
        imam_titles(doc)
        place_short_names(doc, beside, by_id, bearers)
        place_the_only_bearer(doc, by_id, bearers)
        drop_later_authorities(doc)
        name_his_son(doc, bearers_full, by_id)
        name_rows_by_chains(doc, beside, by_id, bearers_full)
        khoei_abu_basir(doc, by_id)
        bare_nisba(doc, by_id)
        fold_misspellings(doc)
        fold_unsaid(doc, beside)
        imams_out_of_the_lists(doc, by_id)
        check_dates(doc, by_id, beside)
        one_way(doc, beside)
        turn_by_order(doc, beside, by_id)
        both_sides_by_entry(doc)
        one_side_only(doc, beside)
        flag_dates(doc, by_id, beside)
        flag_places(doc, neighbours, beside)
        weigh_index_rows(doc, beside)
        imams_after_his_death(doc)
        imams_tusi_rules_out(doc)
        # Read against the book's own words: last, so no later pass re-links what it unlinks.
        reviewed_routes(doc)
        doc["chain_only_count"] = len(doc.get("chain_from") or []) + len(doc.get("chain_to") or [])
    return STATS
