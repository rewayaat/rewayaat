#!/usr/bin/env python3
"""Put finished translations beside their Arabic for the reviewing agents. Only complete batches are written.

    python3 -I scripts/twins/make_review_batches.py --book istibsar --root DIR
"""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--book", required=True)
ap.add_argument("--root", type=Path, required=True)
a = ap.parse_args()
(a.root / "review/in").mkdir(parents=True, exist_ok=True)
(a.root / "review/out").mkdir(parents=True, exist_ok=True)
made, waiting, faults = 0, [], []
for f in sorted((a.root / "translate/in").glob("batch_*.json")):
    src = json.loads(f.read_text())["narrations"]
    done = a.root / "translate/out" / (f.stem + ".jsonl")
    out = [json.loads(x) for x in open(done) if x.strip()] if done.exists() else []
    if len(out) < len(src):
        waiting.append(f.stem[-3:])
        continue
    if [r["id"] for r in out] != [r["id"] for r in src]:
        faults.append(f.stem)
    by_id = {r["id"]: r for r in out}
    with open(a.root / "review/in" / (f.stem + ".jsonl"), "w") as w:
        for s in src:
            t = by_id.get(s["id"])
            if not t or len(t["remarks_en"]) != len(s["remarks"]) or not t["english"].strip():
                faults.append(s["id"])
                continue
            w.write(json.dumps({"id": s["id"], "chapter": s["chapter"][:160], "arabic": s["arabic"], "english": t["english"],
                                "remarks": s["remarks"], "remarks_en": t["remarks_en"], "note": t["note"]}, ensure_ascii=False) + "\n")
    made += 1
print("ready", made, "| waiting", len(waiting), waiting[:40], "| faults", faults[:20])
