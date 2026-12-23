#!/usr/bin/env python3
"""Match each al-Faqīh narration's opening source to al-Ṣadūq's mashyakha entry.

Al-Ṣadūq starts a narration at the man whose book he took it from: «روى زرارة عن أبي
جعفر»، «و سأل الحلبي أبا عبد الله»، «و في رواية سماعة». His route to that man is in
the mashyakha (scripts/narrators/mashyakha_extract.py). A narration with no man before
the Imam («قال الصادق»، «و روي») is mursal: no route applies, and none is supplied.

Names in the narration are often shorter than the mashyakha's heading («الحلبي» for
«عبيد الله بن علي الحلبي»), so each entry is keyed by its full name, its first two and
three words, and a short form the book itself uses when only one entry carries it.
A key two entries share is ambiguous and left unmatched: a wrong route is worse than none.

    python3 scripts/narrators/mashyakha_match.py --mashyakha <json> --out <jsonl> [--es-host --index]
"""
import argparse
import collections
import json
import re
import urllib.request

BOOK = "Man Lā Yaḥḍuruh al-Faqīh"
MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
HONOUR = re.compile(r"\b(?:رضي الله عنه|رحمه الله|عليه السلام|عليهما السلام|عليهم السلام|صلى الله عليه و ?اله)\b")
# words that open a narration before the source's name
LEAD = re.compile(r"^(?:\d+\s+)?(?:و\s*)?(?:قد\s+)?(?:روي\s+عن|روي|روى|في\s+روايه|في\s+خبر|في\s+حديث|ساله|سال|"
                  r"كتب|قال|ذكر|حدث|اخبر|سمع)?\s*")
# openings with no man before the Imam: mursal
MURSAL = re.compile(r"^(?:سيل|سئل|كان|قضي|نهي|امر|جاء|اتي|ان |انه|بلغ|يروي|روي|قيل|اوصي|خرج|دخل|لما|اذا|من |لا )")
IMAMS = ("ابا عبد الله", "ابي عبد الله", "ابا جعفر", "ابي جعفر", "ابا الحسن", "ابي الحسن", "الصادق", "الباقر", "الرضا",
         "النبي", "رسول الله", "امير المومنين", "علي بن الحسين", "ابا ابراهيم", "ابي ابراهيم", "العبد الصالح",
         "الكاظم", "ابو عبد الله", "ابو جعفر", "ابو الحسن", "الحسن بن علي", "علي عليه", "عليا", "علي ",
         "الصادق", "ابا محمد", "ابي محمد", "الفقيه", "الماضي", "الرجل", "صاحب")
# short forms the book uses, each for exactly one mashyakha man (checked against the table on load)
# Only forms the book itself uses for one man. Bare «الحلبي» in al-Faqīh is ʿUbayd Allāh (al-Khoei, Muʿjam, on
# al-Ṣadūq's route to al-Ḥalabī); anything less settled is left to the narrator ids.
SHORT = {"الحلبي": "عبيد الله بن علي الحلبي", "السكوني": "اسماعيل بن مسلم السكوني الكوفي", "سماعه": "سماعه بن مهران",
         "زراره": "زراره بن اعين", "ابن محبوب": "الحسن بن محبوب"}


def norm(text):
    text = MARKS.sub("", text or "")
    text = re.sub("[إأآٱ]", "ا", text).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    text = HONOUR.sub(" ", text)
    return " ".join(re.sub(r"[^\u0621-\u064a0-9 ]+", " ", text).split())


QUALIFIER = re.compile(r"\s+(?:في|من)\s+.*$")          # «حريز بن عبد الله في الزكاة»: a route for one of his books


def person(name):
    return QUALIFIER.sub("", norm(name))


