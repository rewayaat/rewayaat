#!/usr/bin/env python3
"""
Read the pages fetch_hodaalquran.py saved into passages, and prove each one's verse range.

A page prints its verses, each followed by its number, above the commentary. That is the evidence
for the range: not the page's title, and not whether the commentary happens to quote a verse in it.
A passage is kept only when the printed verses are those of the surah, word for word, and make up
the range. Whatever is not kept is named, and so is every verse left without a passage.

    read_hodaalquran.py --pages DIR --book 298 --slug ar-al-mizan --name "الميزان" --out FILE
"""
import argparse, collections, difflib, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_tafsir_passages import es, everything, words
from fetch_hodaalquran import links, surah_name, title_range


def paragraphs(page):
    """The article's paragraphs as text, in order."""
    start = page.find("col-lg-9 article")
    body = page[start:page.find("container-fluid footer", start)]
    body = re.sub(r"<[^>]*$", "", body)     # the footer's own tag, cut in half
    body = re.sub(r"<(script|style)\b.*?</\1>", "", body, flags=re.S | re.I)
    parts = re.split(r"</?p\b[^>]*>|<br\s*/?>\s*<br\s*/?>|</?h\d[^>]*>|</div>", body, flags=re.I)
    clean = (" ".join(html.unescape(re.sub("<[^>]+>", " ", part)).split()) for part in parts)
    return [part for part in clean if part]


def number_of(marks, j):
    """The number a mark carries. One printed empty («﴿﴾») or repeating the mark before it («﴿60﴾ …
    ﴿60﴾ … ﴿62﴾») is read as the number its neighbours leave, and only where they leave just one."""
    plain = [int(m[1] or m[2]) if m[1] or m[2] else None for m in marks[max(0, j - 1):j + 2]]
    own = plain[1] if j else plain[0]
    if 0 < j < len(marks) - 1 and None not in (plain[0], plain[2]) and plain[2] == plain[0] + 2 \
            and own in (None, plain[0]):
        return plain[0] + 1
    return own


def printed(parts):
    """({verse: its words}, index of the paragraph after them). The verses come numbered: ... ﴿12﴾."""
    verses, after, text = {}, 0, ""
    for i, part in enumerate(parts):
        marks = list(re.finditer(r"[﴿﴾(]\s*([0-9٠-٩]+)\s*[﴿﴾)]|﴿\s*([0-9٠-٩]+)(?=\s)|﴿\s*﴾", part))
        if not any(m[1] or m[2] for m in marks):
            if verses:
                break
            continue
        text, at = part, 0
        for j, m in enumerate(marks):
            number = number_of(marks, j)
            if number is None:
                continue
            verses.setdefault(number, [w for w, _ in words(text[at:m.start()])])
            at = m.end()
        after = i + 1
    return verses, after


BASMALA = [w for w, _ in words("بسم الله الرحمن الرحيم")]


def without_basmala(verse):
    """Our text opens a surah's first verse with the basmala; the print leaves it out. Al-Fatiha's
    first verse is the basmala and nothing else, and stays."""
    return verse[4:] if verse[:4] == BASMALA and len(verse) > 4 else verse


def runs(keys, verses):
    """The verses not in `keys`, as ranges: ["3:1-9", "3:12"]."""
    out = []
    for surah, ayah in sorted(tuple(map(int, k.split(":"))) for k in verses if k not in keys):
        if out and out[-1][0] == surah and out[-1][2] == ayah - 1:
            out[-1][2] = ayah
        else:
            out.append([surah, ayah, ayah])
    return [f"{s}:{a}" + (f"-{b}" if b > a else "") for s, a, b in out]


def letters(verse):
    """The verse's letters without the ones the Uthmani and the modern spelling differ over: the long
    vowels, and a letter written twice («واليل», «والليل»; «يغشىها», «يغشاها»)."""
    return re.sub(r"(.)\1+", r"\1", re.sub("[ويىا]", "", "".join(verse)))


