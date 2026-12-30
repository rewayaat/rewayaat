"""al-Khoei's headings, where the first extraction stopped at a bracket.

His Muʿjam prints another copy's reading of a name in brackets inside the name itself: «سعد (سعيد)
بن هبة الله». The extraction ended the heading at the first bracket and filed the man as «سعد».
That left pages headed by one bare word, and put «الحسن» or «أحمد» among the names of men whose
other books name them in full, where a bare name in a chain could be read as theirs.

The heading is put back as the book prints it, up to its colon:

* a bracket holding another reading of the word before it is left out of the name, and the name
  with that reading is kept as a second form: «سعد بن هبة الله», also «سعيد بن هبة الله»;
* a bracket holding words some copies add («الحسين بن (أبي) علي», «الحكم (بن) القتات») stays as
  printed, since leaving it out would settle what the book leaves open.
"""
from difflib import SequenceMatcher
import re

BRACKET = re.compile(r"\(([^()]*)\)")
LINK = ("بن", "ابن", "بنت", "أبي", "ابي", "أبو", "ابو")
_MARKS = re.compile(r"[ً-ْٰ]")


def _flat(text):
    return " ".join(_MARKS.sub("", text or "").split())


def printed(text):
    """The heading an entry opens with, up to the colon that ends it."""
    return _flat((text or "").split(":")[0])


def adds_words(heading, bracket):
    """Whether this bracket holds words a copy adds, and not another reading of one word."""
    inside, before = bracket.group(1).split(), heading[:bracket.start()].split()
    if not inside or not before:
        return True
    if inside[-1] in LINK or before[-1] in LINK:
        return True
    # «ثابت (الأنصاري) البناني»: a nisba beside a given name is an addition to it
    return inside[0].startswith("ال") and not before[-1].startswith("ال")


def _letters(word):
    """The word as an undotted hand writes it, which is how one reading passes into another."""
    word = word[2:] if word.startswith("ال") else word
    return word.translate(str.maketrans("بتثنيجخذضظغشزقفةأإآىئؤ", "ٮٮٮٮٮححدصطعسرٯٯهاااٮٮو"))


def is_reading_of(inside, before):
    """Whether a bracket's one word is the word before it in another copy, and not an honorific or
    a second nisba: «عمر (عمرو)», «قطن (قطر)», but not «الرضا (عليه السلام)», «البلاد (السلمي)»."""
    if len(inside.split()) != 1 or not before:
        return False
    return SequenceMatcher(None, _letters(inside), _letters(before)).ratio() >= 0.6


def readings(heading):
    """(the name, [the name in its other readings]) for a printed heading with brackets."""
    pieces, at = [], 0          # each piece: the word as printed, then its other readings
    for bracket in BRACKET.finditer(heading):
        pieces += [[w] for w in heading[at:bracket.start()].split()]
        at = bracket.end()
        # a second bracket after the same word is one more reading of it
        if adds_words(BRACKET.sub(" ", heading[:bracket.start()]) + bracket.group(0),
                      BRACKET.search(BRACKET.sub(" ", heading[:bracket.start()]) + bracket.group(0))):
            pieces.append([bracket.group(0)])
        else:
            pieces[-1].append(" ".join(bracket.group(1).split()))
    pieces += [[w] for w in heading[at:].split()]
    name = " ".join(p[0] for p in pieces)
    others = [" ".join(q[k] if q is p else q[0] for q in pieces)
              for p in pieces for k in range(1, len(p)) if is_reading_of(p[k], p[0])]
    return name, list(dict.fromkeys(o for o in others if o != name))


def mended(heading, text):
    """(the whole name, its other readings) where «heading» was cut at a bracket, or None."""
    heading, whole = _flat(heading), printed(text)
    if not heading or "(" in heading or not whole.startswith(heading):
        return None
    rest = whole[len(heading):].lstrip()
    if not rest.startswith("(") or whole.count("(") != whole.count(")") or len(whole.split()) > 16:
        return None
    return readings(whole)


