#!/usr/bin/env python3
"""A few words that tell apart the pages of men who share a name, for their <title>.

Some 440 names are each borne by two or more narrator pages, so their search results read the
same. Each such man gets, where his own entries give one, a note in each language:

  a. more of his lineage, or a nisba or city, as the words after his name in his own entry have it
  b. the Imam among whose companions a book lists him
  c. his kunya
  d. a teacher or a pupil his entry names

The first of these that is not also true of another man of the group is taken. Nothing is
inferred: every note rests on words of one of his entries (or the chapter a book lists him in),
and a man whose entries give nothing of the kind gets no note. The Arabic note is judged among
the men with the same Arabic heading, the English among those with the same English one.

Usage:
    python3 scripts/narrators/title_notes.py --es-host http://localhost:9202 \
        --index rewayaat_narrators_k57 --out /tmp/title_notes.json
"""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import os
import re
import sys
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imams  # noqa: E402
import imams_said  # noqa: E402
import khoei_relations  # noqa: E402
import lineage  # noqa: E402
import transliterate  # noqa: E402
from narrator_schema import imam_generations, normalize_arabic  # noqa: E402

LIMIT = 50
RULES = ("lineage", "nisba", "imam", "kunya", "teacher", "pupil")

IMAM_EN = ["the Prophet", "Ali", "al-Hasan", "al-Husayn", "al-Sajjad", "al-Baqir", "al-Sadiq",
           "al-Kazim", "al-Rida", "al-Jawad", "al-Hadi", "al-Askari", "the Mahdi"]
IMAM_AR = ["النبي", "علي", "الحسن", "الحسين", "السجاد", "الباقر", "الصادق", "الكاظم", "الرضا",
           "الجواد", "الهادي", "العسكري", "المهدي"]

_MARKS = re.compile(r"[ً-ْٰـ]")
_ASIDE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|[\"«»*'\d/]")
_KUNYA_WORDS = {"ابو", "أبو", "أبي", "ابي", "أبا", "ابا"}
# A name word that takes the next one with it: «عبد الله», «أبي حمزة», «شهر آشوب».
_OPENS_TWO = _KUNYA_WORDS | {"عبد", "عبيد", "أم", "ام", "آل", "شهر", "زين", "صاحب", "ذي", "ذو", "ما"}
_CLOSES_TWO = {"الله", "الدين", "الإسلام", "الاسلام"}
# «ابن أخي فلان», «ابن عم فلان»: how he is related to somebody, not a link of his own line.
_NOT_A_FATHER = {"أخي", "اخي", "أخيه", "أخ", "أخت", "اخت", "أخته", "عم", "عمه", "خال", "خاله",
                 "بنت", "ابنة", "امرأة", "امراة", "زوجة", "فلان", "عمر و"}
_NOT_NISBA = {
    "الذي", "التي", "الآتي", "الاتي", "الماضي", "الثاني", "القاضي", "الراوي", "الوصي", "المهدي",
    "التقي", "النقي", "الزكي", "المرتضي", "المرتضى", "الشيخ", "الكشي", "النجاشي", "البرقي",
    "العقيقي", "الغضائري", "الدعاء",
    # what he believed, which is a judgement on him
    "الواقفي", "الزيدي", "العامي", "الفطحي", "البتري", "الناووسي", "الكيساني", "الغالي",
    "الإمام", "الامام", "الإمامي", "الامامي", "السني", "الشيعي", "الخارجي", "المرجئي", "المرجي", "المخالف",
    "العثماني",
}
_BARE_NISBA = {"كوفي", "بصري", "قمي", "رازي", "مدني", "مكي", "بغدادي", "واسطي"}


def _clean(text):
    text = _MARKS.sub("", text or "")
    for _ in range(2):
        text = _ASIDE.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"^[\s\-–.]+", "", text)


def _fold(word):
    word = normalize_arabic(word)
    if word in ("ابن",):
        return "بن"
    if word in ("ابي", "ابا"):
        return "ابو"
    return word


def _folded(text):
    return " ".join(_fold(w) for w in re.findall(r"[ء-ي]+", _MARKS.sub("", text or "")))


def _holds(haystack, needle):
    return bool(needle) and f" {needle} " in f" {haystack} "


