#!/usr/bin/env python3
"""Put a new book's judged pairs into a copy of the similar-pairs cache, and check them.

Sources, first one wins: the pairs copied from twins (build/pairs.jsonl), the pairs settled by word overlap
(similar/auto.jsonl), and the readers' verdicts (similar/out/batch_NNN.jsonl). Two narrations of the new book whose
twins are similar to each other are linked too: the judgement was made on the same two reports.

    python3 scripts/similar/merge_new_book_pairs.py --data /mnt/share/rewayaat-backup/istibsar \\
        --prefix Al-Istibsar --cache .../tahdhib/similar/pairs_cache.json
Writes <data>/similar/pairs_cache.json (everything) and <data>/similar/new_pairs.json (this book's pairs only).
"""
import argparse
import collections
import glob
import json


def key(a, b):
    return "||".join(sorted((a, b)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--prefix", required=True, help="how the new book's ids start")
    ap.add_argument("--cache", required=True, help="the cache to extend; it is only read")
    args = ap.parse_args()
    new, how, twins = {}, collections.Counter(), collections.defaultdict(set)

    def add(a, b, verdict, source):
        if a != b and key(a, b) not in new:
            new[key(a, b)] = verdict
            how[source, verdict["verdict"]] += 1

    for line in open(f"{args.data}/build/pairs.jsonl"):
        row = json.loads(line)
        a, b = row.pop("pair").split("||")
        if row.get("source") == "twin":
            mine, other = (a, b) if a.startswith(args.prefix) else (b, a)
            twins[other].add(mine)
        add(a, b, row, "twin" if row.get("source") == "twin" else "copied")
    for line in open(f"{args.data}/similar/auto.jsonl"):
        row = json.loads(line)
        add(*row.pop("pair").split("||"), row, "auto")
    for path in sorted(glob.glob(f"{args.data}/similar/in/batch_*.jsonl")):
        asked = [json.loads(line) for line in open(path)]
        said = [json.loads(line) for line in open(path.replace("/in/", "/out/"))]
        assert [r["id"] for r in asked] == [r["id"] for r in said], path
        for ask, say in zip(asked, said):
            got = [s["id"] for s in say["similar"]] + say["rejected"]
            assert sorted(got) == sorted(c["id"] for c in ask["candidates"]), (path, ask["id"])
            for s in say["similar"]:
                add(ask["id"], s["id"], {"verdict": "similar", "match_type": s["type"], "reason": s["reason"],
                                         "source": "read"}, "read")
            for other in say["rejected"]:
                add(ask["id"], other, {"verdict": "not_similar", "source": "read"}, "read")
    cache = json.load(open(args.cache))
    for pair, verdict in cache.items():
        if isinstance(verdict, dict) and verdict.get("verdict") == "similar":
            a, b = pair.split("||")
            for one in twins.get(a, ()):
                for two in twins.get(b, ()):
                    add(one, two, {"verdict": "similar", "match_type": verdict.get("match_type") or "meaning",
                                   "reason": verdict.get("reason") or "", "source": f"twins of {pair}"}, "both twins")
    for mine in twins.values():
        for one in mine:
            for two in mine:
                add(one, two, {"verdict": "similar", "match_type": "wording", "source": "same twin",
                               "reason": "The same report, given twice in the book."}, "same twin")
    for (source, verdict), n in sorted(how.items()):
        print(f"{n:7,}  {source}: {verdict}")
    reach = {i for p, v in new.items() if v["verdict"] == "similar" for i in p.split("||") if i.startswith(args.prefix)}
    print(f"{len(reach):7,}  narrations of the book with a similar one")
    json.dump(new, open(f"{args.data}/similar/new_pairs.json", "w"), ensure_ascii=False)
    cache.update(new)
    json.dump(cache, open(f"{args.data}/similar/pairs_cache.json", "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
