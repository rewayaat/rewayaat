#!/usr/bin/env python3
"""
(notes: superseded by babulqaim_tahdhib_notes.py, which writes notes and notes_ar as HTML.)
Turn the extracted Bab Ul Qaim Tahdhib records into hadith-index documents.

    python3 babulqaim_tahdhib_build_docs.py --root /mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib --date 2026-12-17

Writes ROOT/es/tahdhib_docs.jsonl ({"_id": ..., **source}) and ROOT/es/tahdhib_bulk.ndjson
(index actions, for `curl -XPOST $ES/<index>/_bulk --data-binary @...`). Ids follow the
Thaqalayn-imported books: <bookId>:<number>. Enrichment (chain links, topic tags, similar
narrations, verse links) is added by the existing pipelines afterwards.

The publisher's text is kept as supplied. The one change is formatting: the honorifics
they set in braces ({a.s}) are shown in parentheses, as in the rest of the corpus, which
the licence allows ("reasonable technical formatting").
"""
import argparse
import json
import re
from pathlib import Path

from babulqaim_tahdhib_clean_english import clean

BOOK, BOOK_AR = "Tahdhīb al-Aḥkām", "تهذيب الأحكام"
SOURCE, SOURCE_AR = "Shaykh Muḥammad b. al-Ḥasan al-Ṭūsī", "الشيخ محمد بن الحسن الطوسي"
PUBLISHER = "Bab Ul Qaim Publications"
EDITION = "English translation by Haydar Ali Shaykh ibn Muhammad, Bab Ul Qaim Publications, 1st edition (2025)"
PUBLISHER_AR = "منشورات باب القائم"
EDITION_AR = "ترجمة إنجليزية لحيدر علي شيخ بن محمد، منشورات باب القائم، الطبعة الأولى (٢٠٢٥)"
PART_AR = {
    "Book of Purification": "كتاب الطهارة",
    "Book of Salat": "كتاب الصلاة",
    "Book of Salat - Part Two": "كتاب الصلاة، الجزء الثاني",
    "Book of Zakat": "كتاب الزكاة",
    "Book of Fasting": "كتاب الصيام",
    "The Book of Hajj": "كتاب الحج",
}
GRADERS = {"majlisiGrading": "Allamah Majlisi", "behbudiGrading": "Ayatullah Behbudi", "mohseniGrading": "Ayatullah Mohseni"}
HONORIFIC = re.compile(r"\{\s*(a\.s|asws|saws|SWT|AZJ|s\.a|r\.a|ajf|atfs)\s*\}", re.I)


def fmt(s: str) -> str:
    return HONORIFIC.sub(lambda m: f"({m.group(1)})", s or "").strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--date", required=True, help="import date for history, YYYY-MM-DD")
    a = ap.parse_args()
    out = a.root / "es"
    out.mkdir(exist_ok=True)
    n = 0
    with open(out / "tahdhib_docs.jsonl", "w") as docs, open(out / "tahdhib_bulk.ndjson", "w") as bulk:
        for v in range(1, 6):
            thaq = {int(x["id"]): x for x in json.load(open(a.root / "thaqalayn" / f"v{v}.json"))}
            for line in open(a.root / "extracted" / f"tahdhib_v{v}.jsonl"):
                r = json.loads(line)
                t = thaq[r["number"]]
                book_id = t["bookId"]
                notes = []
                if r["tusi_preface_en"]:
                    notes.append("Al-Shaykh al-Ṭūsī, before this narration: " + fmt(r["tusi_preface_en"]))
                if r["references"]:
                    notes.append("Also found in: " + "; ".join(r["references"]))
                doc = {
                    "book": BOOK, "book_ar": BOOK_AR,
                    "source": SOURCE, "source_ar": SOURCE_AR,
                    "publisher": PUBLISHER, "publisher_ar": PUBLISHER_AR, "edition": EDITION,
                    "edition_ar": EDITION_AR,
                    "volume": str(v), "number": str(r["number"]),
                    "part": t["category"], "part_ar": PART_AR.get(t["category"]),
                    "chapter": t["chapter"],
                    "section": str(t.get("chapterInCategoryId") or ""),
                    "arabic": t["arabicText"],
                    "english": fmt(clean(r["english"])[0]),
                    "notes": "\n\n".join(notes) or None,
                    "gradings": [{"grader": g, "grading": t[k]} for k, g in GRADERS.items() if t.get(k)],
                    "related": [{"title": "Thaqalayn Source", "url": t["URL"]}] if t.get("URL") else [],
                    "tags": ["source:babulqaim", f"bookId:{book_id}", f"category:{t['category']}"],
                    "history": [
                        f"Imported {a.date} from Bab Ul Qaim Publications' English edition (PDF, volume {v}, hadith {r['printed_number']}).",
                        f"Arabic text from the Thaqalayn API, {book_id} id={r['number']}.",
                    ],
                }
                doc = {k: v_ for k, v_ in doc.items() if v_ not in (None, "", [], {})}
                _id = f"{book_id}:{r['number']}"
                docs.write(json.dumps({"_id": _id, **doc}, ensure_ascii=False) + "\n")
                bulk.write(json.dumps({"index": {"_id": _id}}) + "\n" + json.dumps(doc, ensure_ascii=False) + "\n")
                n += 1
    print(n, "documents ->", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
