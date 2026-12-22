#!/usr/bin/env python3
"""Split a book already in the index into review batches, in make_batches.py's shape.

    python3 make_batches_es.py --es http://localhost:9202 --index rewayaat_hadith \
        --book 'Man Lā Yaḥḍuruh al-Faqīh' --prefix faqih --root /mnt/share/rewayaat-backup/faqih-review

Writes ROOT/review/inputs/batch_NNN.jsonl and ROOT/review/batches.json (index). Each line: uid,
volume, number, chapter, source_line (empty: the index holds no separate source line), arabic, english, url.
"""
import argparse, json, urllib.request
from pathlib import Path


def post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


ap = argparse.ArgumentParser()
ap.add_argument("--es", default="http://localhost:9202")
ap.add_argument("--index", default="rewayaat_hadith")
ap.add_argument("--book", required=True)
ap.add_argument("--prefix", required=True)
ap.add_argument("--root", type=Path, required=True)
ap.add_argument("--tokens", type=int, default=34000)
a = ap.parse_args()
rows, page = [], post(f"{a.es}/{a.index}/_search?scroll=5m",
                      {"size": 1000, "query": {"term": {"book": a.book}},
                       "_source": ["volume", "number", "chapter", "arabic", "english", "related"]})
while page["hits"]["hits"]:
    for h in page["hits"]["hits"]:
        s = h["_source"]
        rows.append({"id": h["_id"], "volume": int(s.get("volume") or 0), "number": int(s.get("number") or 0),
                     "chapter": s.get("chapter") or "", "arabic": s.get("arabic") or "", "english": s.get("english") or "",
                     "url": next((x.get("url") for x in s.get("related") or [] if "thaqalayn" in (x.get("url") or "")), None)})
    page = post(f"{a.es}/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})
rows.sort(key=lambda r: (r["volume"], r["number"]))
inp = a.root / "review" / "inputs"
inp.mkdir(parents=True, exist_ok=True)
batches, cur, size = [], [], 0
for r in rows:
    t = len(r["arabic"]) / 2.5 + len(r["english"]) / 4 + 60
    if cur and (size + t > a.tokens or cur[-1]["volume"] != r["volume"]):
        batches.append(cur); cur, size = [], 0
    cur.append(r); size += t
batches.append(cur)
index = []
for i, b in enumerate(batches, 1):
    with open(inp / f"batch_{i:03d}.jsonl", "w") as f:
        for r in b:
            f.write(json.dumps({"uid": f"{a.prefix}-v{r['volume']}-{r['number']}", "id": r["id"], "volume": r["volume"],
                                "number": r["number"], "chapter": r["chapter"], "source_line": "",
                                "arabic": r["arabic"], "english": r["english"], "url": r["url"]}, ensure_ascii=False) + "\n")
    index.append({"batch": f"{i:03d}", "n": len(b), "first": f"v{b[0]['volume']}#{b[0]['number']}",
                  "last": f"v{b[-1]['volume']}#{b[-1]['number']}"})
json.dump(index, open(a.root / "review" / "batches.json", "w"), indent=1)
print(len(batches), "batches;", len(rows), "narrations; sizes", min(x["n"] for x in index), "-", max(x["n"] for x in index))
