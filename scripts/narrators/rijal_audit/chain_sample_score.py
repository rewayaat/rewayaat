#!/usr/bin/env python3
"""Score readers' answers on a chain-link sample (chain_sample.py) against what the site links.

For each item: agree (the reader chose the card the site links), wrong (the reader chose another
card, or «none of these» where the site links a man), open (the site links nobody and the
reader chose a card), or undecided («cannot tell»). Rates are per stratum, with the names and
books where readers disagree most, and the disagreements listed for a second reading.

Usage:
    python3 scripts/narrators/rijal_audit/chain_sample_score.py tmp/narrators_audit/chains_20261222
"""
import glob
import json
import os
import sys
from collections import Counter, defaultdict


def verdict(key, ans):
    a = ans.get("answer")
    if a == "cannot_tell":
        return "undecided"
    if not key["linked"]:
        return "open" if a in key["cards"] else "agree_unlinked"
    if a == key["linked_card"]:
        return "agree"
    return "wrong"


def main():
    kit = sys.argv[1]
    keys = {k["id"]: k for k in json.load(open(os.path.join(kit, "items.json")))}
    answers = {}
    for path in sorted(glob.glob(os.path.join(kit, "out", "p*.json"))):
        for a in json.load(open(path)):
            answers[a["id"]] = a
    missing = [i for i in keys if i not in answers]
    rows = defaultdict(Counter)
    confident = defaultdict(Counter)
    by_name, by_book, disputes = defaultdict(Counter), defaultdict(Counter), []
    for i, k in keys.items():
        if i not in answers:
            continue
        a = answers[i]
        v = verdict(k, a)
        rows[k["stratum"]][v] += 1
        if a.get("confidence") == "high" and not a.get("from_knowledge"):
            confident[k["stratum"]][v] += 1
        by_name[k["fold"]][v] += 1
        by_book[(k["stratum"], k["narration"].rsplit(":", 1)[0].split("-Volume")[0])][v] += 1
        if v in ("wrong", "open"):
            disputes.append({**k, "answer": a.get("answer"), "answer_pid": k["cards"].get(a.get("answer")),
                             "confidence": a.get("confidence"), "why": a.get("why"),
                             "from_knowledge": a.get("from_knowledge")})
    print(f"answered {len(answers)} of {len(keys)}; missing {len(missing)}")
    print(f"{'stratum':11} {'n':>4} {'agree':>6} {'wrong':>6} {'undec':>6} {'open':>5}  wrong% of decided   (high-confidence, packet-only: wrong/decided)")
    for s, c in rows.items():
        n = sum(c.values())
        decided = c["agree"] + c["wrong"]
        hc = confident[s]
        hd = hc["agree"] + hc["wrong"]
        print(f"{s:11} {n:4} {c['agree']:6} {c['wrong']:6} {c['undecided']:6} {c['open']:5}  "
              f"{(100 * c['wrong'] / decided if decided else 0):5.1f}%   ({hc['wrong']}/{hd})")
    print("\nnames with the most wrong:")
    for name, c in sorted(by_name.items(), key=lambda x: -x[1]["wrong"])[:20]:
        if c["wrong"]:
            print(f"  {name}: wrong {c['wrong']}, agree {c['agree']}, undecided {c['undecided']}")
    json.dump(disputes, open(os.path.join(kit, "disputes.json"), "w"), ensure_ascii=False, indent=1)
    print(f"\n{len(disputes)} disputes written to disputes.json")


if __name__ == "__main__":
    main()
