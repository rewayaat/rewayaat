#!/usr/bin/env python3
"""The chains that split, onto an index that is being served, in place.

    ship.py check  --es-host URL --index INDEX              reads only
    ship.py write  --es-host URL --index INDEX --save FILE  saves the old values, then writes
    ship.py verify --es-host URL --index INDEX              reads only
    ship.py undo   --es-host URL --index INDEX --save FILE  puts the old values back

--want holds what each changed narration should become, --was what the index held when the work
began, later files over earlier ones. A narration whose text or chain has changed since is never written over: it is listed, and
nothing is written at all until it has been taken in (drift.py, moved.py, refresh.py, full.sh).
Every write names the version it read, so a change made in between is refused by Elasticsearch.
"""
import argparse
import gzip
import json
import os
import sys
import time
import urllib.request

WORK = "/mnt/share/rewayaat-backup/tmp/branching_chains_20261231"
NEW = ("chain_people", "chain_links", "chain_links_en", "chain_shape", "chain_more", "chain_supplied")
SEEN = ("arabic", "english", "chain_people", "chain_links", "chain_links_en", "chain_shape", "chain_more",
        "chain_supplied")
SHAPE = {"properties": {"chain_shape": {"type": "object", "enabled": False},
                        "chain_more": {"type": "object", "enabled": False},
                        "chain_supplied": {"type": "object", "enabled": False}}}


def rows(name):
    for line in open(os.path.join(WORK, name)):
        yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("do", choices=("check", "write", "verify", "undo"))
    parser.add_argument("--es-host", required=True)
    parser.add_argument("--index", required=True)
    parser.add_argument("--save")
    parser.add_argument("--want", default="release.jsonl")
    parser.add_argument("--was", nargs="+", default=["prod.jsonl", "final.jsonl"])
    parser.add_argument("--also", nargs="*", default=[], help="more fields the --want file holds, such as notes notes_ar")
    parser.add_argument("--pause", type=float, default=.3)
    args = parser.parse_args()
    global NEW, SEEN
    NEW, SEEN = NEW + tuple(args.also), SEEN + tuple(args.also)
    if args.do in ("write", "undo") and not args.save:
        sys.exit("--save FILE is needed: it holds the old values")

    def ask(path, body, kind="application/json", method="POST"):
        request = urllib.request.Request(f"{args.es_host}/{args.index}/{path}", data=body.encode(), method=method,
                                         headers={"Content-Type": kind, "Accept-Encoding": "gzip"})
        raw = urllib.request.urlopen(request, timeout=60).read()
        return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)

    def read(ids):
        for at in range(0, len(ids), 500):
            for doc in ask("_mget?_source_includes=" + ",".join(set(SEEN + NEW)), json.dumps({"ids": ids[at:at + 500]}))["docs"]:
                yield doc

    def send(items):
        failed = 0
        for at in range(0, len(items), 100):
            lines = []
            for ident, version, doc in items[at:at + 100]:
                lines += [json.dumps({"update": {"_id": ident, **version}}), json.dumps({"doc": doc}, ensure_ascii=False)]
            answer = ask("_bulk", "\n".join(lines) + "\n", "application/x-ndjson")
            wrong = [i["update"] for i in answer["items"] if "error" in i["update"]]
            failed += len(wrong)
            for one in wrong[:3]:
                print("  refused", one["_id"], one["error"]["reason"][:160])
            time.sleep(args.pause)
        ask("_refresh", "")
        print("written", len(items) - failed, "refused", failed)
        return failed

    def version(doc):
        return {"if_seq_no": doc["_seq_no"], "if_primary_term": doc["_primary_term"]}

    if args.do == "undo":
        old = json.load(open(args.save))
        items = [(d["_id"], version(d), {k: old[d["_id"]].get(k) for k in NEW}) for d in read(sorted(old))]
        sys.exit(1 if send(items) else 0)

    want = {d["id"]: {k: d.get(k) for k in NEW} for d in rows(args.want)}
    start = {}
    for name in args.was:          # each file holds what the one before it did not yet know
        for d in rows(name):
            if d["id"] in want:
                start.setdefault(d["id"], {}).update(d)
    live = {d["_id"]: d for d in read(sorted(want))}
    gone = [i for i, d in live.items() if not d.get("found")]
    done = {i for i, d in live.items() if d.get("found") and all(d["_source"].get(k) == want[i][k] for k in NEW)}
    moved = [i for i, d in live.items() if d.get("found") and i not in done
             and any((d["_source"].get(k) or None) != (start[i].get(k) or None) for k in SEEN)]
    print(f"{len(want)} to change | already as they should be {len(done)} | missing {len(gone)} {gone[:5]}"
          f" | changed since the copy {len(moved)} {moved[:5]}")
    if args.do == "verify":
        sys.exit(0 if len(done) == len(want) else 1)
    if gone or moved:
        sys.exit("nothing written" if args.do == "write" else 1)
    if args.do == "check":
        return
    todo = [i for i in want if i not in done]
    if todo and not os.path.exists(args.save):
        json.dump({i: {k: live[i]["_source"].get(k) for k in NEW} for i in todo}, open(args.save, "w"), ensure_ascii=False)
    held = set(json.load(open(args.save))) if todo else set()
    if not held.issuperset(todo):
        sys.exit("the file of old values is from another run; nothing written")
    ask("_mapping", json.dumps(SHAPE), method="PUT")
    sys.exit(1 if send([(i, version(live[i]), want[i]) for i in todo]) else 0)


if __name__ == "__main__":
    main()
