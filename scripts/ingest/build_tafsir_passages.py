#!/usr/bin/env python3
"""
Build whole tafsir passages, each filed under every verse it covers.

rewayaat_tafsir cannot be read verse by verse. A commentary on several verses was cut into one
piece per verse at roughly even lengths, so a piece often discusses its neighbour, and
import_split_tafsir.py then deleted the first piece of each (it carried the original's id).
The uncut originals survive in tmp/tafsir-split/input. This puts them back together with the
passages that were never cut, corrects ranges from the titles, and leaves out what cannot be
vouched for.

    build_tafsir_passages.py build --originals tmp/tafsir-split/input --out passages.jsonl
    build_tafsir_passages.py load  --out passages.jsonl --index rewayaat_tafsir_passages_YYYYMMDD

ELASTICSEARCH_URL says where to read and load. `load` creates a new index, checks it, and only
then points the rewayaat_tafsir_passages alias at it. It never writes to an existing index.
"""
import argparse, collections, glob, json, os, re, sys, urllib.error, urllib.request

ES = os.environ.get("ELASTICSEARCH_URL", "http://localhost:9200").rstrip("/")
ALIAS = "rewayaat_tafsir_passages"
LEFT_OUT = {
    "test": "a leftover test document",
    "ar-tafsir-al-qummi": "filed under the wrong surah",
    "divine-lights": "a running translation, not a commentary",
}
# Where a book's own verse numbers slip against the mushaf: (slug, surah) -> (first, last, shift)
# for passages whose stored first verse lies in first..last. Al-Amthal files al-An'am 2-106 one
# verse early: each of those 16 passages quotes the verse after its range and never its first
# (the one on "6:103-106" is about 6:104-107, its title «ليس من واجبك الإكراه» is 6:107); the
# two that quote too little to tell read the same way ("6:7-9" is the demand for an angel, 6:8;
# "6:10" is «انظروا», 6:11). From 6:118 on every passage quotes its own first verse.
RENUMBERED = {("ar-amthal", 6): (2, 106, 1)}
# Books whose passage titles name the verses; the others are filed by their stored keys.
TITLED = {"al-mizan", "ar-kanz-al-daqaiq", "enlightening-commentary", "imam-askari", "pooya-mir-ahmad-ali"}


def es(method, path, body=None):
    data = body.encode() if isinstance(body, str) else json.dumps(body).encode() if body is not None else None
    kind = "application/x-ndjson" if isinstance(body, str) else "application/json"
    request = urllib.request.Request(f"{ES}/{path}", data, {"Content-Type": kind}, method=method)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def everything(index):
    after = None
    while True:
        body = {"size": 2000, "sort": [{"_doc": "asc"}], **({"search_after": after} if after else {})}
        hits = es("POST", f"{index}/_search", body)["hits"]["hits"]
        if not hits:
            return
        yield from hits
        after = hits[-1]["sort"]


def words(text):
    """Bare Arabic words with the place each one starts."""
    out = []
    for m in re.finditer(r"[\u0610-\u061a\u0621-\u065f\u0670-\u06d3\u06d6-\u06ed]+", text or ""):
        w = re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640أإآٱاء]", "", m[0])
        w = w.translate(str.maketrans("ىةؤئ", "يهوي"))
        if w:
            out.append((w, m.start()))
    return out


def runs(tokens, n=4):
    for i in range(len(tokens) - n + 1):
        yield " ".join(w for w, _ in tokens[i:i + n]), tokens[i][1]


def titled_range(title):
    m = re.search(r"(?:Verses?|الآيات|الآية)\s*(.+)$", title or "")
    found = [int(x) for x in re.findall(r"\d+", re.sub(r"\d+:(?=\d)", "", m[1]))] if m else []
    return (min(found), max(found)) if found else None


def whole_pages(kept):
    """
    English al-Mizan treats a page's verses as a group and heads only some of them. A verse with no
    heading of its own is filed under its page as a whole, whose range says it is a group.
    """
    pages = collections.defaultdict(list)
    for d in kept:
        m = re.search(r"verses-(\d+)-(\d+)$", d["source_url"])
        if d["tafsir_slug"] == "al-mizan" and m:
            pages[d["source_url"], int(m[1]), int(m[2])].append(d)
    for (_, lo, hi), parts in pages.items():
        parts.sort(key=lambda d: d["ayah_start"])
        surah, headed = parts[0]["surah_number"], {k for d in parts for k in d["verse_keys"]}
        rest = [f"{surah}:{a}" for a in range(lo, hi + 1) if f"{surah}:{a}" not in headed]
        if rest:
            whole = {k: v for k, v in parts[0].items() if k != "verse_starts"}
            yield {**whole, "ayah_start": lo, "ayah_end": hi, "verse_keys": rest,
                   "section_title": f"Verses {lo} - {hi}", "text": "\n\n".join(d["text"] for d in parts)}


