#!/usr/bin/env python3
"""Put back the entries of al-Khoei's Muʿjam that the first extraction lost.

Two causes, 67 entries (scripts/data/narrators/khoei_entries_recovered.json, read by hand):

* A slip in the printed number («4892 - حميد بن سعدة» for 4092) hid an entry inside the one before
  it, so Hānī b. ʿUrwa's death stood on the page of Hānī b. Ayyūb and Hānī b. ʿUrwa had no entry.
* Twelve men headed «جعفر بن محمد», «علي بن محمد» or «الحسن بن علي» were set aside as Imams. They
  are filed here under the name their own entry goes on to give.

Each is APPENDED to the book, so no source key moves, and the entry it was hidden in is cut back to
its own words. Run once; a second run finds them on file and changes nothing.

Usage:
    python3 scripts/narrators/recover_khoei_entries.py --tmp-dir DIR [--write]
    python3 scripts/narrators/normalize_extraction.py --books khoei --tmp-dir DIR
"""
import argparse
import copy
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(HERE, "..", "..", "tmp")
RECOVERED = os.path.join(HERE, "..", "data", "narrators", "khoei_entries_recovered.json")
MARK = "recovered from the printed text"


def flat(text):
    return re.sub(r"\s+", " ", text or "").strip()


def recover(book, items):
    """(entries added, entries cut back); raises where the book is not as the list describes it."""
    held = {flat(p["source_assessments"][-1]["assessment_ar"]) for p in book
            if MARK in (p.get("notes") or "")}
    added, cut = 0, 0
    first = {}
    for item in items:
        if "after" in item:
            first.setdefault(item["after"], item)
    for item in items:
        if flat(item["text"]) in held:
            continue
        source = int((item.get("after") or item["instead_of"]).split(":")[1])
        new = copy.deepcopy(book[source])
        said = flat(book[source]["source_assessments"][-1]["assessment_ar"])
        if item.get("after") and item["text"] not in said:
            raise SystemExit(f"{item['entry']}: its words are not in {item['after']}")
        new["primary_arabic_name"] = item["heading"]
        new["primary_english_name"] = None
        new["arabic_aliases"], new["english_aliases"] = [], []
        new["notes"] = re.sub(r"printed entry \d+", f"printed entry {item['entry']}",
                              new["notes"]) + f"; {MARK}"
        new["source_assessments"] = [dict(new["source_assessments"][-1], assessment_ar=item["text"])]
        book.append(new)
        added += 1
    for key, item in first.items():
        entry = book[int(key.split(":")[1])]["source_assessments"][-1]
        said = flat(entry["assessment_ar"])
        at = said.find(item["text"])
        if at > 0:
            entry["assessment_ar"] = re.sub(r"\s*\$?\s*\(?[\d ]*\)?\s*-?\s*$", "", said[:at]).strip()
            cut += 1
    return added, cut


def joins(items):
    """The older entry each is, on al-Khoei's words: he quotes it, or says who the man is."""
    from identity import make_decision
    return [make_decision("same", method="khoei_entry_recovered", actor="reviewer", confidence="high",
                          sources=[item["source_key"], other],
                          evidence={"why": "al-Khoei quotes this entry or says it is the same man",
                                    "quote": item["quote"]},
                          origin={"run": "review:khoei_entries_recovered"})
            for item in items for other in item.get("same_as", [])]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tmp-dir", default=TMP)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--identity-dir", help="record the joins here as reviewer decisions")
    args = parser.parse_args()
    path = os.path.join(args.tmp_dir, "narrators_book_khoei.json")
    with open(path, encoding="utf-8") as handle:
        book = json.load(handle)
    before = len(book)
    with open(RECOVERED, encoding="utf-8") as handle:
        added, cut = recover(book, json.load(handle))
    print(f"{added} entries added after {before:,}, {cut} cut back to their own words")
    if args.write and (added or cut):
        with open(path + ".part", "w", encoding="utf-8") as handle:
            json.dump(book, handle, ensure_ascii=False)
        os.replace(path + ".part", path)
    if args.identity_dir:
        from identity import append_record
        with open(RECOVERED, encoding="utf-8") as handle:
            print("joins appended, already on file:", append_record(
                os.path.join(args.identity_dir, "decisions.jsonl"), joins(json.load(handle))))


if __name__ == "__main__":
    main()
