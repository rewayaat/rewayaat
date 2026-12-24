#!/usr/bin/env python3
"""
Read the pages fetch_hodaalquran.py saved into passages, and prove each one's verse range.

A page prints its verses, each followed by its number, above the commentary. That is the evidence
for the range: not the page's title, and not whether the commentary happens to quote a verse in it.
A passage is kept only when the printed verses are those of the surah, word for word, and make up
the range. Whatever is not kept is named, and so is every verse left without a passage.

    read_hodaalquran.py --pages DIR --book 298 --slug ar-al-mizan --name "الميزان" --out FILE
"""
import argparse, collections, html, json, os, re, sys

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


def blank(marks, j):
    """The number of a mark printed empty («﴿﴾»), where the marks beside it leave only one."""
    if 0 < j < len(marks) - 1 and marks[j - 1][1] and marks[j + 1][1]:
        before, following = int(marks[j - 1][1]), int(marks[j + 1][1])
        if following == before + 2:
            return before + 1
    return None


def printed(parts):
    """({verse: its words}, index of the paragraph after them). The verses come numbered: ... ﴿12﴾."""
    verses, after, text = {}, 0, ""
    for i, part in enumerate(parts):
        marks = list(re.finditer(r"[﴿﴾(]\s*([0-9٠-٩]+)\s*[﴿﴾)]|﴿\s*﴾", part))
        if not any(m[1] for m in marks):
            if verses:
                break
            continue
        text, at = part, 0
        for j, m in enumerate(marks):
            number = int(m[1]) if m[1] else blank(marks, j)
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


def heading(title, named, lo, hi):
    """The page's title, unless it names other verses than the page prints: «الآيات 15-38» stands over
    50:39-45, and a reader would take it for the passage's range."""
    if named == (lo, hi):
        return title
    return f"الآيات {lo}-{hi}" if hi > lo else f"الآية {lo}"


def read(pages, book, slug, name):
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
            shown, after = printed(parts)
            text = "\n\n".join(parts[after:]).strip()
            wrong = [a for a, said in shown.items() if not same(said, verses.get(f"{surah}:{a}"))]
            where = f"{surah} {title} ({page_id})"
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
    return kept, refused, verses


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("pages", "book", "slug", "name", "out"):
        p.add_argument("--" + name, required=True)
    a = p.parse_args()
    kept, refused, verses = read(a.pages, a.book, a.slug, a.name)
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
