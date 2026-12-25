"""The madhhab the books give a man, read from his own entries, each with the words that say it.

The identity store carries `sect_flags` for 482 men, but as bare words with no book behind
them, and the page shows only what a book it can open says; so the build dropped every one, and
Samāʿa b. Mihrān, ʿUthmān b. ʿĪsā (whom al-Najāshī calls «شيخ الواقفة ووجهها») and al-Baṭāʾinī
(«أحد عمد الواقفة») showed no madhhab at all. The store had one Faṭḥī in it; Ibn Faḍḍāl, Ibn
Bukayr and ʿAlī b. Asbāṭ all are, and their entries say so.

So the entries are read again here. A madhhab is the man's when an entry calls him by it — a
bare «واقفي», «فطحي المذهب», «وكان عاميا». The quote is kept, a few words either side, so the
reader sees the sentence: Ardabīlī weighs Abān's «ناووسي» and sets it aside, and the page
should show that weighing rather than a bare label.

What it will not read as his:
  * a group phrase about someone else: «رجل أحسبه من الواقفة» in ʿAlī b. Jaʿfar's Kashshī
    entry, «رجلين من الزيدية» in another. «من الواقفة» counts only after «كان», «هو», «أنه»
    or at the start of a clause;
  * a negation: «ليس بواقفي», «لم يكن فطحيا»;
  * the nisba of another man named in passing («علي بن أبي حمزة الواقفي») — the article is
    not allowed;
  * al-Khoei past his opening: his entries run on through every chain the man stands in, so
    only the first 500 characters, where he quotes the early books on him, are read.

Measured 2026-12-11 on rewayaat_narrators_20261207: 358 men; 40 hits read at random, 37
right, the three wrong ones the group-phrase rule above, which now removes them.
"""
import json
import os
import re

_MARKS = re.compile(r"[ً-ْٰـ]")
_LETTER = r"ء-ي"
_W, _E = rf"(?<![{_LETTER}])", rf"(?![{_LETTER}])"

SECTS = {
    "waqifi": (r"واقفي|واقفيا|من الواقفه|شيخ الواقفه|وجوه الواقفه|عمد الواقفه|اركان الوقف",
               "Wāqifī — held that the imamate stopped with al-Kāẓim", "واقفي"),
    "fathi": (r"فطحي|فطحيا|من الفطحيه|فطحي المذهب",
              "Faṭḥī — held ʿAbd Allāh al-Afṭaḥ to be the Imam after al-Ṣādiq", "فطحي"),
    "nawusi": (r"ناووسي|ناووسيا|من الناووسيه",
               "Nāwūsī — held that al-Ṣādiq did not die", "ناووسي"),
    "ammi": (r"عامي|عاميا|عامي المذهب", "ʿĀmmī — not a Shīʿī", "عامّي"),
    "zaydi": (r"زيدي|زيديا|بتري|بتريا|جارودي|من الزيديه|من البتريه", "Zaydī", "زيدي"),
    "ghuluw": (r"غال|غاليا|من الغلاه|في مذهبه ارتفاع|مرتفع القول",
               "accused of ghuluw (extremism)", "غالٍ"),
    "fasid": (r"فاسد المذهب|مضطرب المذهب|فاسد العقيده",
              "unsound in creed (fāsid al-madhhab)", "فاسد المذهب"),
}
_PATTERNS = {k: re.compile(_W + "(?:" + p + ")" + _E) for k, (p, _, _) in SECTS.items()}
_NEGATED = re.compile(r"(ليس ب|لم يكن|غير|لا ان|ولم يكن|وليس ب|بانه)\s*$")
_GROUP_OK = re.compile(r"(^|كان|وكان|هو|وهو|انه|انهم|[:،.\]\)\-])\s*$")
KHOEI_OPENING = 500
QUOTE_BEFORE, QUOTE_AFTER = 45, 20


_SAME = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})


def _fold(text):
    """The text matched against, and where each of its characters stands in the original, so
    the quote is cut from the book's own words and not from this folded copy of them."""
    out, where = [], []
    for position, char in enumerate(text or ""):
        if _MARKS.match(char):
            continue
        out.append(char.translate(_SAME))
        where.append(position)
    return "".join(out), where


def _readings():
    """({(entry, sect)} struck, {(entry, sect): al-Khoei's words against the charge})."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "narrators",
                        "madhhab_readings.json")
    with open(path) as handle:
        held = json.load(handle)
    return ({(r["source_key"], r["sect"]) for r in held["struck"]},
            {(r["source_key"], r["sect"]): r["quote_ar"] for r in held["objections"]})


STRUCK, OBJECTIONS = _readings()


def read(entries):
    """[{sect, label, label_ar, books: [{book, book_title, book_title_ar, quote_ar}]}]."""
    found = {}
    for entry in entries or []:
        original = entry.get("text_ar") or ""
        text, where = _fold(original)
        if entry.get("book") == "khoei":
            text = text[:KHOEI_OPENING]
        for sect, pattern in _PATTERNS.items():
            for match in pattern.finditer(text):
                before = text[max(0, match.start() - 14):match.start()]
                if _NEGATED.search(before):
                    continue
                if (entry.get("source_key"), sect) in STRUCK:
                    break
                if match.group(0).startswith("من ") and not _GROUP_OK.search(
                        text[max(0, match.start() - 12):match.start()]):
                    continue
                books = found.setdefault(sect, {})
                if entry.get("book") in books:
                    break
                start = max(0, match.start() - QUOTE_BEFORE)
                end = min(len(text), match.end() + QUOTE_AFTER)
                cut_start = where[start] if start else 0
                cut_end = where[end] if end < len(where) else len(original)
                # whole words only: a quote that opens on «نَ،» reads as a broken page
                while cut_start > 0 and not original[cut_start - 1].isspace():
                    cut_start -= 1
                while cut_end < len(original) and not original[cut_end].isspace():
                    cut_end += 1
                quote = " ".join(original[cut_start:cut_end].split())
                books[entry.get("book")] = {
                    "book": entry.get("book"),
                    "book_title": entry.get("book_title"),
                    "book_title_ar": entry.get("book_title_ar"),
                    "quote_ar": ("… " if start else "") + quote + (" …" if end < len(where) else ""),
                }
                break
    # A charge al-Khoei goes on to reject stands beside his rejection, in his words: the page
    # printed al-Kashshī's «ناووسي» for Abān b. ʿUthmān and never that al-Khoei holds it a
    # copyist's error for «القادسية».
    for entry in entries or []:
        for sect, books in found.items():
            quote = OBJECTIONS.get((entry.get("source_key"), sect))
            if quote:
                books[entry.get("book")] = {
                    "book": entry.get("book"), "book_title": entry.get("book_title"),
                    "book_title_ar": entry.get("book_title_ar"),
                    "quote_ar": "… " + quote + " …", "rejects": True}
    return [{"sect": sect, "label": SECTS[sect][1], "label_ar": SECTS[sect][2],
             "books": list(books.values())}
            for sect, books in found.items()]
