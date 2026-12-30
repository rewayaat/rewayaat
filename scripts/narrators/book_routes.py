"""Who took a man's book from him, read off the route al-Najāshī and al-Ṭūsī give to it.

«أخبرنا محمد بن محمد، عن ابن داود، قال: حدثنا الحسين بن علان، قال: حدثنا العاصمي، عنه»: al-ʿĀṣimī
took it from the man himself. Muḥammad b. Muḥammad is al-Najāshī's own teacher, four links away, and
the first reading had put him, and hundreds like him, among the pupils of the man the entry is on.
"""
import re
from collections import Counter

import khoei_relations as kr
import relations_check as rc

LINK = re.compile(r"(?:،?\s*(?:قال|قالا|قالوا)\s*:?\s*)?(?<!\S)و?(?:حدثنا|حدثني|أخبرنا|أخبرني|اخبرنا|اخبرني|أنبأنا|عن)(?!\S)")
ENDS = re.compile(r"(?<!\S)(?:جميعا\s+)?(?:عنه|به|بها|بهما|بذلك|بجميع|ب(?:ال)?(?:كتاب|كتب|نوادر|مسائل|نسخة|رسالة|أصل)\S*)(?![^\s.،:])|[.\"]|وله\s")
SAYS_IT = re.compile(r"(?:عنه|منهم|رواية|يرويه|رواه|رواها|يرويها|يروي عنه|رواه عنه|سمع منه)\s*(?::|،)?\s*(?:جماعة منهم\s*:?\s*)?$")
KIN = re.compile(r"^(?:أبيه|ابيه|عمه|جده|أخيه|اخيه|خاله|أبي|ابي|عمي|جدي|أخي)(?!\S)")
BOOKS = {"رجال النجاشي": "najashi", "الفهرست": "fihrist"}


def _is_him(name, own):
    """Whether this link is the man the entry is on: by his name, under his kunya, or as «أبيه»."""
    name = re.sub(r"[\[\]()0-9]", " ", name).strip(" ،:")
    if not name:
        return True
    if KIN.match(name) and len(name.split()) == 1:
        return True
    name = re.sub(r"^(?:أبيه|ابيه|عمه|جده|أخيه|خاله)\s+", "", name)
    bare = re.sub(r"^[أا]ب[ويى]\s+(?:عبد\s+)?\S+\s+(?=\S)", "", name)
    return any(rc.fits(n, full) or rc.fits(full, n) for n in {name, bare} for full in own
               if full and len(rc.words(n)) > (0 if n == name else 1))


def _hops(route, by_him, own):
    """The links between a name and the man, given what the route says after the name."""
    links = list(LINK.finditer(route))
    names = [re.split(r"[،:]", route[a.end():b.start() if b else None].strip())[0]
             for a, b in zip(links, links[1:] + [None])]
    if by_him:
        return len(links)
    for place in range(len(names) - 1, -1, -1):
        if _is_him(names[place], own):
            return place
    return max(len(links) - 1, 0)       # «حدثنا فلان بكتابه»: the last named is he, however he is written


def distance(text, name, own):
    """How many links stand between this name and the man, at the nearest place the text has it; None: not there."""
    text, best = re.sub(r"\s+", " ", kr._flat(text)), None
    folded, sought = kr._fold(text), kr._fold(name)
    if len(folded) != len(text):
        text = folded
    if not sought:
        return None
    for found in re.finditer(r"(?<!\S)[وف]?" + re.escape(sought) + r"(?![^\s.،:)\]])", folded):
        if SAYS_IT.search(folded[max(0, found.start() - 40):found.start()]) or \
                re.search(r"رو[يى] عنه[^.]*$", folded[max(0, found.start() - 160):found.start()]):
            return 0
        rest = text[found.end():]
        end = ENDS.search(rest)
        route = rest[:end.start()] if end else rest[:300]
        by_him = bool(end and "عنه" in end.group())
        if not end and not LINK.search(route):
            continue
        hops = _hops(route, by_him, own)
        best = hops if best is None else min(best, hops)
    return best


