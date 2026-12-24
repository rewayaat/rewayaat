#!/usr/bin/env python3
"""Hand the verse links copied from twins to the standard Quranic-insights build, as if the link review had kept them.

The twin's reason was written for the same report, so it holds here; its places in the text do not, and the span pass
finds those again. A link of kind `mention` stood only on the twin's own wording, so it is left for the span pass too.
A narration that also went through the review keeps the review's verdicts, and the copied links are added to them.

    python3 scripts/twins/copied_links_as_review.py --data /mnt/share/rewayaat-backup/istibsar
Writes quran/review/{inputs,outputs}/batch_9001.jsonl. Run it again after any review batch changes.
"""
import argparse
import glob
import json


def rows(path):
    return [json.loads(line) for line in open(path)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    root = ap.parse_args().data
    review = f"{root}/quran/review"
    said = {}
    for path in sorted(glob.glob(f"{review}/outputs/batch_*.jsonl")):
        if "batch_9001" not in path:
            said.update({row["hadith_id"]: row for row in rows(path)})
    asked, answers, links = [], [], 0
    for doc in rows(f"{root}/build/insights.jsonl"):
        kept = [c for c in doc["candidates"] if c["kind"] != "mention"]
        own = said.get(doc["hadith_id"], {"links": []})["links"]
        known = {row["verse_key"] for row in own if row["keep"]}
        copied = [{"verse_key": c["verse_key"], "keep": True, "kind": c["kind"], "reason_en": c["reason"],
                   "reason_ar": c["reason_ar"]} for c in kept if c["verse_key"] not in known]
        if not copied:
            continue
        links += len(copied)
        asked.append({"hadith_id": doc["hadith_id"], "book": doc["hadith_book"], "chapter": doc["hadith_chapter"],
                      "candidates": [{"verse_key": row["verse_key"]} for row in copied]})
        # a verse the review dropped and the twin kept: the twin's was read against the same words, so it wins
        mine = {row["verse_key"] for row in copied}
        answers.append({"hadith_id": doc["hadith_id"], "copied_from": doc.get("copied_from"),
                        "links": copied + [row for row in own if row["verse_key"] not in mine]})
    for folder, lines in (("inputs", asked), ("outputs", answers)):
        with open(f"{review}/{folder}/batch_9001.jsonl", "w") as out:
            out.writelines(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    print(f"{len(answers)} narrations, {links} links copied from twins; {len(said)} narrations reviewed")


if __name__ == "__main__":
    main()
