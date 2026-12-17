#!/usr/bin/env python3
"""Collect the Sonnet review outputs of one or more books into the report page's data file.

    python3 build_report.py --out /mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib/review/report \
        --book tahdhib=/mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib \
        --book faqih=/mnt/share/rewayaat-backup/faqih-review

Each ROOT holds review/inputs + review/outputs. Writes OUT/findings.json and copies
report_page.html beside it as index.html. Every quoted span is checked against the input;
a finding whose quote is not verbatim is kept but marked unverified.
"""
import argparse, json, re, shutil
from pathlib import Path

MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")


def bare(text):
    """Letters only: reviewers retype the vowel marks in another order, which is not a misquote."""
    return " ".join(MARKS.sub("", text).split())

BOOKS = {
    "tahdhib": {"name": "Tahdhīb al-Aḥkām", "translation": "Haydar Ali Shaykh, Bab Ul Qaim Publications, 1st edition 2025",
                "short": "the Bab Ul Qaim Tahdhīb",
                "note": "The corrections are proposals for the publisher. Under their licence, substantive changes are agreed with them, so nothing here has been applied to the site."},
    "faqih": {"name": "Man Lā Yaḥḍuruh al-Faqīh", "translation": "from Thaqalayn",
              "short": "the Thaqalayn al-Faqīh",
              "note": "The English is Thaqalayn's. The corrections are proposals; nothing here has been applied to the site."},
}

ap = argparse.ArgumentParser()
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--book", action="append", required=True, help="KEY=ROOT, KEY one of " + ", ".join(BOOKS))
a = ap.parse_args()
a.out.mkdir(parents=True, exist_ok=True)


def tahdhib_urls(root):
    urls = {}
    for v in range(1, 6):
        path = root / "thaqalayn" / f"v{v}.json"
        if path.exists():
            for x in json.load(open(path)):
                urls[f"tahdhib-v{v}-{x['id']}"] = x.get("URL")
    return urls


findings, texts, books = [], {}, []
for spec in a.book:
    key, root = spec.split("=", 1)
    root = Path(root)
    rev = root / "review"
    urls = tahdhib_urls(root) if key == "tahdhib" else {}
    reviewed, total, batches, by_vol = 0, 0, [], {}
    for inp_path in sorted((rev / "inputs").glob("batch_*.jsonl")):
        inp = {r["uid"]: r for r in map(json.loads, open(inp_path))}
        total += len(inp)
        b = inp_path.stem.split("_")[1]
        out_path = rev / "outputs" / f"batch_{b}.json"
        if not out_path.exists():
            continue
        out = json.load(open(out_path))
        covered = {o["uid"] for o in out} & set(inp)
        reviewed += len(covered)
        for u in covered:
            by_vol[inp[u]["volume"]] = by_vol.get(inp[u]["volume"], 0) + 1
        batches.append(b)
        for o in out:
            src = inp.get(o["uid"])
            if not src:
                continue
            for e in o.get("errors", []):
                en, ar = e.get("english", ""), e.get("arabic", "")
                ok = ((not en or " ".join(en.split()) in " ".join((src["english"] + " " + src.get("source_line", "")).split()))
                      and (not ar or bare(ar) in bare(src["arabic"])))
                findings.append({
                    "bk": key, "uid": o["uid"], "v": src["volume"], "n": src["number"], "ch": src["chapter"],
                    "sev": e.get("severity"), "type": e.get("type"), "ar": ar, "en": en,
                    "fix": e.get("suggested", ""), "why": e.get("why", ""), "ok": ok,
                })
                texts[o["uid"]] = {"ar": src["arabic"], "en": src["english"], "src": src.get("source_line", ""),
                                   "url": src.get("url") or urls.get(o["uid"])}
    books.append({"key": key, **BOOKS[key], "reviewed": reviewed, "total": total, "byVol": by_vol, "batches": len(batches)})
    by = {}
    for f in findings:
        if f["bk"] == key:
            by[f["sev"]] = by.get(f["sev"], 0) + 1
    print(f"{key}: {reviewed}/{total} reviewed in {len(batches)} batches; {by}; "
          f"unverified quotes {sum(not f['ok'] for f in findings if f['bk'] == key)}")

data = {"books": books, "findings": findings, "texts": texts}
json.dump(data, open(a.out / "findings.json", "w"), ensure_ascii=False, separators=(",", ":"))
shutil.copy(Path(__file__).with_name("report_page.html"), a.out / "index.html")
