#!/usr/bin/env python3
"""Which Ḥammād a bare «حماد» in a chain is — read from the books' own chains, then stamped.

The resolver gave every bare «حماد» to Ḥammād b. ʿĪsā: 578 links, not one to Ḥammād b.
ʿUthmān. Where the books write the name in full the two are easy to tell apart: Ibn Abī ʿUmayr
takes from «حماد بن عثمان» 121 times and from «حماد بن عيسى» 5; «حماد بن عيسى» takes from Ḥarīz
235 times and «حماد بن عثمان» never. So a bare «حماد» is scored by the neighbours it actually has
— the man who took from him and the man he took from — against those full-name counts, and moved
only where the evidence is decisive. An Imam beside him is no evidence (both Ḥammāds narrate
from al-Ṣādiq), and a neighbour joined by «و» is a co-narrator, not a teacher or pupil.

Measured before it was allowed to write (2026-12-05): on 50 links labelled by a reader it fixed
28 of the 30 wrong, broke none of the 17 right, and left the 3 undecidable alone; a neutral
reader agreed with 30 of 30 further moves; three parallel narrations naming the man in full all
agreed. It moves about 310 links, all from b. ʿĪsā to b. ʿUthmān.

It writes the man's id and slug in `chain_links` and `chain_people` for the span, and in
`chain_links_en` for the matching English span where the two line up one to one — otherwise the
English is left and the narration is listed. Nothing else in the narration is touched. Every
move is written to the change log; the log is the record and, read backwards, the rollback.

The index is the record of what is served (restamp_chain_slugs.py writes to it the same way),
so this runs on the index, and chain_links_load.py runs it again after any reload.

Usage:
    python3 scripts/narrators/chain_tamyiz.py --es-host http://localhost:9202            # dry run
    python3 scripts/narrators/chain_tamyiz.py --es-host http://localhost:9202 --live --log moves.json
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from isnad_neighbours import _locate, joined  # noqa: E402
from narrator_schema import normalize_arabic  # noqa: E402

HADITH = "rewayaat_hadith"
NARRATORS = "rewayaat_narrators"
ISA, UTHMAN = "n000394", "n000395"
FULL = {"حماد بن عيسي": ISA, "حماد بن عثمان": UTHMAN}
BARE = {"حماد", "وحماد"}
#: The evidence must reach this many full-name chains, and three times the other man's.
#: At 5 the rule moved two «يونس عن حماد» links on five chains' evidence; 10 is the floor.
LEAST, RATIO = 10, 3
_MARKS = re.compile("[ً-ْٰـ]")


def fold(text):
    return " ".join(normalize_arabic(_MARKS.sub("", text or "")).replace("ابن", "بن").split())


def post(host, path, body=None):
    request = urllib.request.Request(host + path,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def chains(host, index=HADITH):
    page = post(host, f"/{index}/_search?scroll=5m",
                {"size": 1000, "_source": ["chain_links", "arabic"],
                 "query": {"exists": {"field": "chain_links"}}})
    while page["hits"]["hits"]:
        for hit in page["hits"]["hits"]:
            spans = [dict(z) for z in sorted(hit["_source"]["chain_links"], key=lambda z: z.get("s", 0))]
            text = hit["_source"].get("arabic") or ""
            for prev, cur in zip(spans, spans[1:]):
                _, end = _locate(text, prev)
                start, _ = _locate(text, cur)
                cur["joined"] = joined(text[end:start]) if start >= end else True
            yield hit["_id"], spans
        page = post(host, "/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})


def _ordinary(span):
    return span.get("p") and not span["p"].startswith("i")


def profiles(all_chains):
    """Whom each Ḥammād takes from and is taken from by, where the books name him in full."""
    took_from, taken_by = defaultdict(Counter), defaultdict(Counter)
    for _, spans in all_chains:
        for i, span in enumerate(spans):
            who = next((pid for full, pid in FULL.items() if full in fold(span.get("t"))), None)
            if not who:
                continue
            if i + 1 < len(spans) and _ordinary(spans[i + 1]) and spans[i + 1].get("joined", True):
                took_from[who][spans[i + 1]["p"]] += 1
            if i and _ordinary(spans[i - 1]) and span.get("joined", True):
                taken_by[who][spans[i - 1]["p"]] += 1
    return took_from, taken_by


def moves(all_chains):
    """Every bare «حماد» the evidence decisively gives to the other man."""
    took_from, taken_by = profiles(all_chains)
    out, kept = [], Counter()
    for hid, spans in all_chains:
        for i, span in enumerate(spans):
            if fold(span.get("t")) not in BARE or span.get("p") not in (ISA, UTHMAN):
                continue
            before = spans[i - 1]["p"] if i and span.get("joined", True) and _ordinary(spans[i - 1]) else None
            after = (spans[i + 1]["p"] if i + 1 < len(spans) and spans[i + 1].get("joined", True)
                     and _ordinary(spans[i + 1]) else None)
            score = {who: taken_by[who].get(before, 0) + took_from[who].get(after, 0)
                     for who in (ISA, UTHMAN)}
            best = ISA if score[ISA] >= score[UTHMAN] else UTHMAN
            other = UTHMAN if best == ISA else ISA
            if not (score[best] >= LEAST and score[best] >= RATIO * max(score[other], 1)):
                kept["undecided, left as it is"] += 1
            elif best == span["p"]:
                kept["evidence agrees with the link"] += 1
            else:
                out.append({"narration": hid, "s": span["s"], "e": span["e"], "text": span.get("t"),
                            "old": span["p"], "new": best, "before": before, "after": after,
                            "evidence": score})
    return out, kept


def slug(host, pid, index=NARRATORS):
    return post(host, f"/{index}/_doc/{pid}?_source_includes=slug")["_source"].get("slug", "")


def apply(host, planned, index=HADITH, live=False):
    """Stamp the moves on the narrations. Returns (narrations written, English left, failures)."""
    slugs = {pid: slug(host, pid) for pid in {m["new"] for m in planned} | {m["old"] for m in planned}}
    by_narration = defaultdict(list)
    for move in planned:
        by_narration[move["narration"]].append(move)
    lines, english_left, written = [], [], 0
    for hid, its in by_narration.items():
        doc = post(host, f"/{index}/_doc/{urllib.request.quote(hid)}?_source_includes="
                         "chain_links,chain_people,chain_links_en")["_source"]
        at = {(m["s"], m["e"]): m for m in its}
        # The old man's Arabic spans as they stand, before anything is changed: the English
        # pairs off with these one to one, or is left alone.
        arabic_of_old = sorted(((z["s"], z["e"]) for z in doc.get("chain_links") or []
                                if z.get("p") in {m["old"] for m in its}))
        changed = {}
        for field in ("chain_links", "chain_people"):
            spans = doc.get(field) or []
            for span in spans:
                move = at.get((span.get("s"), span.get("e")))
                if move and span.get("p") == move["old"]:
                    span["p"], span["g"] = move["new"], slugs[move["new"]]
            changed[field] = spans
        english = doc.get("chain_links_en") or []
        english_of_old = sorted((z for z in english if z.get("p") in {m["old"] for m in its}),
                                key=lambda z: z["s"])
        if english_of_old and len(english_of_old) == len(arabic_of_old):
            for key, span in zip(arabic_of_old, english_of_old):
                move = at.get(key)
                if move:
                    span["p"], span["g"] = move["new"], slugs[move["new"]]
            changed["chain_links_en"] = english
        elif english_of_old:
            english_left.append(hid)
        lines += [{"update": {"_index": index, "_id": hid}}, {"doc": changed}]
        written += 1
    failures = 0
    if live and lines:
        for start in range(0, len(lines), 400):
            payload = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines[start:start + 400])
            request = urllib.request.Request(host + "/_bulk", data=payload.encode(),
                                             headers={"Content-Type": "application/x-ndjson"})
            with urllib.request.urlopen(request) as response:
                answer = json.load(response)
            errors = [item["update"] for item in answer.get("items", [])
                      if item.get("update", {}).get("error")]
            failures += len(errors)
            for error in errors[:3]:
                print("  failed:", error.get("_id"), json.dumps(error.get("error"))[:300])
        post(host, f"/{index}/_refresh")
    return written, english_left, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--es-host", default="http://localhost:9200")
    parser.add_argument("--index", default=HADITH)
    parser.add_argument("--live", action="store_true", help="write the moves (default: dry run)")
    parser.add_argument("--log", default="chain_tamyiz_moves.json", help="the change log")
    args = parser.parse_args()
    all_chains = list(chains(args.es_host, args.index))
    planned, kept = moves(all_chains)
    with open(args.log, "w") as handle:
        json.dump(planned, handle, ensure_ascii=False, indent=0)
    print(f"{len(planned)} links to move;", dict(kept), "->", args.log)
    print("moves:", dict(Counter((m["old"], m["new"]) for m in planned)))
    written, english_left, failures = apply(args.es_host, planned, args.index, live=args.live)
    print(f"{written} narrations {'written' if args.live else 'would be written'}; "
          f"English left where it does not pair off: {len(english_left)}"
          + (f"; {failures} failed" if failures else ""))
    if not args.live:
        print("dry run — nothing written; pass --live")


if __name__ == "__main__":
    main()
