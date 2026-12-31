#!/usr/bin/env python3
"""One line for every record of the corpus, saying what its chain is, so that none is passed over.

outcome: no chain | hidden chain (the text opens with one the page does not show) | no names |
         straight | branched | open (needs reading). `why` gives what needs reading in an open one.
"""
import argparse
from collections import Counter, defaultdict
import json
import re

import chain_mentions as cm
import chain_shape as cs
from chain_shape_score import evidence_from, readings

MARKS = re.compile("[\u064b-\u0652\u0670\u0640]")
CALLS = re.compile(r"(?<![ء-ي])(?:عن|حدثنا|حدثني|حدثنى|أخبرنا|اخبرنا|أخبرني|اخبرني)(?![ء-ي])")
#: Where a report with no words of its own ends, or the words of a report begin.
ENDS = re.compile(r"(?<![ء-ي])(?:مثله|نحوه|مثل ذلك|سألت|سألته|أنه|انه|قال قلت|يقول)(?![ء-ي])")
OPENS = re.compile(r"^(?:[\s\d\-–.*/\[\]]|و?(?:روى|رواه|أخبرني|أخبرنا|حدثنا|حدثني|حدثنى|عنه|عن)(?![ء-ي])|هذا|الحديث|الخبر|ما)*")


def hidden(text):
    """The chain a text opens with, or ""; read only where the page shows no chain at all."""
    plain = MARKS.sub("", text)
    end = ENDS.search(plain)
    head = plain[:min(end.end() if end else 400, 400)]
    if len(CALLS.findall(head)) < 2:
        return ""
    steps = cs.steps_of(head, [])
    lead = OPENS.match(head).end()
    first = next((s for s in steps if s["k"] in ("name", "relative", "collective", "backref_man")), None)
    return head if first and first["s"] <= lead + 25 and len(steps) >= 3 else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus"), ap.add_argument("export"), ap.add_argument("lexicon")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = [json.loads(line) for line in open(args.export)]
    evidence = evidence_from(rows, json.load(open(args.lexicon))["pairs"])
    shapes = {row["id"]: shape for row, shape, _ in readings(rows, evidence)}
    chains = {row["id"]: row for row in rows}
    count, books = Counter(), defaultdict(Counter)
    with open(args.out, "w") as out:
        for line in open(args.corpus):
            doc = json.loads(line)
            row, shape, why = chains.get(doc["id"]), shapes.get(doc["id"]), ""
            chain = row["chain"] if row else ""
            if not row:
                chain = hidden(doc.get("arabic") or "")
                outcome = "hidden chain" if chain else "no chain"
                shape = cs.read(chain, [], doc["book"], evidence) if chain else None
                why = shape["form"] if chain else ""
            elif not shape["steps"]:
                outcome = "no names"
            else:
                outcome = {"single": "straight", "branched": "branched", "unclear": "open"}[shape["form"]]
                together = {cm.bare(m.group()) for m in cm.WORD.finditer(chain)} & {"جميعا", "كلاهما"}
                if outcome == "straight" and together:
                    why = "says together, but no «و»"
            count[outcome, why] += 1
            books[doc["book"]][outcome] += 1
            out.write(json.dumps({"id": doc["id"], "book": doc["book"], "outcome": outcome, "why": why,
                                  "chain": chain, "shape": shape}, ensure_ascii=False) + "\n")
    print(sum(count.values()), "records")
    for (outcome, why), n in count.most_common():
        print(f"  {n:7,}  {outcome}  {why}")
    for book, seen in sorted(books.items(), key=lambda kv: -sum(kv[1].values())):
        print(f"  {book}: {dict(seen)}")


if __name__ == "__main__":
    main()