def unheld(proved, kept):
    """Of the passages read_hodaalquran.py proved, those reaching a verse their commentary lacks here.
    Where the commentary is already held on every verse of one, a second copy would only repeat it."""
    held = collections.defaultdict(set)
    for doc in kept:
        held[doc["tafsir_slug"]].update(doc["verse_keys"])
    return [doc for doc in proved if set(doc["verse_keys"]) - held[doc["tafsir_slug"]]]


def superseded(proved, kept):
    """What stays of `kept` once a proved copy of the same page stands in its place. The first import
    filed al-Amthal by the site's titles, some of them a verse out, and lost many opening paragraphs."""
    pages = {(doc["tafsir_slug"], doc["source_url"]) for doc in proved}
    return [doc for doc in kept if (doc["tafsir_slug"], doc["source_url"]) not in pages]


def verse_starts(text, first):
    """Where the discussion reaches each verse, taken back to the start of its paragraph."""
    starts = {str(a): text.rfind("\n\n", 0, at) + 2 for a, at in first.items() if at > 1000}
    return {a: at for a, at in starts.items() if at > 1000}


def build(originals, out, proved=()):
    verses = {h["_id"]: h["_source"] for h in everything("rewayaat_quran")}
    length = collections.Counter(int(v["surah_number"]) for v in verses.values())
    where = collections.defaultdict(set)
    for v in verses.values():
        for run, _ in runs(words(v["text_arabic"])):
            where[run].add((int(v["surah_number"]), int(v["ayah_number"])))

    raw = []
    for path in sorted(glob.glob(os.path.join(originals, "*.json"))):
        d = json.load(open(path, encoding="utf-8"))
        keys = [int(k.split(":")[1]) for k in d["verseKeys"]]
        raw.append((d["tafsirSlug"], d["tafsirName"], d["surahNumber"], min(keys), max(keys), d["commentaryText"],
                    d["sectionTitle"], d["sourceUrl"], d["language"]))
    originals_read = len(raw)
    for h in everything("rewayaat_tafsir"):
        d = h["_source"]
        if d.get("split_confidence") is not None or not d.get("verse_key"):
            continue
        keys = [int(k.split(":")[1]) for k in d.get("verse_keys") or [d["verse_key"]]]
        raw.append((d["tafsir_slug"], d.get("tafsir_name"), d["surah_number"], min(keys), max(keys),
                    d["commentary_text"], d.get("section_title"), d.get("source_url"), d.get("language")))

    dropped, stats, kept, seen = collections.Counter(), collections.defaultdict(collections.Counter), [], set()
    for slug, name, surah, lo, hi, text, title, url, language in raw:
        if slug in LEFT_OUT:
            dropped[f"{slug}: {LEFT_OUT[slug]}"] += 1
            continue
        surah = int(surah)
        text = (text or "").strip()
        slip = RENUMBERED.get((slug, surah))
        if slip and slip[0] <= lo <= slip[1]:
            lo, hi = lo + slip[2], hi + slip[2]
            stats[slug]["renumbered"] += 1
        said = titled_range(title) if slug in TITLED else None
        if said and said != (lo, hi):
            if said[0] <= lo and hi <= said[1] and said[1] - said[0] <= 40:
                lo, hi = said
                stats[slug]["range widened from its title"] += 1
            else:
                dropped[f"{slug}: title and verse disagree"] += 1
                continue
        if not 1 <= lo <= hi <= length[surah] or len(text) < 80:
            dropped[f"{slug}: no such verse, or next to no text"] += 1
            continue
        if (slug, text) in seen:
            dropped[f"{slug}: repeated"] += 1
            continue
        seen.add((slug, text))

        quoted, first, opens = collections.Counter(), {}, {}
        for run, at in runs(words(text)):
            for s, a in where.get(run, ()):
                quoted[s, a] += 1
                opens.setdefault((s, a), at)
                if s == surah and lo <= a <= hi and len(where[run]) == 1:
                    first.setdefault(a, at)
        own = sum(n for (s, a), n in quoted.items() if s == surah and lo <= a <= hi)
        near = max((n for (s, a), n in quoted.items()
                    if s == surah and not lo <= a <= hi
                    and (min(abs(a - lo), abs(a - hi)) <= 15 or n >= 15 and opens[s, a] < 100)), default=0)
        testable = any(len(words(verses[f"{surah}:{a}"]["text_arabic"])) >= 4 for a in range(lo, hi + 1))
        if not own and near >= 4 and testable:
            dropped[f"{slug}: quotes another verse of the surah and never its own"] += 1
            continue
        stats[slug]["quotes its verse"] += own > 0
        stats[slug]["passages"] += 1

        doc = {"tafsir_slug": slug, "tafsir_name": name, "language": language, "surah_number": surah,
               "ayah_start": lo, "ayah_end": hi, "verse_keys": [f"{surah}:{a}" for a in range(lo, hi + 1)],
               "section_title": title or "", "source_url": url or "", "text": text}
        if hi > lo:
            starts = verse_starts(text, first)
            if starts:
                doc["verse_starts"] = starts
        kept.append(doc)

    kept += whole_pages(kept)
    ready = [json.loads(line) for path in proved for line in open(path, encoding="utf-8")]
    before = len(kept)
    kept = superseded(ready, kept)
    dropped["replaced by the proved copy of the same page"] += before - len(kept)
    added = unheld(ready, kept)
    for doc in added:
        # Its range was proved on the page itself, so none of the guesses above apply to it.
        first = {}
        for run, at in runs(words(doc["text"])):
            if len(where.get(run, ())) == 1:
                (s, a), = where[run]
                if s == doc["surah_number"] and doc["ayah_start"] <= a <= doc["ayah_end"]:
                    first.setdefault(a, at)
        starts = verse_starts(doc["text"], first)
        if starts and doc["ayah_end"] > doc["ayah_start"]:
            doc["verse_starts"] = starts
        stats[doc["tafsir_slug"]]["proved on their page"] += 1
    dropped["proved, but every verse already held from the same commentary"] += len(ready) - len(added)
    kept += added
    with open(out, "w", encoding="utf-8") as f:
        for doc in kept:
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
    print(f"{originals_read} originals read, {len(kept)} passages kept")
    for slug, s in sorted(stats.items()):
        covered = {k for d in kept if d["tafsir_slug"] == slug for k in d["verse_keys"]}
        print(f"  {slug}: {len(covered)} verses, {dict(s)}")
    print("  verses with at least one:", len({k for d in kept for k in d["verse_keys"]}), "of", len(verses))
    print("left out:")
    for why, n in dropped.most_common():
        print(f"  {n:5} {why}")


