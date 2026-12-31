#!/usr/bin/env python3
"""Reads every chain of an export and scores each rule where the text itself gives the answer.

«جميعا» says where routes meet. The scorer hides it, reads the chain again, and compares. A rule
that decides a join is scored on the chains it decides; a join left open is counted, not wrong.
Evidence is learnt from unbranched chains only, so no answer is in it.

    python3 scripts/narrators/chain_shape_score.py EXPORT.jsonl LEX.json --out shapes.jsonl

EXPORT holds a line per narration: id, book, chain, people. LEX holds `pairs`, the (pupil, teacher)
ids the rijāl books state.
"""
import argparse
from collections import Counter, defaultdict
import json
from multiprocessing import Pool

import chain_shape as cs


EVIDENCE = cs.Evidence()


def _bare_reading(row):
    return row["book"], cs.read(row["chain"], row["people"], row["book"], cs.Evidence())


def _reading(row):
    """The shape, and the shape read with «جميعا» hidden where the text has it."""
    shape = cs.read(row["chain"], row["people"], row["book"], EVIDENCE)
    blind = None
    if shape["form"] != "single" and "marked" in shape["why"].values():
        blind = cs.read(row["chain"], row["people"], row["book"], EVIDENCE, hide_together=True)
    return shape, blind


def _hand_over(evidence):
    global EVIDENCE
    EVIDENCE = evidence


def evidence_from(rows, stated=()):
    evidence = cs.Evidence()
    evidence.stated = {tuple(pair) for pair in stated}
    with Pool(5) as pool:
        for book, result in pool.imap(_bare_reading, rows, chunksize=400):
            if result["form"] == "single":
                evidence.learn(result, book)
    return evidence


def readings(rows, evidence):
    """(row, shape, shape without the word) for every chain, in order."""
    with Pool(5, _hand_over, (evidence,)) as pool:
        for row, (shape, blind) in zip(rows, pool.imap(_reading, rows, chunksize=400)):
            yield row, shape, blind


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export")
    parser.add_argument("lex")
    parser.add_argument("--out")
    args = parser.parse_args()
    with open(args.export) as handle:
        rows = [json.loads(line) for line in handle]
    with open(args.lex) as handle:
        evidence = evidence_from(rows, json.load(handle)["pairs"])

    forms, whys, books = Counter(), Counter(), defaultdict(Counter)
    right, wrong, left, bad = Counter(), Counter(), Counter(), []
    out = open(args.out, "w") if args.out else None
    for row, shape, blind in readings(rows, evidence):
        forms[shape["form"]] += 1
        books[row["book"]][shape["form"]] += 1
        faults = cs.faults(shape)
        if faults:
            forms["faulty"] += 1
        if shape["form"] != "single":
            whys.update(shape["why"].values())
            if out:
                out.write(json.dumps({"id": row["id"], "book": row["book"], "chain": row["chain"],
                                      "faults": faults, **shape}, ensure_ascii=False) + "\n")
        if blind is None:
            continue
        vowels = "vowels" if any(cs.case(s["t"]) for s in shape["steps"][:2]) else "no vowels"
        marked = {int(k) for k, v in shape["why"].items() if v == "marked"}
        for at in marked:
            reason = blind["why"].get(str(at), "open")
            if at in blind["unclear"]:
                left[vowels] += 1
            elif blind["to"][at] == shape["to"][at]:
                right[reason, vowels] += 1
            else:
                wrong[reason, vowels] += 1
                bad.append((row["id"], reason, at))
    if out:
        out.close()
    print("forms", dict(forms))
    print("reasons", whys.most_common())
    for book, count in sorted(books.items(), key=lambda kv: -kv[1]["branched"]):
        if count["branched"] + count["unclear"]:
            print(f"  {book}: branched {count['branched']}, unclear {count['unclear']}, single {count['single']}")
    print("left open on the answer key", dict(left))
    for key in sorted(set(right) | set(wrong)):
        total = right[key] + wrong[key]
        print(f"  {key}: {right[key]}/{total} = {100 * right[key] / total:.1f}%")
    for item in bad[:25]:
        print("  wrong:", *item)


if __name__ == "__main__":
    main()