def same(said, true):
    """Whether these are the verse's words; spelling differs between the prints, so most must agree."""
    said, true = without_basmala(said or []), without_basmala(true or [])
    if not said or not true:
        return False
    if len(true) <= 2:
        return "".join(true)[:4] in "".join(said) or bool(set(said) & set(true))
    if letters(said) == letters(true) != "":
        return True
    pool = collections.Counter(said)
    return sum((pool & collections.Counter(true)).values()) >= 0.6 * len(true)


def quotes(text, verse):
    """Whether the commentary quotes the verse: five of its words running. One page prints the number of
    its first verse and not the words (29:61); the commentary under it is on that verse all the same."""
    said, true = [w for w, _ in words(text)], without_basmala(verse or [])
    runs_of = {tuple(said[i:i + 5]) for i in range(len(said) - 4)}
    return any(tuple(true[i:i + 5]) in runs_of for i in range(len(true) - 4))


def opening(parts):
    """(the words of the block of verses a page opens with, index of the paragraph after it), for a book
    that prints them as one block «﴿ … ﴾», the numbers loose, starred or left out."""
    for i, part in enumerate(parts[:12]):
        if "﴿" in part:
            return [w for w, _ in words(part)], i + 1
    # One page leaves the brackets out: the block is then what stands between title and «التفسير».
    for i, part in enumerate(parts[1:12], 1):
        if words(part)[:1] == words("التفسير") and len(words(part)) == 1:
            return [w for w, _ in words(parts[i - 1])], i
    return [], 0


def placed(block, surah, verses, named):
    """((lo, hi), None) for the consecutive verses whose words the block is, or (None, why not). Judged
    on the letters; the title decides only between verses that read alike."""
    said = letters(without_basmala(block))
    each = []
    while f"{surah}:{len(each) + 1}" in verses:
        each.append(letters(without_basmala(verses[f"{surah}:{len(each) + 1}"])) if len(each) or surah != 1
                    else letters(verses["1:1"]))
    found = []
    for lo in range(len(each)):
        joined = ""
        for hi in range(lo, len(each)):
            joined += each[hi]
            if len(joined) > 1.15 * len(said) + 2:
                break
            if len(joined) < 0.85 * len(said) - 2:
                continue
            m = difflib.SequenceMatcher(None, said, joined, autojunk=False)
            if m.quick_ratio() >= 0.9:
                found.append((m.ratio(), (lo + 1, hi + 1)))
    found = sorted((f for f in found if f[0] >= 0.92), reverse=True)
    if not found:
        return None, "its opening block is no run of the surah's verses"
    # Another place reading as well: verses repeated within the surah. A range inside or around the
    # best one is the same place, and the closer fit is right.
    best, (lo, hi) = found[0]
    rivals = [at for score, at in found if score > best - 0.03 and (at[1] < lo or at[0] > hi)]
    if rivals and (lo, hi) != named:
        return (named, None) if named in rivals else (None, f"reads like {(lo, hi)} and {rivals[:3]}")
    return (lo, hi), None


def heading(title, named, lo, hi):
    """The page's title, unless it names other verses than the page prints: «الآيات 15-38» stands over
    50:39-45, and a reader would take it for the passage's range."""
    if named == (lo, hi):
        return title
    return f"الآيات {lo}-{hi}" if hi > lo else f"الآية {lo}"


#: Pages whose commentary turns part way into another passage's: page, the last verse it still treats,
#: and the words the foreign part opens with. 5:41-50 goes over into the page on 5:27-32.
SPLICED = {"12907": (46, "وقد ذكر بعض المفسرين: أن المراد بقوله: ﴿بإثمي وإثمك﴾")}


def cut(page_id, shown, text):
    """The page without its foreign part, and without the verses that part took the place of."""
    if page_id not in SPLICED:
        return shown, text
    last, opens = SPLICED[page_id]
    at = text.find(opens)
    if at < 0:
        raise ValueError(f"page {page_id} no longer holds the foreign part; read it again")
    return {a: said for a, said in shown.items() if a <= last}, text[:at].rstrip()


