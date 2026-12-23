#!/usr/bin/env python3
"""Tahdhīb's notes, in English and Arabic, as the HTML the notes box renders.

A note holds two things, each a paragraph:
* al-Ṭūsī's own remark printed before the narration: the English is Bab Ul Qaim's; the
  Arabic is the printed text (OpenITI), found by tahdhib_tusi_arabic.py and kept only where a
  reader confirmed it is the original of that English (remark_check verdicts);
* Bab Ul Qaim's list of other books carrying the narration, without Tahdhīb itself.

notes_ar carries the remark only when its Arabic was confirmed; the Arabic site shows nothing
rather than an English remark. Partial update of notes and notes_ar only.

    python3 scripts/ingest/babulqaim_tahdhib_notes.py --root /mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib \
        --es-host http://localhost:9202 --index tahdhib_staging_20261217 [--index ...] [--dry-run]
"""
import argparse, glob, html, json, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tahdhib_refs import arabic, is_tahdhib  # noqa: E402
from babulqaim_tahdhib_build_docs import fmt  # noqa: E402
from babulqaim_tahdhib_clean_english import clean  # noqa: E402

BOOK_ID = "Tahdhib-al-Ahkam-Volume-{v}-Tusi:{n}"
# The translator's footnotes (five, in volume 1) were printed at the page foot and came out of
# the PDF as the narration's last line, with their marker glued to a word ("al-qar1").
FOOTNOTE = re.compile(r"\n(\d{1,2})\s+([A-Z‘“\"'].*)$", re.S)


def split_footnote(english):
    """(english without the footnote or its marker, the footnote) - or (english, None)."""
    m = FOOTNOTE.search(english or "")
    if not m:
        return english, None
    body = english[:m.start()]
    body = re.sub(r"(?<=[^\s\d])" + m.group(1) + r"\b", "", body, count=1)
    return body, m.group(2).strip()


# The printed text (OpenITI) wraps some verses in links to another site; escaped, the tags showed
# up as text in the note.
TAG = re.compile(r"</?[a-zA-Z][^>]*>")


# The modern editor's footnote at the foot of vol. 1 p. 71, which the digital text runs into
# al-Ṭūsī's words (1:189). Bab Ul Qaim's translation, made from the printed page, leaves it out.
EDITOR = re.compile(r"\s*ولم يرو البيت منصوبا الا سيبويه.*?وانها لهم دون غيرهم(?=\.)", re.S)


def untag(text):
    return re.sub(r"[ \t]{2,}", " ", EDITOR.sub("", TAG.sub("", text))).strip()


def para(text):
    return "<br>".join(html.escape(line.strip()) for line in text.strip().splitlines() if line.strip())


def verified_arabic(root):
    found = json.load(open(root / "openiti" / "tusi_remarks.json"))
    out = {}
    for path in sorted(glob.glob(str(root / "openiti" / "remark_check" / "out" / "*.jsonl"))):
        for line in open(path):
            row = json.loads(line)
            item = found.get(row["key"], {})
            if row.get("verdict") == "match":
                out[row["key"]] = item.get("ar")
            elif row.get("verdict") == "partial" and row.get("ar_exact") and row["ar_exact"] in (item.get("ar") or ""):
                out[row["key"]] = row["ar_exact"]
    return {k: v.strip(" .،") for k, v in out.items() if v}


def notes_for(r, remark_ar):
    en, ar = [], []
    _, footnote = split_footnote(r.get("english"))
    if footnote:
        en.append(f"<p><strong>Translator's note:</strong> {para(fmt(footnote))}</p>")
    if r.get("tusi_preface_en"):
        en.append(f"<p><strong>Al-Shaykh al-Ṭūsī</strong>, before this narration: {para(fmt(r['tusi_preface_en']))}</p>")
        if remark_ar:
            ar.append(f"<p><strong>من كلام الشيخ الطوسي</strong> قبل هذه الرواية: {html.escape(untag(remark_ar))}</p>")
    # The edition's [REFERENCES] (parallels in other books) are not shown: where the
    # parallel is in a book on the site it is a similar-hadith link instead
    # (scripts/similar/tahdhib_reference_links.py), which a reader can follow.
    return "".join(en) or None, "".join(ar) or None


def call(url, body=None, nd=False):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    req = urllib.request.Request(url, data, {"Content-Type": "application/x-ndjson" if nd else "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=300))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--es-host", required=True)
    ap.add_argument("--index", action="append", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    ar_remarks = verified_arabic(a.root)
    rows = [json.loads(l) for v in range(1, 6) for l in open(a.root / "extracted" / f"tahdhib_v{v}.jsonl")]
    lines, stats = [], {"notes": 0, "notes_ar": 0, "remark_en": 0, "remark_ar": 0}
    for r in rows:
        notes, notes_ar = notes_for(r, ar_remarks.get(f"{r['volume']}:{r['number']}"))
        stats["notes"] += bool(notes); stats["notes_ar"] += bool(notes_ar)
        stats["remark_en"] += bool(r.get("tusi_preface_en"))
        stats["remark_ar"] += bool(notes_ar and "الشيخ الطوسي" in notes_ar)
        doc = {"notes": notes, "notes_ar": notes_ar}
        body, footnote = split_footnote(r.get("english"))
        if footnote:
            doc["english"] = fmt(clean(body)[0])
            stats["footnotes"] = stats.get("footnotes", 0) + 1
        lines.append((BOOK_ID.format(v=r["volume"], n=r["number"]), doc))
    print(stats)
    if a.dry_run:
        print(json.dumps(lines[196], ensure_ascii=False)[:1200])
        return
    for index in a.index:
        for i in range(0, len(lines), 500):
            body = []
            for hid, doc in lines[i:i + 500]:
                body += [json.dumps({"update": {"_index": index, "_id": hid}}), json.dumps({"doc": doc}, ensure_ascii=False)]
            r = call(f"{a.es_host}/_bulk", ("\n".join(body) + "\n").encode(), nd=True)
            assert not r["errors"], str([x for x in r["items"] if x["update"].get("error")][:2])[:500]
        call(f"{a.es_host}/{index}/_refresh", b"")
        print(index, "written")


if __name__ == "__main__":
    main()