def keys(name):
    w = person(name).split()
    out = {" ".join(w)}
    if len(w) >= 4 and w[1] == "بن" and not w[-1].startswith("ابن"):
        out.add(w[0] + " " + w[-1])                      # «عمار الساباطي» for «عمار بن موسى الساباطي»
    if len(w) == 3 and w[1] == "بن":
        out.add("ابن " + w[2])                           # «ابن مسكان» for «عبد الله بن مسكان»
    if len(w) >= 2 and w[0] not in ("ابي", "ابو", "ابا", "ابن", "بن", "عبد", "محمد", "احمد", "علي", "الحسن", "الحسين"):
        out.add(w[0])                                    # «حريز»؛ shared first names fall out as ambiguous
    if len(w) >= 3 and w[1] == "بن":
        out.add(" ".join(w[:3]))
        if len(w) >= 5 and w[3] == "بن":
            out.add(" ".join(w[:5]))
    if w and w[0] in ("ابي", "ابو", "ابا") and len(w) >= 2:          # kunya: ابي بصير / أبو بصير
        out |= {"ابي " + w[1], "ابو " + w[1], "ابا " + w[1]}
    return {k for k in out if len(k.split()) >= 2 or len(k) >= 3}


def index(entries):
    by_key = collections.defaultdict(set)
    for e in entries:
        if not e["source"] or not e["routes"] or len(norm(e["source"]).split()) > 9:
            continue                                     # topic entries («جاء نفر من اليهود …») are matched by text later
        for k in keys(e["source"]):
            by_key[k].add(person(e["source"]))
    for short, full in SHORT.items():
        hits = by_key.get(full) or set()
        if len(hits) == 1:
            by_key[short] = set(hits)
    return by_key


def opening(arabic):
    """The narration's opening words, after the verb that introduces its source."""
    t = norm(arabic)
    t = re.sub(r"^\d+\s+", "", t)
    return LEAD.sub("", t, count=1)


def match(arabic, by_key):
    lead = opening(arabic)
    if not lead or lead.startswith(IMAMS) or MURSAL.match(lead):
        return "mursal", None, lead[:60]
    words = lead.split()
    for n in range(min(7, len(words)), 0, -1):          # longest name first
        k = " ".join(words[:n])
        if k in by_key:
            hit = by_key[k]
            if n < len(words) - 1 and words[n] == "بن" and len(hit) == 1 and k != next(iter(hit)):
                # the narration's name goes on («المفضل بن صالح»): a short key may not stand for another father's son
                full = next(iter(hit)).split()
                if full[:n + 2] != words[:n + 2]:
                    return "unmatched", None, " ".join(words[:4])
            return ("matched", next(iter(hit)), k) if len(hit) == 1 else ("ambiguous", sorted(hit), k)
    return "unmatched", None, " ".join(words[:4])


def fetch(host, index_name):
    body = {"size": 7000, "_source": ["arabic", "volume", "number"], "query": {"term": {"book": BOOK}}}
    r = urllib.request.Request(f"{host}/{index_name}/_search", data=json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    return [(h["_id"], h["_source"]) for h in json.load(urllib.request.urlopen(r, timeout=300))["hits"]["hits"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mashyakha", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", default="rewayaat_hadith_tahdhib_20261217")
    a = ap.parse_args()
    entries = json.load(open(a.mashyakha, encoding="utf-8"))
    by_key = index(entries)
    counts, unmatched, per_entry = collections.Counter(), collections.Counter(), collections.Counter()
    with open(a.out, "w", encoding="utf-8") as out:
        for _id, src in fetch(a.es_host, a.index):
            if norm(src["arabic"]).lstrip("0123456789 ").startswith(("و ما كان فيه", "وما كان فيه", "كل ما كان")):
                kind, hit, key = "mashyakha_text", None, ""
            else:
                kind, hit, key = match(src["arabic"], by_key)
            counts[kind] += 1
            if kind == "unmatched":
                unmatched[key] += 1
            if kind == "matched":
                per_entry[hit] += 1
            ns = [e["n"] for e in entries if e["source"] and e["routes"] and person(e["source"]) == hit] if kind == "matched" else []
            out.write(json.dumps({"id": _id, "kind": kind, "person": hit, "entries": ns, "key": key},
                                 ensure_ascii=False) + "\n")
    print(dict(counts))
    print("men used:", len(per_entry), "of", len({person(e["source"]) for e in entries if e["source"] and e["routes"]}))
    amb = collections.Counter()
    for l in open(a.out, encoding="utf-8"):
        r = json.loads(l)
        if r["kind"] == "ambiguous":
            amb[r["key"]] += 1
    print("ambiguous keys:", amb.most_common(15))
    print("top unmatched openings:", unmatched.most_common(30))


if __name__ == "__main__":
    main()
