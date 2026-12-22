#!/usr/bin/env python3
"""A blind, stratified sample of chain links, for readers to say who each name is.

Each sampled name in a chain goes to a reader with the chain it sits in and a short card for
every page that carries the name, shuffled. Nothing marks which page the site links it to, and
the cards hold only what the rijāl books say (entries, Imams, dates, the men the books say he
took from and who took from him), never the site's own chain counts, so a reader cannot simply
agree with the resolver. A reader may answer a card, «none of these», or «cannot tell».

Strata are the resolver's own outcomes (`o` in chain_people): one, convention, chosen, several,
none, and relative / back-reference, sampled at fixed sizes with a fixed seed, so the closing
audit can draw a fresh sample the same way and the two can be compared.

Writes `items.json` (the answer key: which card the site links each item to) and packets of
items for readers (`packets/p01.json` …), which do not carry the key.

Usage:
    python3 scripts/narrators/rijal_audit/chain_sample.py --out tmp/narrators_audit/chains_20261222
"""
import argparse
import json
import os
import random
import re
import sys
import urllib.request
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from narrator_schema import normalize_arabic  # noqa: E402

SIZES = {"one": 200, "convention": 150, "chosen": 250, "several": 150, "none": 100,
         "imam": 120, "relative": 120}
#: The Imams a kunya in a chain can be (the man before him decides which), with the year each died.
IMAM_KUNYAS = {"ابي جعفر": ["i05", "i09"], "ابو جعفر": ["i05", "i09"],
               "ابي عبد الله": ["i06", "i03"], "ابو عبد الله": ["i06", "i03"],
               "ابي الحسن": ["i01", "i07", "i08", "i10"], "ابو الحسن": ["i01", "i07", "i08", "i10"],
               "ابي محمد": ["i02", "i04", "i11"], "ابو محمد": ["i02", "i04", "i11"],
               "ابي ابراهيم": ["i07"], "ابي القاسم": ["i00"]}
IMAM_DIED = {"i00": 11, "i01": 40, "i02": 50, "i03": 61, "i04": 95, "i05": 114, "i06": 148,
             "i07": 183, "i08": 203, "i09": 220, "i10": 254, "i11": 260, "i13": 11}
RELATIVE = {"relative", "backref_chain", "backref_man"}
COMPILER_DIED = {
    "Al-Kāfi": 329, "Al-Amālī": 381, "Al-Khiṣāl": 381, "Thawāb al-Aʿmāl wa ʿiqāb al-Aʿmāl": 381,
    "Maʿānī al-ʾAkhbār": 381, "ʿUyūn akhbār al-Riḍā": 381, "Al-Tawḥīd": 381,
    "Ṣifāt al-Shīʿa": 381, "Faḍaʾil al-Shīʿa": 381, "Man Lā Yaḥḍuruh al-Faqīh": 381,
    "Kāmil al-Ziyārāt": 368, "Tahdhīb al-Aḥkām": 460, "Kitāb al-Ghayba": 360, "Kitāb al-Zuhd": 250, "Kitāb al-Muʾmin": 250,
}
PER_PACKET = 40
CARDS = 6


def post(host, path, body):
    req = urllib.request.Request(host + path, json.dumps(body).encode(),
                                 {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=300))


