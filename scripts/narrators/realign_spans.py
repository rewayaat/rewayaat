#!/usr/bin/env python3
"""Put every chain span back on its own words.

A span stores the words it covers (`t`) and where they are (`s`, `e`). The Arabic text has
been mended since the spans were laid (corpus text repair, 2026-10), and 5,098 spans of 140,135
no longer sit on their words: most one letter early («عُثْمَانَ بْنِ عِيسَ»), and in al-Faqīh's
mashyakha whole phrases off («ا ك» for «أبي»). The site will not link a span whose offsets do
not cover its words, so those names were shown unlinked.

Each such span is moved to the occurrence of its words nearest where it was, after the span
before it, so the chain keeps its order. The man it links is not touched. A span whose words
are not in the text at all is left as it is and listed. Both `chain_links` and `chain_people`
are realigned; every move is logged, and the log read backwards is the rollback.

Usage:
    python3 scripts/narrators/realign_spans.py --es-host http://localhost:9202              # dry run
    python3 scripts/narrators/realign_spans.py --es-host http://localhost:9202 --live --log moves.json
"""
import argparse
import json
import urllib.request
from collections import Counter

FIELDS = ("chain_links", "chain_people")


def post(host, path, body):
    req = urllib.request.Request(host + path, json.dumps(body).encode(), {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=600))


def occurrences(text, words):
    out, at = [], text.find(words)
    while at >= 0:
        out.append(at)
        at = text.find(words, at + 1)
    return out


def realign(text, spans):
    """The spans, each on its words; returns (spans, moved, lost)."""
    order = sorted(range(len(spans)), key=lambda i: (spans[i].get("s", 0), i))
    out = [dict(s) for s in spans]
    moved, lost, reached = 0, 0, 0
    for i in order:
        span = out[i]
        words, s = span.get("t") or "", span.get("s", 0)
        if not words:
            continue
        if text[s:span.get("e", 0)] == words and s >= reached:
            reached = span["e"]
            continue
        # On its words but on ground a span before it has taken: two «أبيه» in one chain,
        # the first moved onto the second's word. It goes to the next one.
        found = occurrences(text, words)
        after = [f for f in found if f >= reached]
        pick = min(after or found, key=lambda f: abs(f - s), default=None)
        if pick is None:
            lost += 1
            continue
        span["s"], span["e"] = pick, pick + len(words)
        reached = span["e"]
        moved += 1
    return out, moved, lost


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", default="rewayaat_hadith")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--log")
    args = ap.parse_args()
    stats, log, bulk = Counter(), [], []
    page = post(args.es_host, f"/{args.index}/_search?scroll=5m",
                {"size": 500, "_source": ["arabic", *FIELDS], "query": {"exists": {"field": "chain_links"}}})
    def flush():
        if bulk and args.live:
            body = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in bulk).encode()
            req = urllib.request.Request(args.es_host + "/_bulk", body, {"content-type": "application/x-ndjson"})
            r = json.load(urllib.request.urlopen(req, timeout=600))
            stats["bulk errors"] += sum(1 for it in r["items"] if it["update"].get("error"))
        bulk.clear()
    while page["hits"]["hits"]:
        for hit in page["hits"]["hits"]:
            src, text = hit["_source"], hit["_source"].get("arabic") or ""
            changed = {}
            for field in FIELDS:
                spans = src.get(field) or []
                new, moved, lost = realign(text, spans)
                stats[f"{field}: spans moved"] += moved
                stats[f"{field}: spans whose words are not in the text"] += lost
                if moved:
                    changed[field] = new
                    log.append({"_id": hit["_id"], "field": field, "before": spans, "after": new})
            if changed:
                stats["narrations changed"] += 1
                bulk.append({"update": {"_index": args.index, "_id": hit["_id"]}})
                bulk.append({"doc": changed})
                if len(bulk) >= 400:
                    flush()
        page = post(args.es_host, "/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})
    flush()
    if args.log:
        json.dump(log, open(args.log, "w"), ensure_ascii=False)
    for k, v in sorted(stats.items()):
        print(f"  {v:7d}  {k}")
    print("live" if args.live else "dry run")


if __name__ == "__main__":
    main()
