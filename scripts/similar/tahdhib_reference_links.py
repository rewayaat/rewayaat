#!/usr/bin/env python3
"""Check Bab Ul Qaim's [REFERENCES] for Tahdhib against our similar-hadith links.

The edition lists, under each narration, where else it is found. Where that is a book
on the site, a reader is better served by a link to the narration than by a citation,
so the citations are not shown (babulqaim_tahdhib_notes.py) and this checks the links.

For every Tahdhib narration and every book on the site that its references name:

- caught: its llm_similar already links into that book;
- otherwise the best textual match in that book is found (BM25 on the Arabic text
  without its chain, then scored by shared word 3-grams) and the pair is looked up in
  the similar-hadith judge's cache, to say why it was missed: never a candidate, or
  judged and turned down.

    python3 scripts/similar/tahdhib_reference_links.py analyse --out <dir>
    python3 scripts/similar/tahdhib_reference_links.py add --out <dir> --index ... [--es-host ...]

`add` writes links for the matches in <dir>/accepted.jsonl both ways, as match_type
"wording", leaving every existing link in place.
"""
import argparse
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))
from tahdhib_refs import AR, key, parse  # noqa: E402

ROOT = Path("/mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib")
BOOKS = {  # Arabic name in the references -> book on the site
    "الكافي": "Al-Kāfi", "من لا يحضره الفقيه": "Man Lā Yaḥḍuruh al-Faqīh",
    "ثواب الأعمال وعقاب الأعمال": "Thawāb al-Aʿmāl wa ʿiqāb al-Aʿmāl", "الخصال": "Al-Khiṣāl",
    "الأمالي للصدوق": "Al-Amālī", "معاني الأخبار": "Maʿānī al-ʾAkhbār",
    "عيون أخبار الرضا": "ʿUyūn akhbār al-Riḍā", "التوحيد": "Al-Tawḥīd",
    "كامل الزيارات": "Kāmil al-Ziyārāt", "صفات الشيعة": "Ṣifāt al-Shīʿa",
    "فضائل الشيعة": "Faḍaʾil al-Shīʿa", "كتاب الزهد": "Kitāb al-Zuhd", "كتاب المؤمن": "Kitāb al-Muʾmin",
    "نهج البلاغة": "Nahj al-Balāgha", "كتاب الغيبة": "Kitāb al-Ghayba",
}
MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")


def norm(t):
    t = MARKS.sub("", t or "")
    t = re.sub("[إأآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه").replace("ی", "ي").replace("ک", "ك")
    return re.sub(r"[^\u0621-\u064a]+", " ", t).split()


def grams(words, n=3):
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def score(tahdhib, other):
    """(share of the Tahdhib text's word 3-grams found in the other narration, how many).

    Measured against the other narration's full Arabic: its stored matn is sometimes only
    the Imam's answer («لا بأس به»), which would match half the book."""
    gt, go = grams(norm(tahdhib)), grams(norm(other))
    if not gt or not go:
        return 0.0, 0
    shared = len(gt & go)
    return shared / len(gt), shared


def es(host, path, body=None):
    req = urllib.request.Request(host + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"},
                                 method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def matn(src):
    return src.get("semantic_matn_source") or src.get("arabic") or ""


def analyse(a):
    host, index = a.es_host, a.index[0]
    cache = json.load(open(ROOT / "similar/pairs_cache.json"))
    rows, stats = [], Counter()
    for v in range(1, 6):
        for line in open(ROOT / f"extracted/tahdhib_v{v}.jsonl"):
            r = json.loads(line)
            cited = {}
            for ref in r.get("references") or []:
                title, vol, _ = parse(ref)
                book = BOOKS.get(AR.get(key(title), ""))
                if book:
                    cited.setdefault(book, vol)
            if not cited:
                continue
            hid = f"Tahdhib-al-Ahkam-Volume-{v}-Tusi:{r['number']}"
            src = es(host, f"/{index}/_doc/{hid}?_source=arabic,semantic_matn_source,llm_similar")["_source"]
            linked_ids = [x["id"] for x in src.get("llm_similar") or []]
            for book, vol in cited.items():
                stats["cited"] += 1
                caught = [i for i in linked_ids if _book_of(i, host, index) == book]
                if caught:
                    stats["caught"] += 1
                    continue
                q = {"size": 10, "_source": ["arabic", "semantic_matn_source", "volume", "book"],
                     "query": {"bool": {"filter": [{"term": {"book": book}}],
                                        "must": [{"match": {"arabic": " ".join(norm(matn(src))[:120])}}]}}}
                hits = es(host, f"/{index}/_search", q)["hits"]["hits"]
                best = max(((score(matn(src), h["_source"].get("arabic", "")), h["_id"], h["_source"].get("volume"))
                            for h in hits), default=((0.0, 0), None, None))
                pk = "||".join(sorted([hid, best[1]])) if best[1] else None
                judged = cache.get(pk) if pk else None
                rows.append({"tahdhib": hid, "book": book, "ref_volume": vol, "match": best[1],
                             "match_volume": best[2], "score": round(best[0][0], 3), "shared": best[0][1],
                             "judged": judged.get("verdict") if judged else None,
                             "judge_reason": (judged or {}).get("reason", "")[:300]})
                stats["missed"] += 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "missed.jsonl", "w") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(dict(stats))
    bands = Counter(("strong" if x["score"] >= .6 and x["shared"] >= 5 else "weak", x["judged"]) for x in rows)
    for k, n in sorted(bands.items(), key=str):
        print(k, n)


_BOOK = {}


def _book_of(i, host, index):
    if i not in _BOOK:
        _BOOK[i] = es(host, f"/{index}/_doc/{i}?_source=book")["_source"]["book"]
    return _BOOK[i]


def add(a):
    rows = [json.loads(l) for l in open(Path(a.out) / "accepted.jsonl")]
    links = {}
    for r in rows:
        reason = r.get("reason") or ("Bab Ul Qaim's edition of Tahdhib al-Ahkam cites this narration as a "
                                     "parallel, and the Arabic texts match.")
        links.setdefault(r["tahdhib"], []).append({"id": r["match"], "match_type": "wording", "reason": reason})
        links.setdefault(r["match"], []).append({"id": r["tahdhib"], "match_type": "wording", "reason": reason})
    for index in a.index:
        lines, added = [], 0
        for hid, new in links.items():
            cur = es(a.es_host, f"/{index}/_doc/{hid}?_source=llm_similar")["_source"].get("llm_similar") or []
            have = {x["id"] for x in cur}
            extra = [x for x in new if x["id"] not in have]
            if not extra:
                continue
            added += len(extra)
            lines.append(json.dumps({"update": {"_index": index, "_id": hid}}) + "\n"
                         + json.dumps({"doc": {"llm_similar": cur + extra}}, ensure_ascii=False) + "\n")
        for i in range(0, len(lines), 400):
            req = urllib.request.Request(a.es_host + "/_bulk", data="".join(lines[i:i + 400]).encode(),
                                         headers={"Content-Type": "application/x-ndjson"}, method="POST")
            with urllib.request.urlopen(req, timeout=300) as resp:
                if json.load(resp)["errors"]:
                    sys.exit(f"bulk errors in {index}")
        req = urllib.request.Request(a.es_host + f"/{index}/_refresh", method="POST")
        urllib.request.urlopen(req, timeout=300).read()
        print(index, "links added", added, "docs", len(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["analyse", "add"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", action="append", default=None)
    a = ap.parse_args()
    a.index = a.index or ["rewayaat_hadith_tahdhib_20261217"]
    (analyse if a.mode == "analyse" else add)(a)


if __name__ == "__main__":
    main()
