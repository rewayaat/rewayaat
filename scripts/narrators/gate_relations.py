#!/usr/bin/env python3
"""gate_relations.py OLD NEW — index-to-index check of the Teachers & students lists.

Every row that leaves a list must be explained by one of the intended fixes; anything else is
printed as UNEXPLAINED. Imams settled before must still be settled after.
"""
import json
import os
import sys
import urllib.request
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import index_people as ip  # noqa: E402
import relations_join as rj  # noqa: E402

HOST = os.environ.get("ES_HOST", "http://localhost:9202")
F = ["narrated_from", "narrated_to", "chain_from", "chain_to", "unsaid_from", "unsaid_to"]
I = ["imams_from", "imams_to"]
SRC = ["person_id", "display_ar", "display_en", "names_ar", "names_en", "headings_ar"] + F + I


def post(path, body):
    r = urllib.request.Request(HOST + path, data=json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r))


def scan(index):
    page = post(f"/{index}/_search?scroll=5m", {"size": 1000, "_source": SRC, "query": {"match_all": {}}})
    out = {}
    while page["hits"]["hits"]:
        for hit in page["hits"]["hits"]:
            out[hit["_source"]["person_id"]] = hit["_source"]
        page = post("/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})
    return out


def key(r):
    return r.get("person_id") or r.get("imam_id") or ("name", r.get("name"))


def main(old, new):
    A, B = scan(old), scan(new)
    print(f"{len(A)} pages before, {len(B)} after; missing after: {len(set(A) - set(B))}")
    c, odd = Counter(), []
    for p, a_doc in A.items():
        b_doc = B.get(p) or {}
        own = {rj.arabic_key(a_doc.get("display_ar")), rj.english_key(a_doc.get("display_en"))} - {""}
        b_imams = {r.get("imam_id") for f in I for r in b_doc.get(f) or []}
        for f in F:
            a = {key(r): r for r in a_doc.get(f) or []}
            b = {key(r): r for r in b_doc.get(f) or []}
            b_names = ({rj.arabic_key(r.get("name_ar") or r.get("name")) for r in b_doc.get(f) or []}
                       | {rj.english_key(r.get("name")) for r in b_doc.get(f) or []})
            for k in set(a) - set(b):
                r = a[k]
                if r.get("kind") == "chain":
                    c[(f, "corpus row re-read")] += 1
                    continue
                said = r["name"]
                if r.get("name_ar") and not ip.ARABIC_RANGE.search(said) and not any(ip._imam_ids(said)):
                    said = r["name_ar"]
                ids, hinted = ip._imam_ids(said)
                if (ids | hinted) & b_imams:
                    c[(f, "moved to the Imams")] += 1
                elif ip.only_an_imam(said):
                    c[(f, "Imam-only name dropped")] += 1
                elif rj._his_own_name(r, own):
                    c[(f, "his own name dropped")] += 1
                elif (rj.arabic_key(r.get("name_ar") or r.get("name")) in b_names
                      or rj.english_key(r.get("name")) in b_names):
                    c[(f, "still there under another key")] += 1
                else:
                    c[(f, "UNEXPLAINED")] += 1
                    odd.append((p, f, r.get("name"), r.get("name_ar"), r.get("person_id"), r.get("books")))
                if "--show-self" in sys.argv and rj._his_own_name(r, own):
                    print("SELF", p, a_doc.get("display_ar"), f, r.get("name"))
            c[(f, "added")] += len(set(b) - set(a))
        for f in I:
            a = {r.get("imam_id") for r in a_doc.get(f) or [] if r.get("imam_id")}
            b = {r.get("imam_id") for r in b_doc.get(f) or [] if r.get("imam_id")}
            c[(f, "settled Imam LOST")] += len(a - b)
            c[(f, "settled Imam gained")] += len(b - a)
            if a - b:
                odd.append((p, f, "LOST", sorted(a - b), [r["name"] for r in a_doc.get(f) or []],
                            [r["name"] for r in b_doc.get(f) or []]))
    for k in sorted(c):
        print(k, c[k])
    print(f"--- {len(odd)} to look at")
    for o in odd[:40]:
        print(o)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])  # add --show-self to list own-name drops
