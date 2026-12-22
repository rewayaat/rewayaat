#!/usr/bin/env python3
"""Mend the narrations readers reported wrong, from scripts/data/reader_report_fixes.json.

`replace` swaps one exact passage of a field; `append_next` adds the next paragraph of the same
section (Arabic and English) to a narration that is only its introduction. Each edit applies
once: a passage already replaced, or a paragraph already appended, is left alone, so the script
can be run again on any index. Every field it changes is saved first (--backup).

Usage:
    python3 scripts/apply_reader_report_fixes.py --es-host http://localhost:9202                # dry run
    python3 scripts/apply_reader_report_fixes.py --es-host http://localhost:9202 --live --backup before.json
"""
import argparse
import json
import os
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def call(host, path, body=None, method=None):
    req = urllib.request.Request(host + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method=method)
    return json.load(urllib.request.urlopen(req, timeout=120))


def source(host, index, hid):
    return call(host, f"/{index}/_doc/{urllib.parse.quote(hid)}")["_source"]


def plan(host, index, edits):
    changes, notes = {}, []
    for edit in edits:
        hid = edit["id"]
        doc = changes.get(hid) or {k: v for k, v in source(host, index, hid).items() if k in ("arabic", "english")}
        if edit["op"] == "replace":
            text = doc.get(edit["field"]) or ""
            if edit["new"] in text and edit["old"] not in text:
                notes.append(f"{hid}: already mended"); continue
            if text.count(edit["old"]) != 1:
                notes.append(f"{hid}: passage not found once, skipped"); continue
            doc[edit["field"]] = text.replace(edit["old"], edit["new"])
        elif edit["op"] == "append_next":
            nxt = source(host, index, edit["next"])
            done = False
            for field in ("arabic", "english"):
                more = (nxt.get(field) or "").strip()
                if not more:
                    continue
                if more[:80] in (doc.get(field) or ""):
                    done = True; continue
                doc[field] = (doc.get(field) or "").rstrip() + "\n" + more
            if done:
                notes.append(f"{hid}: already carries the next paragraph")
        changes[hid] = doc
    return changes, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", default="rewayaat_hadith")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--backup")
    args = ap.parse_args()
    edits = json.load(open(os.path.join(HERE, "data", "reader_report_fixes.json")))
    changes, notes = plan(args.es_host, args.index, edits)
    before = {hid: {k: v for k, v in source(args.es_host, args.index, hid).items() if k in ("arabic", "english")}
              for hid in changes}
    changed = {hid: {k: v for k, v in doc.items() if v != before[hid].get(k)} for hid, doc in changes.items()}
    changed = {hid: doc for hid, doc in changed.items() if doc}
    for n in notes:
        print(" ", n)
    print(f"  {len(changed)} narrations to change")
    if not args.live:
        print("dry run"); return
    if args.backup:
        json.dump({hid: before[hid] for hid in changed}, open(args.backup, "w"), ensure_ascii=False, indent=1)
    for hid, doc in changed.items():
        call(args.es_host, f"/{args.index}/_update/{urllib.parse.quote(hid)}", {"doc": doc}, "POST")
    call(args.es_host, f"/{args.index}/_refresh", method="POST")
    print(f"  wrote {len(changed)}")


if __name__ == "__main__":
    main()
