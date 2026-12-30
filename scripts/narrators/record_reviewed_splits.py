#!/usr/bin/env python3
"""Record reviewed «two men in one record» judgements as reviewer decisions.

Input is a JSON list, each naming the entries that stay with the record and the entries that
are another man, with the words in the books that make them two:

    {"record": "n012308", "keep": ["tusi:6407", ...], "apart": ["khoei:32384", ...],
     "why": "...", "quote": "فالظهر أنه غير محمد بن الحسن البراني الآتي"}

Each becomes a reviewer «partition» and a reviewer «distinct» over the two groups — or over
every group, when "apart_groups" lists the entries taken off as several men. The
distinct is hard at reviewer rank, so no rule, agent or name match joins them again; the
partition is what build_people splits on. The man's other records follow whichever side
their own decisions reach. The «apart» side is minted a new id (a split, `split_from`).

"not_this_man" names entries on another page that the man taken off is not either: once he is
off, a name rule would carry him there (Jundab al-Azdī to al-Bajalī, both «ibn ʿAbd Allāh»).

A mention was attached to a page because «every entry carrying this name belongs to one man»,
which a split makes untrue. An item may name such mentions, once the split is built:

    {"record": "n026482", "release": ["mamaqani:9731", "khoei:1379"],
     "attach": {"mamaqani:9731": "najashi:1459"}, "why": "...", "quote": "..."}

«release» withdraws those attachments; «attach» gives a mention to the man whose entry it quotes.

Usage:
    python3 scripts/narrators/record_reviewed_splits.py scripts/data/narrators/reviewed_splits_2026-11-12.json
    python3 scripts/narrators/record_reviewed_splits.py FILE --dry-run
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from identity import append_record, live, load_record, make_decision  # noqa: E402

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
IDENTITY = os.path.join(REPO, "tmp", "narrators_identity")


def loosened(item, membership, record, run):
    """The decisions that take mentions off a page, and those that give one to another man."""
    names = set(item["release"])
    held = {membership.get(k) for k in names}
    if held != {item["record"]}:
        raise SystemExit(f"{item['record']}: the mentions are held by {sorted(map(str, held))}")
    old = [d["decision_id"] for d in live(record)
           if d["kind"] == "same" and d["method"] in ("mention_names_one_entry", "mention_is_entry")
           and names & set(d["sources"])]
    evidence = {"why": item["why"], "quote": item["quote"], "record": item["record"]}
    out = [make_decision("retract", method="name_is_two_mens", actor="reviewer", confidence="high",
                         targets=old, evidence=evidence, origin={"run": run})] if old else []
    for mention, entry in (item.get("attach") or {}).items():
        out.append(make_decision("same", method="mention_names_one_entry", actor="reviewer",
                                 confidence="high", sources=[entry, mention], evidence=evidence,
                                 origin={"run": run}))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("judgements")
    parser.add_argument("--identity-dir", default=IDENTITY)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with open(args.judgements) as handle:
        judgements = json.load(handle)
    with open(os.path.join(args.identity_dir, "membership.json")) as handle:
        membership = json.load(handle)
    run = "review:" + os.path.splitext(os.path.basename(args.judgements))[0]
    decisions = []
    record = None
    for item in judgements:
        if item.get("release"):
            record = record or load_record(os.path.join(args.identity_dir, "decisions.jsonl"))
            decisions += loosened(item, membership, record, run)
            continue
        # "apart_groups" when the entries taken off are themselves several men: al-Ṣayrafī's
        # page held Ibn Isḥāq of the Sīra, Ibn al-Nadīm and Ibn Abān, each apart from the others
        groups = [item["keep"]] + (item.get("apart_groups") or [item["apart"]])
        held = {membership.get(k) for g in groups for k in g}
        if held != {item["record"]}:
            raise SystemExit(f"{item['record']}: the keys are held by {sorted(map(str, held))}, "
                             "not by this record alone — check the judgement against the build")
        for kind in ("partition", "distinct"):
            decisions.append(make_decision(
                kind, method="reviewed_mixed_record", actor="reviewer", confidence="high",
                groups=groups, evidence={"why": item["why"], "quote": item["quote"],
                                         "record": item["record"]},
                origin={"run": run}))
        if item.get("not_this_man"):
            decisions.append(make_decision(
                "distinct", method="reviewed_mixed_record", actor="reviewer", confidence="high",
                groups=[item["apart"], item["not_this_man"]],
                evidence={"why": item["why"], "quote": item["quote"], "record": item["record"]},
                origin={"run": run}))
    print(f"{len(decisions)} decisions for {len(judgements)} records")
    if args.dry_run:
        return
    added, present = append_record(os.path.join(args.identity_dir, "decisions.jsonl"), decisions)
    print(f"appended {added}, already on file {present}")


if __name__ == "__main__":
    main()
