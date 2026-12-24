#!/usr/bin/env python3
"""Candidate pairs of a new book, settled by rule where the texts are nearly equal, the rest in batches for a reader.

    python3 -I scripts/similar/prepare_new_book_batches.py --precomputed pre_*.jsonl --known build/pairs.jsonl \
        --out DIR [--top 6] [--deep-score 40]

Tahdhib's run measured what each rank is worth: candidates 1-6 matched 72, 45, 26, 17, 13 and 9 times in 100,
7-10 about 5, and those scoring under 20 only 2. So the first six are read, and 7-10 only above --deep-score.
Writes DIR/in/batch_NNN.jsonl and DIR/auto.jsonl.
"""
import argparse
import json
import re
from pathlib import Path


def words(t):
    t = re.sub("[\u064b-\u0670ـ]", "", t or "").translate(str.maketrans("أإآٱىیکة", "ااااييكه"))
    return set(re.findall("[\u0621-\u064a]+", t))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--precomputed", nargs="+", required=True)
    ap.add_argument("--known", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--top", type=int, default=6)
    ap.add_argument("--deep-score", type=float, default=40)
    ap.add_argument("--size", type=int, default=100000, help="characters a batch")
    a = ap.parse_args()
    (a.out / "in").mkdir(parents=True, exist_ok=True)
    (a.out / "out").mkdir(exist_ok=True)
    seen = {json.loads(line)["pair"] for line in open(a.known)}
    auto, todo = [], []
    for f in a.precomputed:
        for line in open(f):
            r = json.loads(line)
            s, keep = words(r["source_arabic"]), []
            for k, c in enumerate(r["candidates"]):
                pair = "||".join(sorted((r["source_id"], c["id"])))
                if pair in seen or c["id"] == r["source_id"] or c["score"] < 20 or k >= a.top and c["score"] < a.deep_score:
                    continue
                seen.add(pair)
                w = words(c["arabic"])
                if s and w and len(s & w) / len(s | w) >= .8:
                    auto.append({"pair": pair, "verdict": "similar", "match_type": "wording", "source": "auto",
                                 "reason": "Nearly the same words."})
                else:
                    keep.append({"id": c["id"], "arabic": c["arabic"][:1500], "english": c["english"][:350]})
            if keep:
                todo.append({"id": r["source_id"], "arabic": r["source_arabic"][:2500], "english": r["source_english"][:600], "candidates": keep})
    with open(a.out / "auto.jsonl", "w") as f:
        f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in auto)
    batch, size, n = [], 0, 0
    for t in [*todo, None]:
        line = json.dumps(t, ensure_ascii=False) + "\n" if t else ""
        if batch and (t is None or size + len(line) > a.size):
            n += 1
            (a.out / f"in/batch_{n:03d}.jsonl").write_text("".join(batch))
            batch, size = [], 0
        batch.append(line)
        size += len(line)
    print(len(todo), "narrations,", sum(len(t["candidates"]) for t in todo), "pairs to read in", n, "batches;", len(auto), "settled by rule")


if __name__ == "__main__":
    main()
