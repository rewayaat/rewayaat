#!/usr/bin/env python3
"""Take the PDF's page furniture out of the Tahdhib English.

PyMuPDF read three kinds of print furniture into the narration text:

- the decorative "HADITH" mark at the foot of volume 2's narrations, cut into pieces
  ("ITH HAD", "ADITH H", "H HADIT") on a line of their own - 1,573 narrations;
- the tail of a running chapter header that wrapped to a second line ("IMPURITY)",
  "SUPPLICATION.", "RAMADAN") - 56 lines;
- volume 1's acknowledgement page, after the last narration (1:1541).

A line with two capitals running and no lower-case letter is furniture: the edition sets
narration text in sentence case. Printed slips that are in the PDF itself, such as
"EES said" in 1:719, are the publisher's, and stay (we propose fixes, never apply them).

Removing a line shifts everything after it, so the English chain-link spans
(chain_links_en: s/e offsets into `english`) are moved with it, and checked against
their text.

Usage:
    python3 scripts/ingest/babulqaim_tahdhib_clean_english.py --es-host http://localhost:9202 \
        --index tahdhib_staging_20261217 --index rewayaat_hadith_tahdhib_20261217 [--dry-run]
"""
import argparse
import json
import re
import sys
import urllib.request

FURNITURE = re.compile(r"^(?=.*[A-Z]{2})[^a-z]*$")
BACK_MATTER = "\nACKNOWLEDGEMENT"


def clean(english):
    """(cleaned text, [(start, length) of each cut, in the original text])."""
    if not english:
        return english, []
    cuts = []
    end = english.find(BACK_MATTER)
    if end >= 0:
        # the volume's closing doxology sits on the line before the acknowledgement
        doxology = english.rfind("\n", 0, end)
        if doxology >= 0 and english[doxology + 1:end].startswith("Praise be to Allah"):
            end = doxology
        cuts.append((end, len(english) - end))
    else:
        end = len(english)
    pos = 0
    for line in english.split("\n"):
        start = pos
        pos += len(line) + 1
        if start >= end:
            break
        if line.strip() and FURNITURE.match(line.strip()):
            # take the newline before the line with it (or after it, for a first line)
            if start > 0:
                cuts.append((start - 1, len(line) + 1))
            else:
                cuts.append((0, min(len(line) + 1, len(english))))
    cuts.sort()
    out, last = [], 0
    for s, n in cuts:
        out.append(english[last:s])
        last = s + n
    out.append(english[last:])
    return "".join(out).rstrip(), cuts


def shift(offset, cuts):
    return offset - sum(n for s, n in cuts if s < offset)


def es(host, path, body=None, method=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(host + path, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def docs(host, index):
    q = {"size": 1000, "_source": ["english", "chain_links_en"],
         "query": {"term": {"book": "Tahdhīb al-Aḥkām"}}}
    r = es(host, f"/{index}/_search?scroll=5m", q)
    while r["hits"]["hits"]:
        yield from r["hits"]["hits"]
        r = es(host, "/_search/scroll", {"scroll": "5m", "scroll_id": r["_scroll_id"]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", action="append", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    for index in a.index:
        stats = {"docs": 0, "changed": 0, "lines": 0, "spans_moved": 0, "spans_bad": 0}
        updates = []
        for h in docs(a.es_host, index):
            stats["docs"] += 1
            src = h["_source"]
            text, cuts = clean(src.get("english"))
            if not cuts:
                continue
            stats["changed"] += 1
            stats["lines"] += len(cuts)
            doc = {"english": text}
            links = src.get("chain_links_en")
            if links:
                moved = []
                for span in links:
                    s, e = shift(span["s"], cuts), shift(span["e"], cuts)
                    if (s, e) != (span["s"], span["e"]):
                        stats["spans_moved"] += 1
                    if text[s:e] != span["t"]:
                        stats["spans_bad"] += 1
                        print(f"  span no longer matches in {h['_id']}: {span['t']!r}", file=sys.stderr)
                    moved.append({**span, "s": s, "e": e})
                doc["chain_links_en"] = moved
            updates.append((h["_id"], doc))
        print(index, stats)
        if a.dry_run or stats["spans_bad"]:
            if stats["spans_bad"]:
                print("  not written: a chain span would point at the wrong text", file=sys.stderr)
            continue
        for i in range(0, len(updates), 500):
            body = "".join(json.dumps({"update": {"_index": index, "_id": _id}}) + "\n"
                           + json.dumps({"doc": d}, ensure_ascii=False) + "\n"
                           for _id, d in updates[i:i + 500])
            req = urllib.request.Request(a.es_host + "/_bulk", data=body.encode(), method="POST",
                                         headers={"Content-Type": "application/x-ndjson"})
            with urllib.request.urlopen(req, timeout=300) as r:
                res = json.load(r)
            if res.get("errors"):
                sys.exit(f"bulk errors in {index}")
        es(a.es_host, f"/{index}/_refresh", method="POST")
        print(f"  {index} written")


if __name__ == "__main__":
    main()
