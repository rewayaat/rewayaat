#!/usr/bin/env python3
"""The distinct names a narrator went by — each once, with one English rendering.

A page listed Ibn Abī ʿUmayr's names as every form a book printed: «محمد بن أبي عمير»,
«…الأزدي», «…زياد», «…زياد بن عيسى» and «…زياد بن عيسى أبو أحمد مولى الأزد» as five names, and
on the English page fifty Latin spellings beside them («Ibn Abi ʿUmayr», «Ibn Abu Umair», «ibn abu
‘Um ay r» …). A reader wants the different names he is known by, not the ways each was spelled.

So forms are grouped into names:
- spelling is folded (diacritics, hamza on the alif, ى/ي, ة/ه, Persian ی/ک, «ابن»/«بن»);
- a kunya's case is folded (أبا/أبي/أبو), but not after «بن», where «أبي» is a nasab;
- a kunya standing before or after a name that is otherwise complete («أبا أحمد محمد بن زياد»,
  «محمد بن زياد الأزدي أبي أحمد») is that name; the kunya alone is its own name;
- a name whose words are the beginning of a fuller one of the same man, or the fuller one with
  a nisba or a trade added, is that fuller name.
Each group shows one form — the man's own heading if it is in the group, else the fullest form
whose every word some other form of the group also has (so a scanning error, «الا رد», which no
other form carries, is not chosen) — and one English rendering made from it by the site's
transliteration table, never a book's ad-hoc Latin.

A review (data/narrators/narrator_alias_review.json: two blind readings that agreed) takes names
that are another man's, a phrase, or a scanning error off the list, and sets a reading the book
itself corrects, and a name the book only conjectures is his, in lists of their own.
"""
import re

from narrator_schema import normalize_arabic

_MARKS = re.compile("[ً-ْٰـ]")
_KUNYA = {"ابو", "ابا", "ابي"}


def words(name):
    """Folded words of a name: spelling and a kunya's case set aside."""
    text = _MARKS.sub("", name or "").replace("ی", "ي").replace("ک", "ك")
    out = []
    for word in normalize_arabic(text).split():
        word = "بن" if word == "ابن" else word
        if word in _KUNYA and not (out and out[-1] == "بن"):
            word = "ابو"
        out.append(word)
    return out


def _no_kunya(w):
    """A kunya pair hung on a name that is otherwise complete: «أبا أحمد محمد بن زياد»,
    «محمد بن خالد أبو عبد الله البرقي», «محمد بن زياد الأزدي أبي أحمد»."""
    if len(w) < 3:
        return w
    out, i = [], 0
    while i < len(w):
        if w[i] == "ابو" and i + 1 < len(w) and not (out and out[-1] == "بن"):
            i += 3 if w[i + 1] == "عبد" and i + 2 < len(w) else 2
            continue
        out.append(w[i])
        i += 1
    return out if out else w


_ATTRIBUTE_HEADS = {"مولي", "بياع", "صاحب", "المعروف"}


def nasab(w):
    """The ism and its «بن» chain: nisbas, trades and a «مولى» left out. «الحسن» after «بن» and
    «الرحمن» after «عبد» are names, not nisbas."""
    out, skip = [], False
    for i, word in enumerate(w):
        if skip:
            skip = False
            continue
        if word in _ATTRIBUTE_HEADS:
            skip = True
            continue
        if word.startswith("ال") and out and out[-1] not in ("بن", "عبد", "ابو"):
            continue                    # a nisba; the first word is the ism («الأصبغ»)
        out.append(word)
    while out and out[-1] in ("بن", "عبد", "ابو"):
        out.pop()
    # «الأصبغ» and «أصبغ», «بن الفضيل» and «بن فضيل»: the article on a name word is the same name
    return [w[2:] if w.startswith("ال") and len(w) > 4 else w for w in out]


