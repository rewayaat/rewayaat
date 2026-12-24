#!/usr/bin/env python3
"""Cut extracted narrations into batches for the translating agents.

    python3 -I scripts/ingest/make_translation_batches.py --records R.jsonl --out DIR [--words 3000]

A batch holds about --words Arabic words and never splits a chapter unless the chapter is larger
than a batch. `before` carries the two preceding narrations, so «عنه» and «مثله» can be read.
"""
import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--words", type=int, default=3000)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    recs = [json.loads(x) for x in open(a.records)]
    batches, cur, size = [], [], 0
    for i, r in enumerate(recs):
        w = len(r["arabic"].split()) + sum(len(x.split()) for x in r["remarks_ar"])
        new_chapter = not i or recs[i - 1]["chapter_ar"] != r["chapter_ar"]
        if cur and (size + w > a.words * 1.4 or (size > a.words * .75 and new_chapter)):
            batches.append(cur)
            cur, size = [], 0
        cur.append(i)
        size += w
    batches.append(cur)
    for n, b in enumerate(batches, 1):
        doc = {"before": [recs[i]["arabic"] for i in range(max(0, b[0] - 2), b[0])],
               "narrations": [{"id": recs[i]["id"], "part": recs[i]["part_ar"], "section": recs[i]["sub_ar"],
                               "chapter": recs[i]["chapter_ar"][:260], "arabic": recs[i]["arabic"],
                               "remarks": recs[i]["remarks_ar"]} for i in b]}
        (a.out / f"batch_{n:03d}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    print(len(recs), "narrations in", len(batches), "batches")


if __name__ == "__main__":
    main()
