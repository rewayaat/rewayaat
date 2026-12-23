#!/usr/bin/env python3
"""
Download a tafsir's pages from hodaalquran.com as they are, for build_tafsir_passages.py to read.

    fetch_hodaalquran.py --out DIR --book 298 --book 299 --only-missing 299:ar-amthal:passages.jsonl

One request at a time, 30 seconds apart: that is the delay the site's robots.txt asks for. A page
already on disk is not asked for again, so it can be stopped and started. It gives up when the site
refuses, rather than trying to get round it.
"""
import argparse, html, json, os, re, sys, time, urllib.error, urllib.request

SITE = "https://www.hodaalquran.com"
last = 0.0


def get(path, url, delay):
    """The page, from disk or the site. None when the site does not have it."""
    global last
    if os.path.exists(path):
        return open(path, encoding="utf-8").read()
    for attempt in range(4):
        time.sleep(max(0, last + delay * (attempt * 4 + 1) - time.time()))
        last = time.time()
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "tafsir-reader/1.0"})
            with urllib.request.urlopen(request, timeout=60) as response:
                page = response.read().decode("utf-8", "replace")
            if "/book/content/" not in page or "</html>" not in page.lower():
                raise ValueError("the page is cut short")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".part", "w", encoding="utf-8") as f:
                f.write(page)
            os.replace(path + ".part", path)
            return page
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                sys.exit(f"the site refused {url} ({e.code}); stopping")
            if e.code == 404:
                print(f"not there: {url}", flush=True)
                return None
            problem = e
        except (OSError, ValueError) as e:
            problem = e
        print(f"try {attempt + 1} of {url}: {problem}", flush=True)
    print(f"FAILED {url}", flush=True)
    return None


def links(page):
    """(id, title) of every book page linked, once each, in order."""
    out = {}
    for ident, title in re.findall(r'<a[^>]*href="[^"]*/book/content/(\d+)"[^>]*>(.*?)</a>', page or "", re.S):
        title = " ".join(html.unescape(re.sub("<[^>]+>", "", title)).split())
        if title:
            out.setdefault(ident, title)
    return list(out.items())


def title_range(title):
    """The verses a title such as «الآيات 7-9» names, or None."""
    found = [int(n) for n in re.findall(r"\d+", title)] if re.match(r"\s*(?:الآي|الاي|آي)", title) else []
    return (min(found), max(found)) if found else None


def surah_name(name):
    name = re.sub(r"^\s*سورة\s+", "", re.sub("[\u0610-\u061a\u064b-\u065f\u0670\u0640]", "", name))
    return re.sub("[^\u0621-\u064a]", "", re.sub("[أإآٱ]", "ا", name).replace("ى", "ي").replace("ة", "ه"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--book", action="append", required=True)
    p.add_argument("--only-missing", action="append", default=[], help="book:slug:passages.jsonl")
    p.add_argument("--delay", type=float, default=30)
    p.add_argument("--stop-after", type=int, default=0, help="surahs, for a trial")
    a = p.parse_args()
    missing = {}
    for item in a.only_missing:
        book, slug, path = item.split(":", 2)
        missing[book] = {k for d in map(json.loads, open(path, encoding="utf-8"))
                         if d["tafsir_slug"] == slug for k in d["verse_keys"]}
    todo = []
    for book in a.book:
        at = os.path.join(a.out, book)
        surahs = [(i, t) for i, t in links(get(f"{at}/book.html", f"{SITE}/book/{book}", a.delay))]
        print(f"book {book}: {len(surahs)} surahs listed", flush=True)
        for n, (ident, name) in enumerate(surahs[-a.stop_after:] if a.stop_after else surahs):
            for page, title in links(get(f"{at}/surah/{ident}.html", f"{SITE}/book/content/{ident}", a.delay)):
                if title_range(title):
                    todo.append((book, ident, name, page, title))
    with open(os.path.join(a.out, "pages.json"), "w", encoding="utf-8") as f:
        json.dump(todo, f, ensure_ascii=False)
    numbers = json.load(open(os.path.join(a.out, "surah_numbers.json"))) if missing else {}
    wanted = []
    for book, ident, name, page, title in todo:
        if book in missing:
            lo, hi = title_range(title)
            s = numbers.get(surah_name(name))
            if s and all(f"{s}:{v}" in missing[book] for v in range(lo, hi + 1)):
                continue
        wanted.append((book, page))
    print(f"{len(todo)} passages listed, {len(wanted)} to have", flush=True)
    for n, (book, page) in enumerate(wanted, 1):
        get(f"{a.out}/{book}/page/{page}.html", f"{SITE}/book/content/{page}", a.delay)
        if n % 25 == 0:
            print(f"{n}/{len(wanted)}", flush=True)
    print("DONE", flush=True)