def fold_en(name):
    text = unicodedata.normalize("NFKD", name or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return " ".join(re.sub(r"[ʿʾ'‘’`]", "", text).split())


def _nisba_stem(word):
    """«الكوفي», «كوفي» and «الكوفة» are one thing said of a man."""
    word = _fold(word)
    word = word[2:] if word.startswith("ال") else word
    return re.sub(r"[يه]+$", "", word)


def _is_nisba(word, after_article=True):
    if word in _BARE_NISBA:
        return True
    if not word.startswith("ال") or len(word) <= 4 or word in _NOT_NISBA:
        return False
    return word.endswith("ي") or (len(word) == 6 and word[4] == "ا")   # «العطار», a trade


def after_name(text, name):
    """What the words following «name» say, where «text» opens on it; None where it does not.

    {"links": ["بن X", ...], "nisbas": [...], "kunyas": ["X", ...], "text": the words read}
    Reading stops at the first word that is none of the three, so nothing is taken from a
    remark, a grade, a cross-reference or another man's name further on.
    """
    cleaned = _clean(text)
    tokens = re.findall(r"[ء-ي]+|[،,:.؛=\-]", cleaned)
    mine = [_fold(w) for w in re.findall(r"[ء-ي]+", _clean(name))]
    i = 0
    for word in mine:
        while i < len(tokens) and tokens[i] in "،,":
            i += 1
        if i >= len(tokens) or _fold(tokens[i]) != word:
            return None
        i += 1
    out = {"links": [], "nisbas": [], "kunyas": []}
    lineal, end = True, i
    stops = ".؛=-"

    def unit(j):
        """The name starting at token j, and where it ends."""
        words = []
        while j < len(tokens) and tokens[j] not in "،,:.؛=-":
            words.append(tokens[j])
            j += 1
            if words[-1] in _OPENS_TWO:
                continue
            if j < len(tokens) and tokens[j] in _CLOSES_TWO:
                words.append(tokens[j])
                j += 1
            break
        if not words or words[-1] in _OPENS_TWO:
            return None, j
        return words, j

    while i < len(tokens):
        word = tokens[i]
        if word in stops:
            break
        if word in "،,:":
            lineal = False
            i += 1
            continue
        if word in ("بن", "ابن"):
            words, j = unit(i + 1)
            if not words or words[0] in _NOT_A_FATHER or words[0] in ("عليه", "عليهما"):
                break
            if lineal:
                out["links"].append("بن " + " ".join(words))
            i = end = j
        elif word in ("يكنى", "يكني", "المكنى", "وكنيته", "كنيته"):
            j = i + 1
            if j < len(tokens) and tokens[j] in ("ب", "أيضا"):
                j += 1
            if j >= len(tokens) or tokens[j] not in _KUNYA_WORDS | {"بأبي", "بابي"}:
                break
            words, j = unit(j + 1)
            if not words:
                break
            out["kunyas"].append(" ".join(words))
            lineal, i, end = False, j, j
        elif word in ("أبو", "ابو"):
            words, j = unit(i + 1)
            if not words:
                break
            out["kunyas"].append(" ".join(words))
            lineal, i, end = False, j, j
        elif _is_nisba(word):
            out["nisbas"].append(word)
            lineal = False
            i = end = i + 1
        else:
            break
    out["text"] = " ".join(tokens[:end]).replace(" ،", "،").replace(" :", ":")
    return out


def _romanise(arabic, learned):
    """The English of «arabic», only where the corpus prints every word of it."""
    words = arabic.split()
    if not words or any(transliterate.strip(w) not in learned for w in words):
        return None
    return transliterate.respell(arabic, transliterate.english_for(arabic, learned))


def _opens_on_him(entry, doc):
    head = _folded(_clean(entry.get("text_ar")))[:120].split()
    name = _folded(doc.get("display_ar")).split()
    return head[:2] == name[:2]


class Man:
    """What one man's page says of him, and, read more widely, what may be true of him."""

    def __init__(self, doc):
        self.doc = doc
        self.entries = [e for e in doc.get("entries") or [] if e.get("text_ar")]
        own = [e for e in self.entries if e.get("is_printed_entry", True)]
        name = doc.get("display_ar") or ""
        self.readings = []                              # (reading, source_key)
        for entry in own:
            found = after_name(entry["text_ar"], name)
            if found:
                self.readings.append((found, entry.get("source_key")))
        # A lineage the page already holds, where an entry's words hold it too.
        nasab = doc.get("nasab_ar")
        if nasab:
            found = after_name(nasab, name)
            flat = _folded(nasab)
            held = next((e for e in own if _holds(_folded(e["text_ar"])[:300], flat)), None)
            if found and held:
                self.readings.append((found, held.get("source_key")))
        self.texts = [_folded(e["text_ar"]) for e in self.entries]
        self.listed = self._listed(own)

        # Wider, for refusing a note that may be true of another man.
        names = [doc.get("display_ar"), doc.get("nasab_ar"), *(doc.get("headings_ar") or []),
                 *(doc.get("names_ar") or [])]
        wide = [r for r, _ in self.readings]
        for other in filter(None, names):
            words = _clean(other).split()
            for cut in range(1, len(words)):
                found = after_name(other, " ".join(words[:cut]))
                if found and words[cut] in ("بن", "ابن"):
                    mine = _folded(name).split()
                    if _folded(" ".join(words[:cut])).split() == mine:
                        wide.append(found)
        self.all_links = [[_folded(link) for link in r["links"]] for r in wide if r["links"]]
        stems = {_nisba_stem(w) for r in wide for w in r["nisbas"]}
        stems |= {_nisba_stem(w) for w in doc.get("nisbas_ar") or []}
        for n in filter(None, names):
            stems |= {_nisba_stem(w) for w in _clean(n).split() if _is_nisba(w)}
        for city in doc.get("cities_or_tribes") or []:
            stems |= {_nisba_stem(w) for w in re.split(r"[\s،,]+", city.get("value_ar") or "") if w}
        for text in self.texts:
            stems |= {_nisba_stem(w) for w in text.split()[:25]
                      if w.startswith("ال") and w.endswith("ي")}
        self.all_stems = stems
        self.all_kunyas = {_folded(k) for r in wide for k in r["kunyas"]}
        for k in (doc.get("kunyahs_ar") or []) + (doc.get("kunyahs_reported_ar") or []):
            self.all_kunyas.add(_folded(" ".join(_clean(k).split()[1:])))
        for n in filter(None, names):
            words = _clean(n).split()
            self.all_kunyas |= {_folded(words[i + 1]) for i in range(len(words) - 1)
                                if words[i] in ("أبو", "ابو") and (i == 0 or words[i - 1] != "بن")}
        self.all_imams = set(doc.get("imam_ordinals") or []) | set(self.listed)

    def _listed(self, own):
        """{ordinal: (the words that list him, source_key)}: chapters and «من أصحاب» only."""
        out = {}

        def take(words, key, ordinals=None):
            for k in imam_generations(words) if ordinals is None else ordinals:
                out.setdefault(k, (words, key))

        for row in self.doc.get("generations") or []:
            value = row.get("value") or ""
            if re.match(r"(?:أصحاب|باب|أسماء|من روى)", value):
                take(value, row.get("source_key"))
        for entry in own:
            if not _opens_on_him(entry, self.doc):
                continue
            key = entry.get("source_key")
            raw = re.sub(r"\s+", " ", _MARKS.sub("", entry["text_ar"]))
            found = re.match(r"(?P<mid>[^\".]{0,110}?)(?<!\w)(?P<say>من أصحاب [^،.؛:()\[]{3,60})", raw)
            if found and not re.search(r"رو[ىي]|قال|(?<!\w)عن |ترجمة|والد|أخو|أخي|ابنه|أبوه|غير |أن |إن ",
                                       found.group("mid")):
                take(found.group("say"), key)
            if entry.get("book") == "khoei":
                for k, words in imams_said.filed_by_khoei(entry["text_ar"]).items():
                    take(words, key, [k])
            if entry.get("book") == "ardabili":
                head = re.split(r"(?<!\w)(?:عن|عنه|روى)(?!\w)", raw[:120])[0]
                for bracket in re.finditer(r"[(\[]([^)\]]{1,20})[)\]]", head):
                    letters = [w for w in re.split(r"[\s.،]+", bracket.group(1)) if w]
                    if letters and all(w in imams_said.SIGLA for w in letters):
                        take(raw[:bracket.end()].strip(), key,
                             [imams_said.SIGLA[w] for w in letters])
        kept = set(self.doc.get("imam_ordinals") or [])
        rejected = set((self.doc.get("life") or {}).get("imams_rejected") or [])
        names = (self.doc.get("life") or {}).get("imams") or []
        ordinals = sorted(kept)
        if len(ordinals) == len(names):
            kept -= {o for o, n in zip(ordinals, names) if n in rejected}
        return {k: v for k, v in out.items() if k in kept and k < len(IMAM_AR)}


def _extends(links, mine):
    return len(links) >= len(mine) and all(
        all(lineage.same_word(a, b) for a, b in zip(x.split(), y.split()))
        and len(x.split()) == len(y.split()) for x, y in zip(links, mine))


def _lineages(man, others, learned):
    """Shortest runs of his lineage that no other man's lineage starts with."""
    for reading, key in man.readings:
        links = reading["links"]
        for n in range(1, len(links) + 1):
            mine = [_folded(x) for x in links[:n]]
            # his own entries must not disagree about these links
            if any(not _extends(theirs[:n], mine[:len(theirs)]) for theirs in man.all_links):
                break
            if any(_extends(theirs, mine) for other in others for theirs in other.all_links):
                continue
            arabic = " ".join(links[:n])
            yield arabic, _romanise(arabic, learned), reading["text"], key
            break


def _nisbas(man, others, learned):
    for reading, key in man.readings:
        for word in reading["nisbas"]:
            stem = _nisba_stem(word)
            if any(stem in other.all_stems for other in others):
                continue
            # «كوفي» is romanised as the corpus prints it, «al-Kufi»
            full = word if word.startswith("ال") else "ال" + word
            yield word, _romanise(full, learned), reading["text"], key


def _imam_notes(man, others, learned):
    ordinals = sorted(man.listed)
    for size in (1, 2):
        for chosen in combinations(ordinals, size):
            if any(set(chosen) <= other.all_imams for other in others):
                continue
            words = " | ".join(dict.fromkeys(man.listed[o][0] for o in chosen))
            keys = ", ".join(dict.fromkeys(str(man.listed[o][1]) for o in chosen))
            arabic = "من أصحاب " + " و".join(IMAM_AR[o] for o in chosen)
            english = "listed among the companions of " + " and ".join(IMAM_EN[o] for o in chosen)
            yield arabic, english, words, keys


def _kunyas(man, others, learned):
    given = {_folded(k) for r, _ in man.readings for k in r["kunyas"]}
    given |= {_folded(" ".join(_clean(k).split()[1:])) for k in man.doc.get("kunyahs_ar") or []}
    given.discard("")
    if len(given) != 1:
        return
    for reading, key in man.readings:
        for kunya in reading["kunyas"]:
            if any(_folded(kunya) in other.all_kunyas for other in others):
                return
            arabic = "أبو " + kunya
            yield arabic, _romanise(arabic, learned), reading["text"], key
            return


def _ambiguous(name):
    folded = normalize_arabic(name)
    folded = re.sub(r"^(?:ابو|ابا) ", "ابي ", folded)
    return folded in imams.SHARED or bool(imams.identify(folded))


def _stated_in(man, name, side):
    """The words of his entry that name «name» as a teacher or a pupil of his."""
    for entry in man.entries:
        # an entry al-Khoei says is on several men names no one man's teachers
        if not entry.get("is_printed_entry", True) or (
                entry.get("book") == "khoei"
                and khoei_relations.shared_by_many(entry["text_ar"])):
            continue
        text = " ".join(re.findall(r"[ء-ي]+|[.:؛]", _MARKS.sub("", entry["text_ar"])))
        words = r"\s+".join(map(re.escape, _MARKS.sub("", name).split()))
        words = re.sub(r"^(?:أبو|أبي|أبا)(?=\\s)", "أب[ويا]", words)
        verb = r"(?:روى|روت|يروي)" if side == "from" else r"(?:روى|روت|يروي|وروى)(?: كتابه)? عنه"
        opening = r"(?<!\w)و?" + verb + (r" عن " if side == "from" else r" ")
        # a list runs «عن فلان، وعن فلان، وفلان»; a second «عن» starts the chain behind the first
        between = r"(?:(?!(?<!\w)عن |[.:؛]|(?<!\w)و?(?:روى|روت) ).){0,90}?"
        found = re.search(opening + between + r"(?<!\w)(?:و(?:عن )?)?" + words + r"(?!\w)", text)
        # «وأخوه روى عن فلان» is said of the brother
        # «بواسطة فلان» is at a remove, and «روى عن كل منهما فلان» runs the other way
        if (found and not re.search(r"بواسطة|كل من|منهما|منهم ", found.group(0).split(name.split()[-1])[0])
                and not re.search(r"(?:أخوه|أخيه|ابنه|أبوه|أبيه)\s*$", text[:found.start()])):
            return found.group(0), entry.get("source_key")
    return None


def _relations(side, fields):
    def make(man, others, learned):
        rows = []
        for field in fields:
            rows = [r for r in man.doc.get(field) or []
                    if r.get("name_ar") and len(r["name_ar"].split()) > 1 
                    and r.get("kind") != "imam" and not r.get("unsaid")
                    and (not field.startswith("chain") or r.get("books"))
                    and not _ambiguous(r["name_ar"])]
            if rows:
                break
        rows.sort(key=lambda r: (-len(r["name_ar"].split()), r["name_ar"]))
        verb_ar, verb_en = (("عن ", "narrates from ") if side == "from"
                            else ("روى عنه ", "narrated by "))
        both = ((side == "from" and ("narrated_from", "chain_from"))
                or ("narrated_to", "chain_to"))
        for row in rows:
            # «روى عنه أبو بصير», «عن أبي بصير»
            name = re.sub(r"^(?:أبو|أبي|أبا) ", "أبو " if side == "to" else "أبي ", row["name_ar"])
            folded = _folded(name)
            if any((row.get("person_id") and r.get("person_id") == row["person_id"]) or _holds(_folded(r.get("name_ar")), folded)
                   or _holds(folded, _folded(r.get("name_ar")))
                   for other in others for f in both for r in other.doc.get(f) or []):
                continue
            if any(_holds(text, folded) for other in others for text in other.texts):
                continue
            stated = _stated_in(man, row["name_ar"], side)
            if not stated:
                continue
            # as the entry prints him, not as the page he is linked to is headed: «الحسين بن يسار»
            # is not to read «al-Husayn ibn Bashshar» here
            english = _romanise(re.sub(r"^(?:أبي|أبا) ", "أبو ", name), learned)
            yield verb_ar + name, verb_en + english if english else None, stated[0], stated[1]
    return make


_MAKERS = (("lineage", _lineages), ("nisba", _nisbas), ("imam", _imam_notes), ("kunya", _kunyas),
           ("teacher", _relations("from", ("narrated_from", "chain_from"))),
           ("pupil", _relations("to", ("narrated_to", "chain_to"))))


def groups(documents, field):
    """{folded name: [documents]} for the names two or more live pages are headed by."""
    fold = fold_en if field == "display_en" else _folded
    out = defaultdict(list)
    for doc in documents:
        if not doc.get("moved_to") and doc.get(field):
            out[fold(doc[field])].append(doc)
    return {k: v for k, v in out.items() if k and len(v) > 1}


def compute(documents, learned=None):
    """{person_id: {"en"|"ar": {"note", "rule", "words", "source_key"}}}."""
    learned = learned or transliterate.load()
    documents = list(documents)
    men = {}
    out = defaultdict(dict)
    for language, field in (("en", "display_en"), ("ar", "display_ar")):
        for members in groups(documents, field).values():
            for doc in members:
                if doc["person_id"] not in men:
                    men[doc["person_id"]] = Man(doc)
            chosen = {}
            for doc in members:
                if doc.get("kind") == "imam":
                    continue
                man = men[doc["person_id"]]
                others = [men[d["person_id"]] for d in members if d is not doc]
                pick = _first(man, others, language, field, learned)
                if pick:
                    chosen[doc["person_id"]] = pick
            # two men must never end with the same words
            fold = fold_en if language == "en" else _folded
            said = Counter(fold(p["note"]) for p in chosen.values())
            for pid, pick in chosen.items():
                if said[fold(pick["note"])] == 1:
                    out[pid][language] = pick
    return dict(out)


def _first(man, others, language, field, learned):
    fold = fold_en if language == "en" else _folded
    title = fold(man.doc[field])
    for rule, make in _MAKERS:
        for arabic, english, words, key in make(man, others, learned):
            note = english if language == "en" else arabic
            if not note or len(note) > LIMIT:
                continue
            # it must add something to the name the title already prints
            said = fold(re.sub(r"^(?:ibn |بن )", "", note))
            if _holds(title, said) or _holds(title, fold(note)):
                continue
            return {"note": note, "rule": rule, "words": words, "source_key": key}
    return None


def apply(documents, learned=None):
    """Sets title_note_en and title_note_ar where a man has one; returns counts for the log."""
    notes = compute(documents, learned)
    counts = Counter()
    for doc in documents:
        for language in ("en", "ar"):
            doc.pop(f"title_note_{language}", None)
            pick = notes.get(doc.get("person_id"), {}).get(language)
            if pick:
                doc[f"title_note_{language}"] = pick["note"]
                counts[f"title notes ({language}) from {pick['rule']}"] += 1
    return counts


def scan(es_host, index):
    """Every live document of «index», read page by page."""
    body = {"size": 2000, "query": {"match_all": {}}, "sort": ["person_id"]}
    while True:
        request = urllib.request.Request(f"{es_host}/{index}/_search", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            hits = json.load(response)["hits"]["hits"]
        if not hits:
            return
        yield from (h["_source"] for h in hits if not h["_source"].get("moved_to"))
        body["search_after"] = hits[-1]["sort"]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--es-host", default="http://localhost:9200")
    parser.add_argument("--index", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    notes = compute(scan(args.es_host, args.index))
    with open(args.out, "w") as handle:
        json.dump(notes, handle, ensure_ascii=False, indent=1)
    print(Counter((lang, pick["rule"]) for v in notes.values() for lang, pick in v.items()))


if __name__ == "__main__":
    main()
