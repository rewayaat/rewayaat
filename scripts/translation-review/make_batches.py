#!/usr/bin/env python3
"""Split the extracted Tahdhib narrations into review batches (JSONL, consecutive, ~34K tokens each).

    python3 make_batches.py --root /mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib

Writes ROOT/review/inputs/batch_NNN.jsonl and ROOT/review/batches.json (index).
Each line: uid, volume, number, chapter, source_line, arabic, english.
"""
import argparse, json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--root", type=Path, required=True)
ap.add_argument("--tokens", type=int, default=34000)
a = ap.parse_args()
inp = a.root / "review" / "inputs"
inp.mkdir(parents=True, exist_ok=True)
rows = [json.loads(l) for v in range(1, 6) for l in open(a.root / "extracted" / f"tahdhib_v{v}.jsonl")]
batches, cur, size = [], [], 0
for r in rows:
    t = len(r["arabic"]) / 2.5 + len(r["english"]) / 4 + 60
    if cur and (size + t > a.tokens or cur[-1]["volume"] != r["volume"]):
        batches.append(cur); cur, size = [], 0
    cur.append(r); size += t
batches.append(cur)
index = []
for i, b in enumerate(batches, 1):
    p = inp / f"batch_{i:03d}.jsonl"
    with open(p, "w") as f:
        for r in b:
            f.write(json.dumps({"uid": f"tahdhib-v{r['volume']}-{r['number']}", "volume": r["volume"], "number": r["number"],
                                "chapter": r["chapter"], "source_line": r["source_en"], "arabic": r["arabic"],
                                "english": r["english"]}, ensure_ascii=False) + "\n")
    index.append({"batch": f"{i:03d}", "n": len(b), "first": f"v{b[0]['volume']}#{b[0]['number']}", "last": f"v{b[-1]['volume']}#{b[-1]['number']}"})
json.dump(index, open(a.root / "review" / "batches.json", "w"), indent=1)
print(len(batches), "batches;", sum(x["n"] for x in index), "narrations; sizes", min(x["n"] for x in index), "-", max(x["n"] for x in index))
