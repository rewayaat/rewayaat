#!/usr/bin/env python3
"""Add a new book's similar pairs to an index, both ways, without touching the pairs already there.

load_llm_similar_to_es.py rewrites every narration's list from the cache. This reads each narration the new pairs
reach, adds what is missing to its own list, and writes only the ones that changed. Running it again changes nothing.

    python3 scripts/similar/load_new_pairs.py --es-host http://localhost:9202 --index rewayaat_hadith_istibsar \\
        --pairs /mnt/share/rewayaat-backup/istibsar/similar/new_pairs.json [--dry-run]
"""
import argparse
import collections
import json
import urllib.request

from load_llm_similar_to_es import MATCH_TYPE_MAP


def call(url, body, kind="application/json"):
    data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": kind})
    return json.load(urllib.request.urlopen(request, timeout=60))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--es-host", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    want = collections.defaultdict(list)
    for pair, verdict in json.load(open(args.pairs)).items():
        if verdict["verdict"] == "similar":
            a, b = pair.split("||")
            row = {"match_type": MATCH_TYPE_MAP.get(verdict.get("match_type", ""), "conceptual"),
                   "reason": verdict.get("reason", "")}
            want[a].append({"id": b, **row})
            want[b].append({"id": a, **row})
    ids, changed, added, missing = sorted(want), 0, 0, []
    base = f"{args.es_host}/{args.index}"
    for at in range(0, len(ids), 500):
        page = call(f"{base}/_mget?_source_includes=llm_similar", {"ids": ids[at:at + 500]})
        lines = []
        for doc in page["docs"]:
            if not doc.get("found"):
                missing.append(doc["_id"])
                continue
            have = doc["_source"].get("llm_similar") or []
            known = {row["id"] for row in have}
            new = [row for row in want[doc["_id"]] if row["id"] not in known]
            if new:
                changed, added = changed + 1, added + len(new)
                lines += [json.dumps({"update": {"_id": doc["_id"]}}),
                          json.dumps({"doc": {"llm_similar": have + new}}, ensure_ascii=False)]
        if lines and not args.dry_run:
            reply = call(f"{base}/_bulk", "\n".join(lines) + "\n", "application/x-ndjson")
            assert not reply["errors"], reply
    print(f"{len(ids):,} narrations reached, {changed:,} changed, {added:,} links added, not in the index: {missing[:5]}")


if __name__ == "__main__":
    main()