def _key(form):
    whole = nasab(words(form))
    if len(whole) == 2 and whole[0] == "ابو":
        return whole                    # a kunya, with or without a nisba: «أبو جعفر القمي»
    w = _no_kunya(words(form))
    n = nasab(w)
    return n if len(n) >= 2 or (n and n[0] == "ابو") else w


def group(forms, heading=None):
    """[[form, form, …], …]: the forms of each distinct name. Two forms are one name when their
    nasabs agree, or one nasab is the start of the other (the same first word)."""
    seen, unique = set(), []
    for form in forms:
        key = " ".join(words(form))
        if form and form.strip() and key not in seen:
            seen.add(key)
            unique.append(form.strip())
    unique = [f for f in unique if not set(words(f)) & _KIN]
    keys = {f: _key(f) for f in unique}
    parent = {f: f for f in unique}

    def find(f):
        while parent[f] != f:
            parent[f] = parent[parent[f]]
            f = parent[f]
        return f
    for a in unique:
        for b in unique:
            ka, kb = keys[a], keys[b]
            if a < b and ka and kb and ka[0] == kb[0] and (len(ka) >= 2 or ka == kb) \
                    and (kb[:len(ka)] == ka or ka[:len(kb)] == kb):
                parent[find(a)] = find(b)
    # A bare ism, or the ism with a nisba («حماد», «إسماعيل السكوني»), is the shortest way of
    # writing the name that begins with it, where only one name does.
    for a in unique:
        n = nasab(_no_kunya(words(a)))
        if len(n) == 1 and n[0] != "ابو":
            homes = {find(b) for b in unique if b != a and len(keys[b]) >= 2 and keys[b][0] == n[0]}
            mine = next((find(b) for b in unique if heading and words(b) == words(heading)), None)
            if len(homes) == 1:
                parent[find(a)] = homes.pop()
            elif mine is not None and mine in homes:
                parent[find(a)] = mine          # several of his nasabs start so: his heading
    groups = {}
    for form in unique:
        groups.setdefault(find(form), []).append(form)
    return sorted(groups.values(), key=lambda g: -max(len(keys[f]) for f in g))


#: «أحمد ابنه», «أخوه علي»: a man named by his kinship to another is not one of his names.
_KIN = {"ابنه", "ابوه", "اخوه", "اخيه", "ابيه", "جده", "عمه", "خاله", "ابن اخيه", "ابنته"}

_LEADING_KUNYA = re.compile(r"^(?:أبا|أبي|أبى|ابا|ابي|ابى|ابو)(?=\s)")


def shown_form(forms, heading=None):
    """The one form a group is shown by: his own heading if it is one of them, else the fullest
    form every word of which another form also carries; a leading kunya in the nominative."""
    keys = {f: words(f) for f in forms}
    chosen = None
    if heading:
        chosen = next((f for f in forms if keys[f] == words(heading)), None)
    if not chosen:
        clean = [f for f in forms if not re.search(r"(^|\s)\S{1,2}(\s|$)", f.replace("بن ", "").replace(" بن", ""))]
        pool = [f for f in (clean or forms)
                if len(forms) == 1 or all(any(w in keys[o] for o in forms if o != f) for w in keys[f])] \
            or clean or forms
        chosen = max(pool, key=lambda f: (len(nasab(_no_kunya(keys[f]))),
                                          _no_kunya(keys[f]) == keys[f] or len(keys[f]) < 3,
                                          sum(f.count(c) for c in "أإآ"), len(keys[f]), -len(f)))
    return _LEADING_KUNYA.sub("أبو", chosen.strip())


#: Words an entry says of a man, or points at him with, that were gathered as his names.
_NOT_A_NAME = {"هذا", "تابعي"}
#: One name printed two ways, the way to show it second.
_PRINTED = [("،", " "), (r"(?<!\S)(عبد|عبيد)الله(?!\S)", r"\1 الله"), (r"(رجا|العلا)(?!\S)", r"\1ء"),
            ("معوية", "معاوية")]