_NO_NAME = re.compile(r"(?<!\S)(?:قال|شئ|شيء|له|رواه|رجل|جماعة|عدة|غيره|غير|ذكره|بعض|من|هذا|كتابه|كتاب|السلام|إلا|إجازة|قراءة|رجاله|رواياته|برواياته|سنة|أيام|بغداد|قاص|احد|أحد|سماعه|عشر\S*|عشرين|ثلاثين|سبعين|مائة|مائتين|\S+مائة)(?!\S)|^(?:و|ال)?\S\S?$|بن بن")
_AFTER = re.compile(r"\s*(?:(?<!\S)(?:جميعا|كلهم|رضي|رحمه|رحمهما|قالا?|قالوا|في|أنه|إجازة|قراءة|سنة|بها|هذا|المعروف|يعرف|و?كان|عمن|بن\s*$)(?!\S)|[(\[،:0-9]).*$")


def _named(name, before):
    """The names in one link: «ابن أبي عمير وصفوان جميعا» is two; «أبيه» is «والد» of the link before."""
    name = re.sub(r"\s+", " ", re.sub(r"(?<=\S)\s[0-9]+(?=\s)", "", name)).strip(" ،:")
    kin = KIN.match(name)
    if kin and len(name.split()) == 1:
        said = {"أبي": "أبيه", "ابي": "أبيه", "ابيه": "أبيه"}.get(name, name)
        whose = _named(before, "") if before else []
        return [kr.KIN_OF[said] + " " + whose[0]] if said in kr.KIN_OF and len(whose) == 1 \
            and not whose[0].startswith("والد") else []
    out = []
    for part in re.split(r"\s+و(?=(?:(?:ال|أ|إ|ا|م|ع|ص|ي|س|ح|ج|ف|ه|ز|ب|ق|ن|خ|ر|د|ث|ك|ط|ش|غ)\S{2,}))", name):
        part = re.sub(r"^(?:معلمنا|شيخنا|أستاذنا|استاذنا)\s+", "", _AFTER.sub("", part).strip(" ،:"))
        if part and not _NO_NAME.search(part) and len(part.split()) <= 9 and not KIN.match(part):
            out.append(part)
    return out


def takers(text, own):
    """The names that stand next to the man at the end of each route: those who took from him."""
    text, out = re.sub(r"\s+", " ", kr._flat(text)), []
    for piece in re.split(r"\.", text):
        links = list(LINK.finditer(piece))
        if len(links) < 2:
            continue
        names = [re.split(r"[،:]", piece[a.end():b.start() if b else None].strip())[0].strip()
                 for a, b in zip(links, links[1:] + [None])]
        end = ENDS.search(piece[links[-1].end():])
        if end and "عنه" in end.group():
            last = re.split(r"[،:]", piece[links[-1].end():][:end.start()])[0].strip()
            out += _named(last, names[-2])
            continue
        for place in range(len(names) - 1, 0, -1):
            if _is_him(names[place], own) and not KIN.match(names[place]):
                out += _named(names[place - 1], names[place - 2] if place > 1 else "")
                break
    return [n for n in dict.fromkeys(out) if not _is_him(n, own)]


_ENGLISH = {"رجال النجاشي": "Rijāl al-Najāshī", "الفهرست": "al-Fihrist"}


def _known_as(documents):
    """name -> the one page it leads to: his whole heading, or a name the rows lead to him every time."""
    headed, led = {}, {}
    for doc in documents:
        if doc.get("moved_to"):
            continue
        for name in {doc.get("display_ar"), *(doc.get("headings_ar") or [])} - {None}:
            headed.setdefault(kr._fold(name), set()).add(doc["person_id"])
        for field in ("narrated_from", "narrated_to", "chain_from", "chain_to"):
            for row in doc.get(field) or []:
                if row.get("person_id") and row.get("name_ar"):
                    led.setdefault(kr._fold(kr._nominative(row["name_ar"])), []).append(row["person_id"])
    known = {n: ids[0] for n, ids in led.items() if len(ids) >= 5 and len(set(ids)) == 1}
    for name, ids in headed.items():
        if len(ids) == 1 and len([w for w in rc.words(name) if w not in rc._GLUE and w != "بن"]) >= 3:
            known[name] = next(iter(ids))
    return known


