#!/usr/bin/env python3
"""Bring the English chain links back to the men the Arabic chain names.

    english_follows_arabic.py --index INDEX [--es-host URL] [--apply]

The English chain is aligned to the Arabic, never resolved by itself (chain_links_en.py). When an
Arabic link is corrected afterwards and the English is not, the two name different men in one
chain: 558 links did by 2026-12-31, 349 of them «حماد» of Ibn Abī ʿUmayr, Ibn ʿUthmān in Arabic
and Ibn ʿĪsā in English. Run this after anything that moves Arabic links.

An English link to a man the Arabic chain does not hold is moved where one Arabic link in the same
stretch of the chain has the same name; otherwise it is taken off, since what the Arabic refuses
the English refuses too («سعد عن أبي جعفر عن علي بن حديد» is no Imam). REVIEWED holds the links
read one by one and found right although the Arabic has none in that place.
"""
import argparse
from collections import Counter
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chain_links_en import AGREE, same_man, skeleton_ar, skeleton_en  # noqa: E402

REVIEWED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "narrators",
                        "english_links_reviewed_2026-12-31.json")


def _named(value, out):
    """Every person id the Arabic chain holds, those it only offers as candidates too."""
    if isinstance(value, list):
        for item in value:
            _named(item, out)
    elif isinstance(value, dict):
        if value.get("p"):
            out.add(value["p"])
        for item in value.values():
            _named(item, out)
    return out


def settle(source, reviewed=()):
    """(the English links as they should be, what was done to each that changed).

    `reviewed` is {(place, person id): the man meant, or None to leave it} for this narration."""
    reviewed = dict(reviewed)
    arabic = sorted((l for l in source.get("chain_links") or [] if l.get("p")), key=lambda l: l["s"])
    english = sorted((dict(l) for l in source.get("chain_links_en") or []), key=lambda l: l["s"])
    holds = _named([source.get("chain_links"), source.get("chain_people")], set())
    men = [l["p"] for l in arabic]
    slugs = {l["p"]: l.get("g", "") for l in arabic}
    out, did = [], []
    for at, link in enumerate(english):
        key = (link["s"], link.get("p"))
        if not link.get("p") or link["p"] in holds or key in reviewed and reviewed[key] is None:
            out.append(link)
            continue
        if key in reviewed:
            to = reviewed[key]
        else:
            before = [men.index(l["p"]) for l in english[:at] if l["p"] in men]
            after = [len(men) - 1 - men[::-1].index(l["p"]) for l in english[at + 1:] if l["p"] in men]
            taken = {l["p"] for l in english if l is not link}
            like = {a["p"] for i, a in enumerate(arabic)
                    if max(before, default=-1) < i < min(after, default=len(men)) and a["p"] not in taken
                    and same_man(skeleton_en(link["t"]), skeleton_ar(a["t"]), AGREE)}
            to = like.pop() if len(like) == 1 else None
        did.append((link["s"], link["t"], link["p"], to))
        if to:
            out.append({**link, "p": to, "g": slugs[to]})
    return out, did


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--index", required=True)
    parser.add_argument("--es-host", default="http://localhost:9202")
    parser.add_argument("--save", help="write the old links of every narration changed to this file")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    def ask(path, body, kind="application/json"):
        request = urllib.request.Request(f"{args.es_host}/{args.index}/{path}", data=body.encode(),
                                         headers={"Content-Type": kind})
        return json.load(urllib.request.urlopen(request, timeout=120))

    reviewed = {}
    for item in json.load(open(REVIEWED)):
        reviewed.setdefault(item["id"], {})[(item["s"], item["p"])] = item["to"]
    counts, lines, old, after = Counter(), [], {}, None
    while True:
        body = {"size": 1500, "sort": [{"_doc": "asc"}], "seq_no_primary_term": True,
                "_source": ["chain_links", "chain_links_en", "chain_people"],
                "query": {"exists": {"field": "chain_links_en"}}}
        if after:
            body["search_after"] = after
        hits = ask("_search", json.dumps(body))["hits"]["hits"]
        if not hits:
            break
        for hit in hits:
            links, did = settle(hit["_source"], reviewed.get(hit["_id"], {}))
            counts["narrations read"] += 1
            if not did:
                continue
            counts["narrations to change"] += 1
            for _, _, was, to in did:
                counts["moved" if to else "taken off, an Imam's" if was[0] == "i" else "taken off"] += 1
            old[hit["_id"]] = hit["_source"]["chain_links_en"]
            lines.append((hit, links))
        after = hits[-1]["sort"]
        time.sleep(.2)
    for label, n in counts.items():
        print(f"{n:7,}  {label}")
    if args.save:
        json.dump(old, open(args.save, "w"), ensure_ascii=False)
    if not args.apply:
        return
    errors = 0
    for at in range(0, len(lines), 50):
        bulk = "".join(json.dumps({"update": {"_id": h["_id"], "if_seq_no": h["_seq_no"],
                                              "if_primary_term": h["_primary_term"]}}) + "\n"
                       + json.dumps({"doc": {"chain_links_en": links}}, ensure_ascii=False) + "\n"
                       for h, links in lines[at:at + 50])
        errors += sum("error" in item["update"] for item in ask("_bulk", bulk, "application/x-ndjson")["items"])
        time.sleep(.5)
    print("written", len(lines), "errors", errors)


if __name__ == "__main__":
    main()