def tidy(rows):
    """The finished list without what is not a name of its own. Only the list is touched, never
    how forms are grouped: folding these spellings there moved names on a hundred other pages.

    - «بن أيوب» is the end of «فضالة بن أيوب», cut from its first word. «ابن أبي عمير», with its
      alif, is how a man is called and stays.
    - «بكر بن صالح، الرازي» and «بكر بن صالح الرازي» are one name.
    - Two Arabic readings with one English spelling («سلامة», «سلمة») share a line, both shown.
    """
    whole = [r for r in rows if r["ar"].split()[:1] != ["بن"] and r["ar"] not in _NOT_A_NAME]
    out, by_print, by_english = [], {}, {}
    for row in whole or rows:
        plain = row["ar"]
        for found, better in _PRINTED:
            plain = re.sub(found, better, plain)
        plain = " ".join(plain.split())
        if plain in by_print:
            if row["ar"] == plain:
                by_print[plain].update(row)     # the better print, in the place of the other
            continue
        same = by_english.get(row["en"]) if row["en"] else None
        if same:
            same["ar"] += " / " + row["ar"]
            by_print[plain] = same
            continue
        row = dict(row)
        out.append(row)
        by_print[plain] = by_english[row["en"]] = row
    return out


def distinct(names, heading=None, review=None, english=None):
    """{"names": [{"ar", "en"}], "variant": [...], "conjecture": [...]} for a page.

    `review` is this man's entry of the alias review ({"hide": [...], "variant": [...],
    "conjecture": [...]}, each a list of {"name": …}); `english` renders an Arabic name in Latin.
    """
    review = review or {}
    kinds = {kind: {" ".join(words(x["name"])) for x in review.get(kind, [])}
             for kind in ("hide", "variant", "conjecture")}
    sets = {"names": [], "variant": [], "conjecture": []}
    for form in names or []:
        key = " ".join(words(form))
        if key in kinds["hide"]:
            continue
        sets["variant" if key in kinds["variant"] else
             "conjecture" if key in kinds["conjecture"] else "names"].append(form)
    out = {}
    for kind, forms in sets.items():
        rows = []
        for forms_of_one in group(forms, heading):
            ar = shown_form(forms_of_one, heading)
            rows.append({"ar": ar, "en": english(ar) if english else ""})
        out[kind] = tidy(rows) if kind == "names" else rows
    return out


#: «Known as», after which the name comes with «بـ» joined to it.
_CALLED = {"المعروف", "المشهور", "الشهير", "الملقب", "المكنى"}


_BLESSING = re.compile(r"\s*\(?(?:عليه|عليها|عليهما|عليهم) السلام\)?")


def _latin(word, table):
    import transliterate
    return transliterate.RESPELLED.get(word) or table.get(word)


def english(arabic, table, letters=None):
    """The name in Latin from the site's table, or None where a word is not in it: a guess
    letter by letter («رئيس قم» came out "Riis Qam") is worse than the Arabic."""
    from narrator_schema import normalize_arabic as _n
    import transliterate
    # The blessing is no word of the name; the site prints it as «(ʿa)».
    arabic, blessed = _BLESSING.subn(" ", arabic or "")
    out, before = [], ""
    for word in arabic.split():
        bare = transliterate.strip(word)
        if not bare:
            continue
        latin = _latin(bare, table) or _latin(bare.strip("،,.()؛:"), table)
        # «المعروف بابن…», «إبراهيم وإسماعيل»: the letter before the name is a word of its own.
        if not latin and out and len(bare) > 3:
            if bare[0] == "و":
                latin = _latin(bare[1:], table)
                latin = latin and "and " + latin
            elif bare[0] == "ب" and before in _CALLED:
                latin = _latin(bare[1:], table)
                latin = latin and "bi-" + latin
        if not latin:
            return None
        before = bare
        out.append(latin)
    return (" ".join(out) + (" (ʿa)" if blessed else "")) if out else None