def read(pages, book, slug, name, block=False):
    verses = {h["_id"]: [w for w, _ in words(h["_source"]["text_arabic"])] for h in everything("rewayaat_quran")}
    numbers = json.load(open(f"{pages}/surah_numbers.json", encoding="utf-8"))
    kept, refused = [], []
    surahs = [(i, numbers[surah_name(t)]) for i, t in links(open(f"{pages}/{book}/book.html", encoding="utf-8").read())]
    for ident, surah in surahs:
        path = f"{pages}/{book}/surah/{ident}.html"
        if not os.path.exists(path):
            continue
        for page_id, title in links(open(path, encoding="utf-8").read()):
            path = f"{pages}/{book}/page/{page_id}.html"
            named = title_range(title)
            if not named or not os.path.exists(path):
                continue
            parts = paragraphs(open(path, encoding="utf-8").read())
            where = f"{surah} {title} ({page_id})"
            if block:
                said, after = opening(parts)
                at, why = placed(said, surah, verses, named) if said else (None, "opens with no verses")
                if not at:
                    refused.append((where, why))
                    continue
                shown = {a: verses[f"{surah}:{a}"] for a in range(at[0], at[1] + 1)}
                if parts[after:] and [w for w, _ in words(parts[after])] == [w for w, _ in words("التفسير")]:
                    after += 1      # the heading over the whole commentary, not a word of it
            else:
                shown, after = printed(parts)
            text = "\n\n".join(parts[after:]).strip()
            shown, text = cut(page_id, shown, text)
            first = min(shown, default=0)
            if shown and not shown[first] and named[0] == first < max(shown) \
                    and quotes(text, verses.get(f"{surah}:{first}")):
                shown[first] = verses[f"{surah}:{first}"]
            wrong = [a for a, said in shown.items() if not same(said, verses.get(f"{surah}:{a}"))]
            if not shown:
                refused.append((where, "prints no numbered verse"))
            elif wrong:
                refused.append((where, f"verses {wrong[:5]} are not that surah's words"))
            elif sorted(shown) != list(range(min(shown), max(shown) + 1)):
                refused.append((where, f"verses skip: {sorted(shown)[:12]}"))
            elif len(text) < 80:
                refused.append((where, "next to no commentary"))
            else:
                lo, hi = min(shown), max(shown)
                kept.append({"tafsir_slug": slug, "tafsir_name": name, "language": "ar", "surah_number": surah,
                             "ayah_start": lo, "ayah_end": hi, "section_title": heading(title, named, lo, hi),
                             "verse_keys": [f"{surah}:{a}" for a in range(lo, hi + 1)],
                             "source_url": f"https://www.hodaalquran.com/book/content/{page_id}", "text": text,
                             "_title_differs": (lo, hi) != named})
    return once(kept), refused, verses


def once(kept):
    """The site carries one page twice, the second time under another passage's title (50:39-45 as
    «15-38»). The copy whose title is right is kept."""
    best = {}
    for d in kept:
        key = (tuple(d["verse_keys"]), d["text"])
        if key not in best or best[key]["_title_differs"] and not d["_title_differs"]:
            best[key] = d
    return list(best.values())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("pages", "book", "slug", "name", "out"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--block", action="store_true", help="the book prints its verses as one block (al-Amthal)")
    a = p.parse_args()
    kept, refused, verses = read(a.pages, a.book, a.slug, a.name, a.block)
    have = {k for d in kept for k in d["verse_keys"]}
    print(f"{len(kept)} passages proved, {len(have)} of {len(verses)} verses, "
          f"{sum(d.pop('_title_differs') for d in kept)} whose title named other verses")
    for where, why in refused:
        print("  refused", where, "|", why)
    missing = runs(have, verses)
    print(f"{len(verses) - len(have)} verses without a passage, in {len(missing)} runs: {' '.join(missing)}")
    with open(a.out, "w", encoding="utf-8") as f:
        for d in kept:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