def read_routes(documents):
    """The pupils on every page against the routes to his books: names from further up the route go,
    and the one who took the book from him, where no row shows him, is put in."""
    counts = {"from further up the route, taken off": 0, "who took his book from him, added": 0}
    known = _known_as(documents)
    borne = Counter(kr._fold(kr._nominative(r["name_ar"])) for d in documents for f in ("narrated_from", "narrated_to", "chain_from", "chain_to")
                    for r in d.get(f) or [] if r.get("name_ar"))
    pages = {d["person_id"]: d for d in documents if not d.get("moved_to")}
    for doc in pages.values():
        entries = doc.get("entries") or []
        own = [n for n in [doc.get("display_ar"), *(doc.get("headings_ar") or []),
                           *(e.get("heading_ar") for e in entries),
                           *(n for n in doc.get("names_ar") or [] if len(n.split()) > 1)] if n]
        texts = {}
        for entry in entries:
            texts.setdefault(entry.get("source_key", "").split(":")[0], []).append(entry.get("text_ar") or "")
        if not (texts.keys() & {"najashi", "fihrist"}):
            continue
        plain = None
        kept = []
        for row in doc.get("narrated_to") or []:
            books = set(row.get("books_ar") or [])
            names = [n for n in [row.get("name_ar"), *(row.get("spellings_ar") or [])] if n]
            if names and books & set(BOOKS) and books <= set(BOOKS) | {"معجم رجال الحديث", "جامع الرواة"}:
                far = [distance(t, n, own) for b in ("najashi", "fihrist") for t in texts.get(b, []) for n in names]
                far = [x for x in far if x is not None]
                if far and min(far) > 0:
                    if plain is None:
                        plain = {kr._fold(kr._nominative(n)) for t in texts.get("khoei", []) for n in kr.read(t)[1]}
                    if not {kr._fold(kr._nominative(n)) for n in names} & plain and not any(
                            distance(t, n, own) == 0 for t in texts.get("ardabili", []) for n in names) and not any(
                            re.search("عنه " + re.escape(kr._fold(n)), kr._fold(t))
                            for b in ("tusi", "kashshi") for t in texts.get(b, []) for n in names):
                        counts["from further up the route, taken off"] += 1
                        continue
            kept.append(row)
        if "narrated_to" in doc:
            doc["narrated_to"] = kept
        rows = [r for f in ("narrated_to", "chain_to") for r in doc.get(f) or []]
        have = [n for r in rows for n in [r.get("name_ar"), *(r.get("spellings_ar") or []), r.get("display_ar")] if n]
        for arabic, book in BOOKS.items():
            for text in texts.get(book, []):
                for name in takers(text, own):
                    name = kr._nominative(name)
                    if len(name.split()) == 1 and borne[kr._fold(name)] < 3:
                        continue            # one word no other page has as a name: «خمام», «قاص»
                    if any(kr._fold(name) == kr._fold(kr._nominative(h)) or rc.fits(name, h) or rc.fits(h, name) for h in have):
                        continue
                    row = {"name": name, "name_ar": name, "kind": "person", "books": [_ENGLISH[arabic]],
                           "books_ar": [arabic], "stated": True, "unsaid": False}
                    him = known.get(kr._fold(name))
                    if him in pages and him != doc["person_id"]:
                        kr._link(row, pages[him])
                    doc.setdefault("narrated_to", []).append(row)
                    have.append(name)
                    counts["who took his book from him, added"] += 1
    return counts
