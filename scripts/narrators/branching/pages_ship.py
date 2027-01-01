#!/usr/bin/env python3
"""The change pages_patch.py made, onto the served narrator index, in place.

    pages_ship.py check|write|verify|undo CHANGES.json --es-host URL --index INDEX

CHANGES.json holds each page's fields before and after, so it is also the way back. Nothing is
written if one of those fields has changed on a served page since; every write names the version
it read. Restart the site afterwards: NarratorService holds pages for six hours.
"""
import argparse
import json
import sys
import time
import urllib.request


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("do", choices=("check", "write", "verify", "undo"))
    parser.add_argument("changes")
    parser.add_argument("--es-host", required=True)
    parser.add_argument("--index", required=True)
    args = parser.parse_args()
    changes = json.load(open(args.changes))

    def ask(path, body, kind="application/json"):
        request = urllib.request.Request(f"{args.es_host}/{args.index}/{path}", body.encode(), {"Content-Type": kind})
        return json.load(urllib.request.urlopen(request, timeout=60))

    ids, pages = sorted(changes), {}
    for at in range(0, len(ids), 200):
        pages.update((d["_id"], d) for d in ask("_mget", json.dumps({"ids": ids[at:at + 200]}))["docs"] if d.get("found"))

    def holds(pid, side):
        page = pages.get(pid)
        return page and all(page["_source"].get(f) == v for f, v in changes[pid][side].items())

    done, still = [i for i in ids if holds(i, "after")], [i for i in ids if holds(i, "before")]
    other = sorted(set(ids) - set(done) - set(still))
    print(f"{len(ids)} pages | changed already {len(done)} | as they were {len(still)} | neither {len(other)} {other[:5]}")
    if args.do in ("check", "verify"):
        sys.exit(1 if other or args.do == "verify" and still else 0)
    if other:
        sys.exit("nothing written")
    todo, side = (still, "after") if args.do == "write" else (done, "before")
    refused = 0
    for at in range(0, len(todo), 50):
        lines = []
        for pid in todo[at:at + 50]:
            lines += [json.dumps({"update": {"_id": pid, "if_seq_no": pages[pid]["_seq_no"],
                                             "if_primary_term": pages[pid]["_primary_term"]}}),
                      json.dumps({"doc": changes[pid][side]}, ensure_ascii=False)]
        refused += sum("error" in i["update"] for i in ask("_bulk", "\n".join(lines) + "\n", "application/x-ndjson")["items"])
        time.sleep(.3)
    ask("_refresh", "")
    print("written", len(todo) - refused, "refused", refused)
    sys.exit(1 if refused else 0)


if __name__ == "__main__":
    main()
