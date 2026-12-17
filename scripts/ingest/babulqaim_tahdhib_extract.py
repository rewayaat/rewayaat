#!/usr/bin/env python3
"""Extract Bab Ul Qaim's English Tahdhib al-Ahkam (PDF) into one JSON record per narration.

The PDFs' Arabic text layer is unusable: the font maps glyphs to the wrong letters
(ب→ن, د→ذ, ح→ج ...) and the mapping is many-to-one, so it cannot be reversed. The
English layer is clean. So we take the English (and the [SOURCE] / [REFERENCES] /
[AL TUSI] blocks) from the PDF, and the Arabic, book and chapter from Thaqalayn's
API record of the same volume and number. Bab Ul Qaim's numbering is Thaqalayn's
(same translator, Haydar Ali Shaykh), and every pairing is checked: `align` is the
word-overlap between the PDF English and Thaqalayn's English for that number.

    python3 -c 'import pymupdf ...' volN.pdf -> text_mu/volN.txt  # page.get_text(), pages joined by \\f
    python3 babulqaim_tahdhib_extract.py --root /mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib

Writes ROOT/extracted/tahdhib_vN.jsonl and prints per-volume alignment stats.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

AR = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
BIDI = re.compile(r"[‎‏‪-‮⁦-⁩﻿]")
MARK = re.compile(r"^-*\s*HADITH\s*[.:]\s*(\d+)\s*$")
MARKS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u08D3-\u08FF\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF\u0300-\u036F]")
HEADER = re.compile(r"^(CHAPTER ON .*|THE BOOK OF .*|BOOK OF .*)$")
RANGE = re.compile(r"^֎\s*HADITH .*֍$")
WORD = re.compile(r"[a-z]+")


def is_arabic(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return bool(letters) and sum(bool(AR.match(c)) for c in letters) / len(letters) > 0.3


def clean_lines(text: str) -> list[str]:
    """Body lines of the volume, with page furniture removed."""
    out = []
    for page in text.split("\f"):
        for raw in page.split("\n"):
            line = BIDI.sub("", raw).strip()
            if not line or is_arabic(line):
                continue
            # Arabic diacritics and stray letters leak into English lines; drop them, and
            # undo the reversal they cause ("}[SOURCE] ... {a.s" -> "[SOURCE] ... {a.s}").
            line = re.sub(r"\s{2,}", " ", MARKS.sub("", line)).strip()
            if not line or not any(c.isalnum() for c in line):
                continue
            if line.startswith("}") and "{" in line:
                line = line[1:] + "}"
            line = line.lstrip("• ")
            if re.match(r"^[\[{\]]AL TUSI[\]\[}]", line):
                rest = line[9:].strip()
                out.append("[AL TUSI]")
                if rest:
                    out.append(rest)
                continue
            if "AL TUSI" in line and ("֎" in line or line.startswith("]")):
                out.append("[AL TUSI]")  # a chapter-range line that swallowed the label
                continue
            line = line.lstrip(")")
            if (line.isdigit() or HEADER.match(line) or "֎" in line or "֍" in line
                    or line.strip("﴾﴿ ") == "HADITH"
                    or (len(line.split()) >= 3 and not re.search(r"[a-z]", line) and not line.startswith("["))):
                continue  # page headers, chapter titles (also their wrapped all-caps tails)
            out.append(line)
    return out


VOCAB: set[str] = set()  # Thaqalayn's English words, to tell soft hyphens from real ones


def join(lines: list[str]) -> str:
    """Rejoin PDF-wrapped lines: a line ending mid-sentence continues the next.

    A line-end hyphen is kept ("she-/camel", "al-/Sadiq") unless the word it splits
    is one Thaqalayn's English writes whole ("transgres-/sion")."""
    paras: list[str] = []
    for ln in lines:
        if paras and not re.search(r"[.:!?\"”’'\)]$", paras[-1]):
            if paras[-1].endswith("-"):
                head = re.search(r"(\w+)-$", paras[-1])
                tail = re.match(r"(\w+)", ln)
                soft = head and tail and (head.group(1) + tail.group(1)).lower() in VOCAB
                paras[-1] = (paras[-1][:-1] if soft else paras[-1]) + ln
                continue
            paras[-1] = paras[-1] + " " + ln
        else:
            paras.append(ln)
    return "\n".join(paras)


def split_blocks(lines: list[str]):
    """Yield (number, body lines, [AL TUSI] lines that preceded it)."""
    cur_n, cur, tusi, pending_tusi, in_tusi = None, [], [], [], False
    for ln in lines:
        m = MARK.match(ln)
        if m:
            if cur_n is not None:
                yield cur_n, cur, tusi
            cur_n, cur, tusi, pending_tusi, in_tusi = int(m.group(1)), [], pending_tusi, [], False
            continue
        if cur_n is None and ln.startswith(("[SOURCE]", "[REFERENCES]")):
            pending_tusi, in_tusi = [], False  # the front matter's legend of the labels
            continue
        if ln.startswith("[AL TUSI]"):
            # A label straight after [SOURCE], before any English, is misplaced: the text
            # under it is this narration (vol 2 #775).
            if cur_n is not None and cur and all(x.startswith("[SOURCE]") or "{" in x for x in cur):
                continue
            in_tusi = True
            continue
        if in_tusi and ln.startswith("[REFERENCES]") and cur_n is not None:
            # al-Tusi's bridge to the next narration can sit before this one's references
            in_tusi = False
            cur.append(ln)
            continue
        if in_tusi:
            pending_tusi.append(ln)
        elif cur_n is not None:
            cur.append(ln)
    if cur_n is not None:
        yield cur_n, cur, tusi


