#!/usr/bin/env python3
"""Write Tahdhīb's Arabic chapter titles (scripts/data/tahdhib_chapter_ar.json) and section_ar
onto its narrations: a partial update of those two fields only.

    python3 scripts/ingest/babulqaim_tahdhib_chapter_ar.py --es-host http://localhost:9202 \
        --index tahdhib_staging_20261217 [--index rewayaat_hadith_tahdhib_20261217] [--dry-run]

section_ar follows the other Thaqalayn books: «القسم N».
"""
import argparse, json, urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "tahdhib_chapter_ar.json"
BOOK = "Tahdhīb al-Aḥkām"


def call(url, body=None, nd=False):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    req = urllib.request.Request(url, data, {"Content-Type": "application/x-ndjson" if nd else "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=300))


ap = argparse.ArgumentParser()
ap.add_argument("--es-host", required=True)
ap.add_argument("--index", action="append", required=True)
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
titles = json.load(open(DATA))["titles"]
for index in a.index:
    body = {"size": 1000, "_source": ["part", "chapter", "section"], "query": {"term": {"book": BOOK}}}
    page = call(f"{a.es_host}/{index}/_search?scroll=5m", body)
    lines, missing, n = [], set(), 0
    while page["hits"]["hits"]:
        for h in page["hits"]["hits"]:
            s = h["_source"]
            t = titles.get(f"{s.get('part', '')}\t{s.get('chapter', '')}")
            if not t:
                missing.add((s.get("part"), s.get("chapter")))
                continue
            doc = {"chapter_ar": t["chapter_ar"]}
            if s.get("section"):
                doc["section_ar"] = f"القسم {s['section']}"
            lines += [json.dumps({"update": {"_index": index, "_id": h["_id"]}}), json.dumps({"doc": doc}, ensure_ascii=False)]
            n += 1
        page = call(f"{a.es_host}/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})
    print(f"{index}: {n} narrations get a title; {len(missing)} chapters without one {sorted(missing)[:3]}")
    if a.dry_run:
        continue
    for i in range(0, len(lines), 1000):
        r = call(f"{a.es_host}/_bulk?refresh=false", ("\n".join(lines[i:i + 1000]) + "\n").encode(), nd=True)
        assert not r["errors"], str(r)[:400]
    call(f"{a.es_host}/{index}/_refresh", b"")
    print(f"{index}: written")
