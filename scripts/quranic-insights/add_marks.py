#!/usr/bin/env python3
"""
Adds verse marks the span pass missed to the indexes as they stand, without a rebuild.

A mark is {"id", "field", "text", "target", "kind", "also"?, "occurrence"?}, `text` copied exactly from the
narration. Three places change together, or the page, the verse page and the search filter disagree:
the narration's insights document, its record per verse, and `verse_keys`/`verse_surahs` on the narration.
Marks already there, explanations and summaries are left as they are.

    add_marks.py check MARKS --es URL --hadith I --insights I --links I --quran I     writes nothing
    add_marks.py write ... --undo FILE
    add_marks.py undo  --es URL --undo FILE
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
from collections import defaultdict

import build_insights_index as B


def call(es, method, path, body=None):
    req = urllib.request.Request(f"{es}/{path}", method=method, headers={"Content-Type": "application/json"},
                                 data=None if body is None else json.dumps(body, ensure_ascii=False).encode())
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        sys.exit(f"{method} {path}: {e.code} {e.read()[:300]!r}")


def quoted(path):
    return urllib.request.quote(path, safe="")


READ = {}


def fetch(es, wanted):
    """Reads many documents in one request and keeps them for get()."""
    wanted = [w for w in dict.fromkeys(wanted) if w not in READ]
    if wanted:
        r = call(es, "POST", "_mget", {"docs": [{"_index": x, "_id": i} for x, i in wanted]})
        for w, d in zip(wanted, r["docs"]):
            READ[w] = d if d.get("found") else None


def get(es, index, i):
    fetch(es, [(index, i)])
    return READ[(index, i)]


def plan(a, marks):
    """What each document becomes. Returns [(index, id, before or None, after)] and what was refused."""
    by, refused, changes = defaultdict(list), [], []
    for m in marks:
        by[m["id"]].append(m)
    verses = {}
    targets = [(m["id"], k) for m in marks for t in [m["target"]] + m.get("also", []) for k in B.expand_target(t)]
    fetch(a.es, [(x, m["id"]) for m in marks for x in (a.hadith, a.insights)] + [(a.quran, k) for _, k in targets]
          + [(a.links, f"{k}|{i}") for i, k in targets])

    def verse(k):
        if k not in verses:
            r = get(a.es, a.quran, k)
            verses[k] = dict(r["_source"], _id=k) if r else None
        return verses[k]

    for hid, mine in by.items():
        h = get(a.es, a.hadith, hid)
        if not h:
            refused.append((hid, "no such narration"))
            continue
        old, h = h, h["_source"]
        was = get(a.es, a.insights, hid)
        doc = dict(was["_source"]) if was else {
            "hadith_id": hid, "hadith_book": h.get("book") or "", "hadith_chapter": h.get("chapter") or "",
            "candidates": [], "quotes": [], "span_surahs": [], "surahs": [], "version": "v3"}
        if was and doc.get("text_hash") and doc["text_hash"] != B.text_hash(h):
            # Only a warning: every mark, old and new, is found again in the text below.
            print("  text changed since its marks were made:", hid)
        quotes, new = list(doc.get("quotes") or []), []
        for m in mine:
            text = h.get(m["field"]) or ""
            n = text.count(m["text"])
            pos = B.place(text, m)
            keys = B.expand_target(m["target"])
            if not pos or (n > 1 and not m.get("occurrence")):
                refused.append((hid, m["target"], m["field"], f"found {n} times", m["text"][:50]))
                continue
            if not keys or not all(verse(k) for k in keys + [k for t in m.get("also", []) for k in B.expand_target(t)]):
                refused.append((hid, m["target"], "no such verse"))
                continue
            if any(q["field"] == m["field"] and q["start"] < pos[1] and pos[0] < q["end"] and q.get("shown", True) for q in quotes):
                refused.append((hid, m["target"], m["field"], "already marked there"))
                continue
            quotes = [q for q in quotes if not (q["field"] == m["field"] and q["start"] < pos[1] and pos[0] < q["end"])]
            q = {"verse_key": keys[0], "target": m["target"], "surah": None, "source": "span", "kind": m["kind"],
                 "confidence": "high", "shown": True, "field": m["field"], "start": pos[0], "end": pos[1],
                 "text": text[pos[0]:pos[1]], "also": m.get("also", [])}
            quotes.append(q)
            new.append(q)
        if not new:
            continue
        B.with_occurrence(new, h)
        doc["quotes"] = sorted(quotes, key=lambda q: (q["field"], q["start"]))
        cands = [dict(c) for c in doc.get("candidates") or []]
        have = {c["verse_key"]: c for c in cands}
        for q in new:
            for k in B.expand_target(q["target"]):
                if k in have:
                    have[k]["quoted"] = True
                    continue
                why = B.mention_reason(k, new)
                v = B.verse_card(verse(k))
                have[k] = dict(v, kind="mention", reason=why["reason_en"], reason_ar=why["reason_ar"], quoted=True,
                               rank=len(cands), combined_score=1.0, tafsir_snippets=[])
                cands.append(have[k])
        span_keys = list(doc.get("span_verse_keys") or [])
        for q in new:
            span_keys += [k for k in B.expand_target(q["target"]) if k not in span_keys]
        cards = {v["verse_key"]: v for v in doc.get("span_verses") or []}
        for q in new:
            for t in q["also"]:
                for k in B.expand_target(t):
                    cards.setdefault(k, B.verse_card(verse(k)))
        doc.update(candidates=cands, candidate_count=len(cands), top_verse_keys=[c["verse_key"] for c in cands],
                   span_verse_keys=span_keys, span_verses=[c for k, c in cards.items() if k not in have])
        doc.setdefault("text_hash", B.text_hash(h))
        doc.setdefault("generated_at", a.date)
        changes.append((a.insights, hid, was, doc))
        for k in dict.fromkeys(k for q in new for k in B.expand_target(q["target"])):
            r = get(a.es, a.links, f"{k}|{hid}")
            c, v = have[k], verse(k)
            rec = dict(r["_source"]) if r else {
                "doc_id": f"{k}|{hid}", "verse_key": k, "surah_number": v["surah_number"], "ayah_number": v["ayah_number"],
                "hadith_id": hid, "hadith_book": h.get("book") or "", "link_kind": c["kind"], "reason": c["reason"],
                "reason_ar": c["reason_ar"], "span_kinds": [], "phrases": [], "generated_at": a.date}
            own = [q for q in new if k in B.expand_target(q["target"])]
            rec["phrases"] = (rec.get("phrases") or []) + [
                {x: q[x] for x in ("field", "text", "kind", "confidence", "shown")} for q in own]
            rec["span_kinds"] = sorted(set(rec.get("span_kinds") or []) | {q["kind"] for q in own})
            rec["shown"] = True
            changes.append((a.links, f"{k}|{hid}", r, rec))
        vk = list(dict.fromkeys((h.get("verse_keys") or []) + [k for q in new for k in B.expand_target(q["target"])]))
        vs = list(dict.fromkeys((h.get("verse_surahs") or []) + [k.split(":")[0] for k in vk]))
        if vk != (h.get("verse_keys") or []) or vs != (h.get("verse_surahs") or []):
            changes.append((a.hadith, hid, old, dict(h, verse_keys=vk, verse_surahs=vs)))
    return changes, refused


def main():
    p = argparse.ArgumentParser()
    p.add_argument("do", choices=["check", "write", "undo"])
    p.add_argument("marks", nargs="?")
    for x in ("es", "hadith", "insights", "links", "undo"):
        p.add_argument(f"--{x}")
    p.add_argument("--quran", default="rewayaat_quran")
    p.add_argument("--date", default="2027-01-02T00:00:00Z")
    a = p.parse_args()
    if a.do == "undo":
        for index, i, was, _ in reversed(json.load(open(a.undo))):
            path = f"{index}/_doc/{quoted(i)}"
            call(a.es, "DELETE", path) if was is None else call(a.es, "PUT", path, was)
        for index in {x[0] for x in json.load(open(a.undo))}:
            call(a.es, "POST", f"{index}/_refresh")
        return print("put back")
    changes, refused = plan(a, json.load(open(a.marks)))
    for r in refused:
        print("REFUSED", *r)
    count = defaultdict(int)
    for index, _, was, _ in changes:
        count[(index, "changed" if was else "new")] += 1
    print({f"{i} {k}": n for (i, k), n in count.items()}, "refused", len(refused))
    if a.do == "check":
        return
    if refused:
        sys.exit("nothing written while any mark is refused")
    json.dump([(i, d, w and w["_source"], n) for i, d, w, n in changes], open(a.undo, "w"), ensure_ascii=False)
    lines = []
    for index, i, was, doc in changes:
        # Only over the copy that was read: a document changed since is refused, and named below.
        guard = {"if_seq_no": was["_seq_no"], "if_primary_term": was["_primary_term"]} if was else {}
        lines += [json.dumps({"index" if was else "create": dict(guard, _index=index, _id=i)}), json.dumps(doc, ensure_ascii=False)]
    req = urllib.request.Request(f"{a.es}/_bulk", ("\n".join(lines) + "\n").encode(), {"Content-Type": "application/x-ndjson"})
    json.load(urllib.request.urlopen(req, timeout=120))
    for index in {c[0] for c in changes}:
        call(a.es, "POST", f"{index}/_refresh")
    READ.clear()
    fetch(a.es, [(index, i) for index, i, _, _ in changes])
    bad = [i for index, i, _, doc in changes if (get(a.es, index, i) or {}).get("_source") != doc]
    print("written", len(changes), "read back different", bad)


if __name__ == "__main__":
    main()
