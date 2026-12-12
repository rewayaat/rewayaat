"""Link the names a corpus repair gave back to a chain.

A character lost to U+FFFD inside a name («جابر بن ي��يد») left that mention unresolved: the
resolver cannot read it, so the chain carries no link there. repair_corpus_text.py mends the
text and remaps the spans that were already stored, but a name that was never linked stays
unlinked. This re-resolves just the repaired chains and adds the links they gain.

It does not re-run the whole load. Each repaired chain is resolved together with the three
chains before it in the same book, because «عنه» and «وبهذا الإسناد» reach back to them, and only
the repaired chains are written. The merge only adds: every link already stored is kept as it
stands (with any tamyīz move already made), and a new link is taken only where no stored span
sits. In chain_people an entry is replaced only when it had no man and the new run found one.
English links come from chain_links_en's dump and are added for the men newly linked in Arabic.

Run restamp_chain_slugs.py --apply afterwards: the resolver can name a record that has since
been merged into another man.

    python3 scripts/narrators/relink_repaired_chains.py --es-host http://localhost:9202          # dry run
    python3 scripts/narrators/relink_repaired_chains.py --es-host http://localhost:9202 --live
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..", "..")
TMP = os.path.join(REPO, "tmp")
MANIFEST = os.path.join(REPO, "scripts", "data", "corpus_text_repairs.json")
CONTEXT = 3


def post(host, path, body, ndjson=False):
    data = body if ndjson else json.dumps(body).encode()
    kind = "application/x-ndjson" if ndjson else "application/json"
    request = urllib.request.Request(host + path, data, {"content-type": kind})
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def subset(served, out_dir):
    repairs = {x["id"]: x for x in json.load(open(MANIFEST))["lost_characters"]
               if x.get("field", "arabic") == "arabic"}
    rows = [json.loads(line) for line in open(served)]
    keep = set()
    for i, row in enumerate(rows):
        if row["id"] in repairs and "�" in (row.get("chain_ar") or ""):
            keep |= {k for k in range(max(0, i - CONTEXT), i + 1) if rows[k].get("book") == row.get("book")}
    picked, repaired = [], []
    for k in sorted(keep):
        row = dict(rows[k])
        fix = repairs.get(row["id"])
        if fix and fix["old"] in (row.get("chain_ar") or ""):
            row["chain_ar"] = row["chain_ar"].replace(fix["old"], fix["new"], 1)
            repaired.append(row["id"])
        picked.append(row)
    path = os.path.join(out_dir, "served.jsonl")
    with open(path, "w") as f:
        for row in picked:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path, repaired


def only(path, ids, out):
    with open(out, "w") as f:
        for line in open(path):
            if json.loads(line)["id"] in ids:
                f.write(line)
    return out


def run(*argv):
    subprocess.run([sys.executable, *argv], check=True, stdout=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--es-host", default="http://localhost:9200")
    parser.add_argument("--index", default="rewayaat_hadith")
    parser.add_argument("--served", default=f"{TMP}/narrators_chains/chains_served.jsonl")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    host = args.es_host.rstrip("/")

    work = tempfile.mkdtemp(prefix="relink_")
    served, repaired = subset(args.served, work)
    if not repaired:
        print("no served chain still holds a repaired word")
        return
    ids = set(repaired)
    run(f"{HERE}/chain_mentions.py", "--chains", served, "--out", f"{work}/mentions.jsonl")
    run(f"{HERE}/chain_resolve.py", "--mentions", f"{work}/mentions.jsonl", "--out", f"{work}/resolved.jsonl")
    resolved = only(f"{work}/resolved.jsonl", ids, f"{work}/resolved_repaired.jsonl")
    served_r = only(served, ids, f"{work}/served_repaired.jsonl")

    # The loader writes the repaired chains' links whole; what was stored before is read first,
    # so the merge below can put every old link back and keep only what the repair added.
    fields = ["chain_links", "chain_links_en", "chain_people"]
    before = {d["_id"]: d["_source"] for d in post(
        host, f"/{args.index}/_mget?_source_includes={','.join(fields)}", {"ids": sorted(ids)})["docs"]}
    run(f"{HERE}/chain_links_load.py", "--resolved", resolved, "--served", served_r,
        "--index", args.index, "--es-host", host, *(["--live"] if args.live else ["--dry-run"]))
    if not args.live:
        print(f"{len(ids)} repaired chains re-resolved in {work}; dry run, nothing written")
        return
    after = {d["_id"]: d["_source"] for d in post(
        host, f"/{args.index}/_mget?_source_includes={','.join(fields)}", {"ids": sorted(ids)})["docs"]}

    run(f"{HERE}/chain_links_en.py", "--resolved", resolved, "--served", served_r,
        "--es-host", host, "--dry-run", "--dump", f"{work}/en.jsonl")
    english = {}
    for line in open(f"{work}/en.jsonl"):
        row = json.loads(line)
        english.setdefault(row["id"], []).append(row)

    lines, added_ar, added_en, filled = [], 0, 0, 0
    for hid in sorted(ids):
        old, new = before[hid], after[hid]
        links = list(old.get("chain_links") or [])
        held = {(l["s"], l["t"]) for l in links}
        fresh = [l for l in new.get("chain_links") or [] if (l["s"], l["t"]) not in held]
        links = sorted(links + fresh, key=lambda l: l["s"])
        added_ar += len(fresh)

        found = {(p["s"], p["t"]): p for p in new.get("chain_people") or []}
        people = []
        for p in old.get("chain_people") or []:
            q = found.get((p["s"], p["t"]))
            if not p.get("p") and q and q.get("p"):
                people.append(q)
                filled += 1
            else:
                people.append(p)

        en = list(old.get("chain_links_en") or [])
        newly = {l["p"] for l in fresh} - {l["p"] for l in old.get("chain_links") or []}
        taken = [(l["s"], l["e"]) for l in en]
        for c in english.get(hid, []):
            if c["p"] in newly and c["p"] not in {l["p"] for l in en} \
                    and not any(c["s"] < e and c["e"] > s for s, e in taken):
                en.append({k: c[k] for k in ("s", "e", "t", "p", "g")})
                taken.append((c["s"], c["e"]))
                added_en += 1
        en.sort(key=lambda l: l["s"])

        lines += [json.dumps({"update": {"_index": args.index, "_id": hid}}),
                  json.dumps({"doc": {"chain_links": links, "chain_people": people,
                                      "chain_links_en": en}}, ensure_ascii=False)]
    result = post(host, "/_bulk?refresh=true", ("\n".join(lines) + "\n").encode(), ndjson=True)
    print(f"{len(ids)} repaired chains: {added_ar} Arabic links added, {added_en} English, "
          f"{filled} chain_people filled; errors={result['errors']}")
    print("now run restamp_chain_slugs.py --apply against the narrator index")


if __name__ == "__main__":
    main()
