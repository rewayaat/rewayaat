#!/usr/bin/env python3
"""What the corrected chains change on the narrator pages, as a change to the pages being served.

    pages_patch.py LIVE OLD NEW OUT.json [--es-host URL]

LIVE is a copy of the served narrator index; OLD and NEW are two builds by the same code, on the
chains before and after. A build is not shipped whole: the served pages hold corrections written
straight onto them since the last one, and a build would take those off. So only what differs
between OLD and NEW is carried over, row by row.

A row the books print that lost its link in NEW keeps the live one: no chain contradicts it, only
the rough guess at generations moved.
"""
import argparse
import json
import urllib.request
from collections import Counter

LISTS = ("narrated_from", "narrated_to", "chain_from", "chain_to")
NAMES = ("names_en", "normalized_en")
HIS = ("display_ar", "display_en", "slug")


def key(row):
    return row.get("person_id") or row.get("imam_id") or ("name", row.get("name_ar") or row.get("name"))


def words(row):
    return row.get("name_ar") or row.get("name"), tuple(row.get("books") or ())


def merge(live, old, new, people):
    """The live rows with what changed from `old` to `new` put in, in the order `new` has them."""
    was, now = {key(r): r for r in old}, {key(r): r for r in new}
    unlinked = {words(r) for r in new if not r.get("person_id")} - {words(r) for r in old if not r.get("person_id")}
    kept = {k for k, r in was.items() if k not in now and r.get("person_id") and r.get("books") and words(r) in unlinked}
    loose = {("name", words(was[k])[0]) for k in kept}
    out, seen = [], set()
    for row in live:
        k = key(row)
        if k in was and k not in now and k not in kept:
            continue
        row = dict(row)
        if k in was and k in now:
            for field in was[k].keys() | now[k].keys():
                if was[k].get(field) != now[k].get(field) and field not in HIS:
                    if field in now[k]:
                        row[field] = now[k][field]
                    else:
                        row.pop(field, None)
        out.append(row)
        seen.add(k)
    for k, row in now.items():
        if k not in was and k not in seen and k not in loose:
            out.append(dict(row))
    for row in out:
        man = people.get(row.get("person_id"))
        if man:
            row.update({f: man[f] for f in HIS if man.get(f) and f in row})
    place = {k: n for n, k in enumerate(now)}
    if [key(r) for r in live] == [key(r) for r in old]:
        out.sort(key=lambda r: place.get(key(r), len(place)))
    return out


def patch(live, old, new, people):
    change = {}
    for field in LISTS:
        if (old.get(field) or []) != (new.get(field) or []):
            rows = merge(live.get(field) or [], old.get(field) or [], new.get(field) or [], people)
            if rows != (live.get(field) or []):
                change[field] = rows
    if old.get("chain_count") != new.get("chain_count"):
        change["chain_count"] = (live.get("chain_count") or 0) + (new.get("chain_count") or 0) - (old.get("chain_count") or 0)
    if "chain_from" in change or "chain_to" in change:
        change["chain_only_count"] = sum(len(change.get(f, live.get(f) or [])) for f in ("chain_from", "chain_to"))
    for field in NAMES:
        more = [n for n in new.get(field) or [] if n not in (old.get(field) or []) and n not in (live.get(field) or [])]
        if more:
            change[field] = (live.get(field) or []) + more
    return change


def scan(host, index):
    def ask(path, body):
        request = urllib.request.Request(f"{host}/{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(request, timeout=120))
    page, out = ask(f"{index}/_search?scroll=3m", {"size": 1000, "query": {"match_all": {}}}), {}
    while page["hits"]["hits"]:
        out.update((h["_id"], h["_source"]) for h in page["hits"]["hits"])
        page = ask("_search/scroll", {"scroll": "3m", "scroll_id": page["_scroll_id"]})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("live"), parser.add_argument("old"), parser.add_argument("new"), parser.add_argument("out")
    parser.add_argument("--es-host", default="http://localhost:9202")
    parser.add_argument("--live-host", help="read LIVE itself, not a copy that may have gone stale")
    args = parser.parse_args()
    live = scan(args.live_host or args.es_host, args.live)
    old, new = (scan(args.es_host, i) for i in (args.old, args.new))
    counts, changes = Counter(), {}
    for pid in live.keys() & old.keys() & new.keys():
        change = patch(live[pid], old[pid], new[pid], live)
        if change:
            changes[pid] = {"before": {f: live[pid].get(f) for f in change}, "after": change}
            counts.update(change.keys())
            for field in LISTS:
                if field in change:
                    a, b = {key(r) for r in live[pid].get(field) or []}, {key(r) for r in change[field]}
                    counts["rows added"] += len(b - a)
                    counts["rows taken off"] += len(a - b)
    json.dump(changes, open(args.out, "w"), ensure_ascii=False)
    print(len(changes), "pages to change")
    for label, n in counts.most_common():
        print(f"{n:7,}  {label}")


if __name__ == "__main__":
    main()
