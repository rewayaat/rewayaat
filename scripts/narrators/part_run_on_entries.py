#!/usr/bin/env python3
"""Part the entries of al-Najāshī and Jāmiʿ al-Ruwāt read as one with the entry printed after them.

Jumayʿ b. ʿUmayr's ran on into Jamīl b. Darrāj's, so Jumayʿ stood «trusted» on Jamīl's «ثقة» and
Jamīl's page had no word of al-Ardabīlī's. Each run-on (run_on_entries.json, read by hand) is
cut where the next heading begins. The part that is the page's own man keeps the key; every other
part is APPENDED to the book, so no source key moves, and joined to the page of its man; where the
book already holds that man's entry the run-on is only cut.

Usage:
    python3 scripts/narrators/part_run_on_entries.py [--write] [--identity-dir DIR]
"""
import argparse
import copy
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
NORMALIZED = os.path.join(HERE, "..", "..", "tmp", "narrators_normalized")
PARTED = os.path.join(HERE, "..", "data", "narrators", "run_on_entries.json")
MARK = "parted from the entry before it"


def flat(text):
    return re.sub(r"\s+", " ", text or "").strip()


def part(book, items):
    """Entries added; raises where the book is not as the list describes it."""
    from narrator_schema import normalize_arabic
    added = 0
    for item in items:
        source = book[int(item["entry"].split(":")[1])]
        said = source["source_assessments"][-1]
        text = flat(said["assessment_ar"])
        if text == item["keeps"]:
            continue
        for words in [item["keeps"]] + [p["text"] for p in item["parts"]]:
            if words not in text:
                raise SystemExit(f"{item['entry']}: «{words[:60]}» is not in it")
        for piece in item["parts"]:
            if int(piece["source_key"].split(":")[1]) != len(book):
                raise SystemExit(f"{piece['source_key']}: the book holds {len(book)} entries")
            new = copy.deepcopy(source)
            new.update(source_index=len(book), primary_arabic_name=piece["heading"],
                       normalized_arabic=normalize_arabic(piece["heading"]),
                       name_tokens=[w for w in normalize_arabic(piece["heading"]).split()
                                    if w not in ("بن", "ابن")],
                       kunyah_arabic=None, reliability_grade="not_assessed",
                       reliability_grade_tokens=[], reliability_grade_raw=None,
                       flags=[], notes=f"the entry headed «{piece['heading']}»; {MARK}")
            new["source_assessments"] = [dict(said, assessment_ar=piece["text"])]
            book.append(new)
            added += 1
        said["assessment_ar"] = item["keeps"]
        for twin in item.get("also", []):
            again = book[int(twin.split(":")[1])]["source_assessments"][-1]
            if item["keeps"] not in flat(again["assessment_ar"]):
                raise SystemExit(f"{twin}: does not hold the same entry")
            again["assessment_ar"] = item["keeps"]
        if item.get("heading"):
            source["primary_arabic_name"] = item["heading"]
    return added


def joins(items):
    from identity import make_decision
    return [make_decision("same", method="run_on_entry_parted", actor="reviewer", confidence="high",
                          sources=[piece["source_key"], piece["same_as"]],
                          evidence={"why": "the same man's entry in both books", "quote": piece["text"][:200]},
                          origin={"run": "review:run_on_entries"})
            for item in items for piece in item["parts"] if piece.get("same_as")]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--normalized-dir", default=NORMALIZED)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--identity-dir", help="record the joins here as reviewer decisions")
    args = parser.parse_args()
    with open(PARTED, encoding="utf-8") as handle:
        items = json.load(handle)
    for name in sorted({item["entry"].split(":")[0] for item in items}):
        path = os.path.join(args.normalized_dir, f"{name}.json")
        with open(path, encoding="utf-8") as handle:
            book = json.load(handle)
        before = len(book)
        added = part(book, [i for i in items if i["entry"].startswith(name + ":")])
        print(f"{name}: {added} entries added after {before:,}")
        if args.write and added:
            with open(path + ".part", "w", encoding="utf-8") as handle:
                json.dump(book, handle, ensure_ascii=False)
            os.replace(path + ".part", path)
    if args.identity_dir:
        from identity import append_record
        print("joins appended, already on file:",
              append_record(os.path.join(args.identity_dir, "decisions.jsonl"), joins(items)))


if __name__ == "__main__":
    main()