def scroll(host, index, body):
    page = post(host, f"/{index}/_search?scroll=5m", body)
    while page["hits"]["hits"]:
        yield from page["hits"]["hits"]
        page = post(host, "/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})


def key(text):
    k = normalize_arabic(text or "")
    if k.startswith("و") and len(k) > 3 and not k.startswith("وهب"):
        k = k[1:]
    return k


def stratum(span):
    """The resolver's outcome, with Imams and resolved relative terms («أبيه», «عنه») apart:
    the one question for them is which Imam, or whether the father is the man named."""
    o = span.get("o") or ("one" if span.get("p") else "none")
    if span.get("k") == "imam":
        # «أبي عبد الله» with one candidate is al-Ṣādiq 11,482 times; the question is the kunyas
        # the resolver had to choose between.
        return "imam" if o in ("chosen", "convention", "several") else None
    if span.get("k") in ("relative", "backref_man"):
        return "relative" if span.get("p") else None
    if span.get("k") not in (None, "name"):
        return None
    return o if o in SIZES else None


def card(doc):
    """What the books say of a man, without anything the site's own chains taught it."""
    if doc.get("kind") == "imam":
        return {"name": doc.get("display_ar"), "imam": True, "died": IMAM_DIED.get(doc.get("person_id"))}
    life = doc.get("life") or {}
    def names(fields):
        seen = []
        for f in fields:
            for row in doc.get(f) or []:
                if row.get("kind") == "imam":
                    continue
                n = row.get("name_ar") or row.get("name")
                if n and n not in seen:
                    seen.append(n)
        return seen[:18]
    return {
        "name": doc.get("display_ar"),
        "kunya": doc.get("kunyahs_ar") or [],
        "nisba": doc.get("nisbas_ar") or [],
        "imams": life.get("imams_ar") or [],
        "died": life.get("died"),
        "city": life.get("city_ar"),
        "entries": [{"book": e.get("book_title_ar"), "text": (e.get("text_ar") or "")[:220]}
                    for e in (doc.get("entries") or [])[:3]],
        "books_say_he_took_from": names(["narrated_from", "chain_from"]),
        "books_say_took_from_him": names(["narrated_to", "chain_to"]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--hadith", default="rewayaat_hadith")
    ap.add_argument("--narrators", default="rewayaat_narrators")
    ap.add_argument("--seed", type=int, default=20261222)
    ap.add_argument("--out", required=True)
    ap.add_argument("--book", help="sample one book only, by its `book` value")
    ap.add_argument("--scale", type=float, default=1.0, help="multiply every stratum's size")
    args = ap.parse_args()
    for name in SIZES:
        SIZES[name] = max(1, round(SIZES[name] * args.scale))

    docs, by_name = {}, defaultdict(set)
    for hit in scroll(args.es_host, args.narrators, {"size": 1000, "query": {"match_all": {}}}):
        d = hit["_source"]
        if d.get("moved_to"):
            continue
        docs[hit["_id"]] = d
        if d.get("kind") == "imam":
            continue
        for n in set(d.get("normalized_ar") or []) | {key(x) for x in d.get("names_ar") or []}:
            by_name[n].add(hit["_id"])

    pools = defaultdict(list)
    for hit in scroll(args.es_host, args.hadith, {"size": 500, "_source": ["arabic", "chain_people", "book"],
                                                  "query": {"bool": {"filter": [{"exists": {"field": "chain_people"}}]
                                                                     + ([{"term": {"book": args.book}}] if args.book else [])}}}):
        spans = sorted(hit["_source"]["chain_people"], key=lambda s: s["s"])
        for i, s in enumerate(spans):
            st = stratum(s)
            if st:
                pools[st].append((hit["_id"], i))
    rng = random.Random(args.seed)
    picked = []
    for name, size in SIZES.items():
        pool = pools[name]
        rng.shuffle(pool)
        # spares: some have no card (most unlinked names have no page at all)
        picked += [(name, hid, i) for hid, i in pool[:size * (20 if name == "none" else 2)]]

    narrations = {}
    ids = sorted({hid for _, hid, _ in picked})
    for k in range(0, len(ids), 200):
        got = post(args.es_host, f"/{args.hadith}/_mget", {"ids": ids[k:k + 200]})
        for d in got["docs"]:
            narrations[d["_id"]] = d["_source"]

    items, taken = [], defaultdict(int)
    for name, hid, i in picked:
        if taken[name] >= SIZES[name]:
            continue
        src = narrations[hid]
        spans = sorted(src["chain_people"], key=lambda s: s["s"])
        span, text = spans[i], src["arabic"]
        linked = span.get("p") or ""
        if name == "imam":
            folded = key(span["t"])
            pool = {i for k, men in IMAM_KUNYAS.items() if k in folded for i in men}
        else:
            pool = set(by_name.get(key(span["t"]), set()))
        pool |= {c["p"] for c in span.get("c") or [] if c.get("p")}
        if linked:
            pool.add(linked)
        pool = [p for p in pool if p in docs]
        if not pool:
            continue
        if len(pool) > CARDS:
            # the linked man, the resolver's candidates, then the best-documented of the rest
            keep = [p for p in pool if p == linked or p in {c["p"] for c in span.get("c") or []}]
            rest = sorted((p for p in pool if p not in keep),
                          key=lambda p: -len(docs[p].get("entries") or []))
            pool = (keep + rest)[:CARDS]
        rng.shuffle(pool)
        end = max(spans[-1]["e"], span["e"])
        start = max(0, span["s"] - 450)
        chain = (text[start:span["s"]] + "⟦" + text[span["s"]:span["e"]] + "⟧"
                 + text[span["e"]:min(len(text), end + 40, span["e"] + 300)])
        letters = "ABCDEF"
        item = {
            "id": f"{name[:3]}{taken[name] + 1:03d}",
            "book": src.get("book"),
            "compiler_died": COMPILER_DIED.get(src.get("book")),
            "chain": re.sub(r"\s+", " ", chain),
            "name_as_printed": text[span["s"]:span["e"]],
            "choices": {letters[j]: p for j, p in enumerate(pool)},
        }
        key_row = {"id": item["id"], "stratum": name, "narration": hid, "span": i,
                   "linked": linked, "linked_card": next((letters[j] for j, p in enumerate(pool) if p == linked), None),
                   "cards": {letters[j]: p for j, p in enumerate(pool)},
                   "resolver_outcome": span.get("o"), "name": span["t"], "fold": key(span["t"])}
        taken[name] += 1
        items.append((item, key_row))

    os.makedirs(os.path.join(args.out, "packets"), exist_ok=True)
    # Items sharing a name sit together so each man's card is printed once per packet; the
    # men are numbered per packet (M1, M2 …) and each item's letters point at them.
    rng.shuffle(items)
    items.sort(key=lambda x: x[1]["fold"])
    json.dump([k for _, k in items], open(os.path.join(args.out, "items.json"), "w"), ensure_ascii=False, indent=1)
    for n in range(0, len(items), PER_PACKET):
        chunk = [it for it, _ in items[n:n + PER_PACKET]]
        men = {}
        for it in chunk:
            for letter, pid in it["choices"].items():
                men.setdefault(pid, f"M{len(men) + 1}")
                it["choices"][letter] = men[pid]
        packet = {"men": {m: card(docs[pid]) for pid, m in men.items()}, "items": chunk}
        json.dump(packet, open(os.path.join(args.out, "packets", f"p{n // PER_PACKET + 1:02d}.json"), "w"),
                  ensure_ascii=False, indent=1)
    print({k: taken[k] for k in SIZES}, "items", len(items), "packets", (len(items) + PER_PACKET - 1) // PER_PACKET)


if __name__ == "__main__":
    main()