def opening(heading, text):
    """The entry's text with its bracketed heading as the page prints it, for what follows its colon.

    «حفص بن عمر (عمرو): ابن بنان الثعلبي» goes on with his grandfather after the colon, and
    the rules that read on compare the words before the colon with the heading."""
    whole = printed(text)
    if "(" not in whole or not heading:
        return text
    if whole.count("(") != whole.count(")") or readings(whole)[0] != _flat(heading):
        return text
    return heading + text[text.index(":"):] if ":" in text else text


def mend_profiles(source, text_of):
    """Put every cut heading of al-Khoei's back, in the profiles; returns key → (cut, name, others).

    `text_of` gives an entry's own words (index_people.text_of)."""
    found = {}
    for key, profile in source.items():
        if not key.startswith("khoei:"):
            continue
        cut = profile.get("primary_arabic_name")
        mend = mended(cut, text_of(profile))
        if mend and mend[0] != _flat(cut):
            found[key] = (cut, *mend)
            profile["primary_arabic_name"] = mend[0]
        elif mend and mend[1]:
            found[key] = (cut, *mend)
    return found


def mend_person(person, found, source):
    """Carry the mended headings into the names a person holds; returns how many changed."""
    changed = 0
    for key in person.get("source_keys") or []:
        if key not in found:
            continue
        cut, name, others = found[key]
        pages = source[key].get("source_pages") or []
        for field in ("primary_names", "arabic_aliases"):
            for item in person.get(field) or []:
                if (isinstance(item, dict) and item.get("value") == cut
                        and item.get("source_book") == "khoei"
                        and (item.get("source_pages") or []) == pages):
                    item["value"] = name
        if person.get("anchor") == key and person.get("primary_arabic_name") == cut:
            person["primary_arabic_name"] = name
        person.setdefault("other_readings_ar", []).extend(o for o in others if o != name)
        changed += 1
    return changed


# A whole entry that is one short remark: «بشر بن أرطاة: تقدم في بسر.», «شفا: تقدمت ترجمته بعنوان …»,
# «أحمد بن سلام الله: = أحمد بن إبراهيم بن سلام الله.»
ONLY_POINTS = re.compile(
    r"^[^:]{2,70}:(?:[^:.]{0,45}:)?\s*(?:=|(?:قد\s+)?(?:تقدم|تقدمت|يأتي|تأتي|مر|مرت)\s)[^.]{2,110}\.?$")


def naming_key(anchor, entries, anchor_name=None):
    """The entry a page takes its name from: his anchor, unless that only sends the reader on.

    Joined to the entry it points at, «بشر بن أرطاة: تقدم في بسر» has nothing to say about him,
    and the page is Busr's, which is how al-Khoei heads the entry that does. The anchor may
    also be a record of the name alone, not shown as an entry; it then stands for the entry
    headed by the same name."""
    points = {e["source_key"]: bool(ONLY_POINTS.match(_flat(e.get("text_ar")))) for e in entries}
    if anchor in points:
        sends_on = points[anchor]
    else:
        named = [points[e["source_key"]] for e in entries
                 if anchor_name and _flat(e.get("heading_ar")) == _flat(anchor_name)]
        sends_on = bool(named) and all(named)
    if not sends_on:
        return anchor
    # Only an entry that prints this very name as another reading of its own heading: between
    # two headings that differ in more than that, the page keeps the name it has.
    said = _flat(next((e.get("heading_ar") for e in entries if e["source_key"] == anchor), None)
                 or anchor_name)
    for entry in entries:
        whole = printed(entry.get("text_ar"))
        if not points[entry["source_key"]] and whole.count("(") == whole.count(")") and any(
                said == other or said.startswith(other + " ") for other in readings(whole)[1]):
            return entry["source_key"]
    return anchor