def parse_block(body: list[str]) -> dict:
    source, english, refs, mode = [], [], [], "start"
    for ln in body:
        if re.match(r"^\W*CHAPTER ON\b", ln) and not re.search(r"[a-z]", ln):
            continue
        if ln.startswith("[SOURCE]"):
            mode = "source"
            ln = ln[len("[SOURCE]"):].strip()
            if ln:
                source.append(ln)
            continue
        if ln.startswith("[REFERENCES]"):
            mode = "refs"
            refs.append(ln[len("[REFERENCES]"):].strip())
            continue
        # a [SOURCE] line wraps only mid-name: the line before it has not closed its honorific
        if (mode == "source" and not english and source and not source[-1].endswith(("}", ")"))
                and len(source) < 3 and not re.search(r"\b(narrated|from|said|statement)\b", ln, re.I)):
            source.append(ln)
            continue
        if mode == "refs":
            # references wrap onto a few lines of "• Book, V.n p.n"; anything else ends them
            if re.search(r"(V(ol)?\.\s*\d+|p\.\s*\d+|•)", ln) and len(ln) < 200 and not re.search(r"\b(said|narrated)\b", ln, re.I):
                refs.append(ln)
                continue
            mode = "after"
        english.append(ln)
    ref_text = " ".join(refs)
    return {
        "source_en": " ".join(source).strip(),
        "english": join(english).strip(),
        "references": [r.strip() for r in ref_text.split("•") if r.strip()],
    }


def words(s: str) -> set[str]:
    return set(WORD.findall((s or "").lower()))


def overlap(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / min(len(wa), len(wb))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--volumes", default="1,2,3,4,5")
    ap.add_argument("--text-dir", default="text_mu", help="per-volume text under ROOT (PyMuPDF keeps hyphens; pdftotext drops them)")
    args = ap.parse_args()
    out_dir = args.root / "extracted"
    out_dir.mkdir(exist_ok=True)
    for v in map(int, args.volumes.split(",")):
        thaq = {int(x["id"]): x for x in json.load(open(args.root / "thaqalayn" / f"v{v}.json"))}
        VOCAB.clear()
        VOCAB.update(w for x in thaq.values() for w in WORD.findall((x.get("englishText") or "").lower()))
        blocks = list(split_blocks(clean_lines(open(args.root / args.text_dir / f"vol{v}.txt").read())))
        # Printed numbers slip (a number printed twice, a marker lost, a run one behind
        # Thaqalayn's), so number each block by its text: the best-matching Thaqalayn
        # narration among the next few, falling back to the printed number.
        recs, prev = [], 0
        for n, body, tusi in blocks:
            r = parse_block(body)
            r["printed_number"] = n
            cands = sorted(set(range(prev + 1, prev + 6)) | {n})
            scored = [(overlap(r["english"], thaq[k]["englishText"]), k) for k in cands if k in thaq]
            best = max(scored, default=(0.0, n))
            here = overlap(r["english"], thaq.get(n, {}).get("englishText", ""))
            if best[0] >= 0.8 and best[0] > here + 0.05:
                n = best[1]
            r["number"], r["tusi_preface_en"] = n, join(tusi).strip()
            recs.append(r)
            prev = max(prev, n)
        seen, rows = set(), []
        for r in recs:
            t = thaq.get(r["number"])
            r["align"] = round(overlap(r["english"], t["englishText"]), 3) if t else 0.0
            r["dup"] = r["number"] in seen
            seen.add(r["number"])
            if t:
                r.update(arabic=t["arabicText"], part=t["category"], chapter=t["chapter"],
                         thaqalayn_english=t["englishText"], thaqalayn_url=t.get("URL"),
                         gradings={k: t[k] for k in ("majlisiGrading", "behbudiGrading", "mohseniGrading") if t.get(k)})
            r["volume"] = v
            rows.append(r)
        missing = sorted(set(thaq) - seen)
        with open(out_dir / f"tahdhib_v{v}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        low = [r["number"] for r in rows if r["align"] < 0.6]
        print(f"vol {v}: pdf {len(rows)} thaqalayn {len(thaq)} missing {len(missing)} {missing[:15]} "
              f"dups {sum(r['dup'] for r in rows)} align<0.6 {len(low)} {low[:15]} "
              f"tusi-prefaces {sum(bool(r['tusi_preface_en']) for r in rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