MAPPING = {"settings": {"number_of_shards": 1, "number_of_replicas": 0},
           "mappings": {"dynamic": "strict", "properties": {
               "tafsir_slug": {"type": "keyword"}, "tafsir_name": {"type": "keyword"}, "language": {"type": "keyword"},
               "surah_number": {"type": "integer"}, "ayah_start": {"type": "integer"}, "ayah_end": {"type": "integer"},
               "verse_keys": {"type": "keyword"}, "section_title": {"type": "text"}, "source_url": {"type": "keyword"},
               "text": {"type": "text"}, "verse_starts": {"type": "object", "enabled": False}}}}


def load(out, index, replicas):
    docs = [json.loads(line) for line in open(out, encoding="utf-8")]
    es("PUT", index, MAPPING)       # fails if it exists, which is the point
    for i in range(0, len(docs), 300):
        lines = []
        for n, doc in enumerate(docs[i:i + 300], i):
            lines += [json.dumps({"index": {"_id": f"{doc['tafsir_slug']}_{doc['verse_keys'][0]}_{n}"}}),
                      json.dumps(doc, ensure_ascii=False)]
        if es("POST", f"{index}/_bulk", "\n".join(lines) + "\n")["errors"]:
            sys.exit("bulk load reported errors; the alias was not moved")
    es("POST", f"{index}/_refresh")
    held = es("GET", f"{index}/_count")["count"]
    if held != len(docs):
        sys.exit(f"index holds {held}, expected {len(docs)}; the alias was not moved")
    es("PUT", f"{index}/_settings", {"number_of_replicas": replicas})
    es("POST", "_aliases", {"actions": [{"remove": {"index": f"{ALIAS}_*", "alias": ALIAS, "must_exist": False}},
                                        {"add": {"index": index, "alias": ALIAS}}]})
    print(f"{held} passages in {index}; {ALIAS} points at it")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["build", "load"])
    p.add_argument("--originals", default="tmp/tafsir-split/input")
    p.add_argument("--out", required=True)
    p.add_argument("--proved", action="append", default=[], help="a file from read_hodaalquran.py")
    p.add_argument("--index")
    p.add_argument("--replicas", type=int, default=0)
    a = p.parse_args()
    build(a.originals, a.out, a.proved) if a.step == "build" else load(a.out, a.index, a.replicas)
