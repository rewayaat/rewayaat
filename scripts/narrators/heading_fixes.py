"""The headings a page prints, cleared of the digitisation's slips.

A page is headed by the name its main book files the man under, as that book's digitised text
prints it. The text is kept exactly as printed; the heading above it is ours, and a reader
should not meet «محمد بن أحمتد بن خاقان» there when the books mean «أحمد».

Two kinds of correction, applied last so nothing keyed on the printed names moves:

* `scripts/data/narrators/heading_corrections.json`: slips read one by one, each with the words
  of another book on the same page that print the name right, or the reason it is certain
  without one («القاسم بن بزيد بن معاوية العجلي» is the son of Burayd b. Muʿāwiya al-ʿIjlī).
* Spelling conventions of the printed editions («الصيرفى», «عطيه», «أسماعيل», «محمّد»): a word
  is written the way the books' own headings write it at least ten times as often. Frequency,
  not a rule about letters: «موسى» keeps its alif maqṣūra and «بابويه» its hāʾ because the books
  write them that way.

A correction gives `from` and `to`, replaced wherever the page prints the slip, or `heading`, the
whole heading, where the same words are right inside another name («أبي بكر» heads a page as
«أبو بكر», but stays in «عبد الله بن أبي بكر»).

The forms searched by are kept, with the corrected heading added to them.
"""
import json
import os
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
CORRECTIONS = os.path.join(HERE, "..", "data", "narrators", "heading_corrections.json")

_MARKS = re.compile(r"[ً-ْٰ]")   # ḥarakāt, shadda, sukūn, dagger alif
#: how much commoner the standard spelling must be in the books' own headings
RATIO = 10
FLOOR = 10


def _variants(word):
    """Spellings of one word that differ only by an edition's convention."""
    out = set()
    if word.endswith("ى"):
        out.add(word[:-1] + "ي")
    if word.endswith("ه"):
        out.add(word[:-1] + "ة")
    prefix = "ال" if word.startswith("ال") and len(word) > 3 else ""
    stem = word[len(prefix):]
    if stem[:1] == "ا":
        out |= {prefix + "أ" + stem[1:], prefix + "إ" + stem[1:]}
    if stem[:1] in ("أ", "إ"):
        out.add(prefix + ("إ" if stem[0] == "أ" else "أ") + stem[1:])
    return out


def _counts(documents):
    tokens = Counter()
    for doc in documents:
        for entry in doc.get("entries") or []:
            tokens.update(_MARKS.sub("", entry.get("heading_ar") or "").split())
    return tokens


def tidy(heading, tokens):
    """The heading with each word in the spelling the books' headings mostly use."""
    words = []
    for word in _MARKS.sub("", heading).split():
        have = tokens[word]
        best = max(((tokens[v], v) for v in _variants(word)), default=(0, word))
        words.append(best[1] if best[0] >= FLOOR and best[0] >= RATIO * max(have, 1) else word)
    return " ".join(words)


def _load():
    if not os.path.exists(CORRECTIONS):
        return {}
    by_person = {}
    for fix in json.load(open(CORRECTIONS)):
        by_person.setdefault(fix["person"], []).append(fix)
    return by_person


def _fixed(text, fixes, tokens):
    if not text:
        return text
    for fix in fixes:
        if fix.get("from"):
            text = text.replace(fix["from"], fix["to"])
    return tidy(text, tokens)


def apply(documents, slugify):
    """Correct the printed headings in place; returns counts for the build log.

    A correction that also gives `en` renames the English heading, the slug with it (the old
    slug redirects to the new one) and the English blurb that names him."""
    counts = Counter()
    tokens = _counts(documents)
    by_person = _load()
    renamed = {}
    renamed_en = {}
    for doc in documents:
        if doc.get("moved_to"):
            continue
        fixes = by_person.get(doc.get("person_id"), [])
        before = doc.get("display_ar")
        after = next((f["heading"] for f in fixes if f.get("heading")), None) \
            or _fixed(before, fixes, tokens)
        for entry in doc.get("entries") or []:
            entry["heading_ar"] = _fixed(entry.get("heading_ar"), fixes, tokens)
            if entry.get("same_work_other_headings"):
                entry["same_work_other_headings"] = [
                    _fixed(h, fixes, tokens) for h in entry["same_work_other_headings"]]
        if doc.get("headings_ar"):
            doc["headings_ar"] = list(dict.fromkeys(
                _fixed(h, fixes, tokens) for h in doc["headings_ar"]))
        if fixes and doc.get("names_ar"):
            # A read slip is no name of his; the printed form stays only in search_ar.
            doc["names_ar"] = list(dict.fromkeys(
                _fixed(n, fixes, tokens) for n in doc["names_ar"]))
        also = doc.get("also_named") or {}
        for name in also.get("names") or []:
            if name.get("ar"):
                name["ar"] = after if name["ar"] == before else _fixed(name["ar"], fixes, tokens)
        if also.get("names"):
            seen = set()
            also["names"] = [n for n in also["names"]
                             if not (n.get("ar") in seen or seen.add(n.get("ar")))]
        english = next((f["en"] for f in fixes if f.get("en")), None)
        if english:
            # His heading is one of the chips, and carries the corrected English with it.
            for name in also.get("names") or []:
                if name.get("ar") == after:
                    name["en"] = english
        if english and english != doc.get("display_en"):
            old_en = doc.get("display_en")
            doc["display_en"] = english
            doc["slug"] = slugify(english)
            if old_en and doc.get("blurb"):
                doc["blurb"] = doc["blurb"].replace(old_en, english)
            renamed_en[doc["person_id"]] = (old_en, english, doc["slug"])
            counts["English headings corrected with them"] += 1
        if before and after != before:
            doc["display_ar"] = after
            if doc.get("blurb_ar"):
                doc["blurb_ar"] = doc["blurb_ar"].replace(before, after)
            for field in ("names_ar", "search_ar"):
                if isinstance(doc.get(field), list) and after not in doc[field]:
                    doc[field].append(after)
            renamed[doc["person_id"]] = (before, after)
            counts["headings corrected, read one by one" if fixes
                   else "headings put in the books' usual spelling"] += 1
    # Every other page that names a renamed man in a row prints the new heading too.
    for doc in documents:
        for field, rows in doc.items():
            if not isinstance(rows, list):
                continue
            for row in rows:
                if isinstance(row, dict) and row.get("person_id") in renamed \
                        and row.get("display_ar") == renamed[row["person_id"]][0]:
                    row["display_ar"] = renamed[row["person_id"]][1]
                    counts["rows on other pages renamed with him"] += 1
                if isinstance(row, dict) and row.get("person_id") in renamed_en:
                    old_en, english, slug = renamed_en[row["person_id"]]
                    if row.get("display_en") == old_en:
                        row["display_en"] = english
                    if "slug" in row:
                        row["slug"] = slug
    unused = {p for p in by_person if p not in renamed and p not in renamed_en}
    if unused:
        counts[f"heading corrections that changed nothing: {sorted(unused)}"] += 1
    return counts
