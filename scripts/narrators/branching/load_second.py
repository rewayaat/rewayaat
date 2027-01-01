#!/usr/bin/env python3
"""release.jsonl -> the local preview index only. It is not for the live one: ship.py is."""
import json
import os
import sys
import urllib.request

WORK = "/mnt/share/rewayaat-backup/tmp/branching_chains_20261231"
INDEX = "http://localhost:9202/rewayaat_hadith_branching_preview"


def ask(path, body, method="POST"):
    request = urllib.request.Request(INDEX + path, data=body.encode(), method=method,
                                     headers={"Content-Type": "application/x-ndjson" if "_bulk" in path else "application/json"})
    return json.load(urllib.request.urlopen(request, timeout=60))


ask("/_mapping", json.dumps({"properties": {"chain_more": {"type": "object", "enabled": False}}}), "PUT")
rows = [json.loads(row) for row in open(os.path.join(WORK, sys.argv[1] if len(sys.argv) > 1 else "release.jsonl"))]
wanted, whole = {row["id"] for row in rows}, {}
for name in ("prod.jsonl", "final.jsonl"):          # the live text, for an entry the preview does not hold yet
    for row in open(os.path.join(WORK, name)):
        doc = json.loads(row)
        if doc["id"] in wanted:
            whole.setdefault(doc["id"], {}).update(doc)
lines = []
for row in rows:
    doc = {k: v for k, v in {**whole[row["id"]], **row}.items() if k != "idx"}
    lines += [json.dumps({"update": {"_id": doc.pop("id")}}), json.dumps({"doc": doc, "doc_as_upsert": True}, ensure_ascii=False)]
items = [i["update"] for i in ask("/_bulk?refresh=true", "\n".join(lines) + "\n")["items"]]
wrong = [i for i in items if "error" in i]
print("written", len(items) - len(wrong), "refused", len(wrong), [(i["_id"], i["error"]["type"]) for i in wrong[:5]])
