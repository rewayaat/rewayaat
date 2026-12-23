#!/usr/bin/env python3
"""Cut whole tafsir passages into the part each verse they cover is about.

Input: the whole-passage file built by scripts/ingest/build_tafsir_passages.py, one passage per
line with its true verse range (verse_keys) and, where the Arabic quotes each verse in turn,
verse_starts {"ayah": offset}. Output: one record per passage and verse, in the shape
build_insights_index.py reads as --tafsir (commentary_text, verse_keys=[that verse]).

How the part for a verse is found, in order:
  1. A passage on one verse: the whole of it.
  2. verse_starts: from where the passage quotes the verse to where it quotes the next one.
  3. Where the passage, past the verses it quotes together at its top, first quotes the
     verse's words (three in a row, in Arabic) or repeats the start of its own numbered
     translation of it, or names it ("(2:255)", "verse 255"; a bare "(255)" is too often a
     footnote number): from that paragraph to the
     paragraph where another verse of the range starts.
  4. Otherwise the passage's opening, marked cut="opening" so snippets.anchored() still asks
     whether it names or quotes the verse, as it did for the old split pieces.
A cut shorter than MIN_CUT widens to the rest of the passage: the commentary on a group of
verses often follows the verses all quoted together (al-Mizan), so the verse line alone is
not an explanation.

Every cut is capped at MAX_CHARS, ending at a paragraph or sentence; the source_url carries
the rest.
"""

import argparse
import json
import re
from collections import Counter
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quoted_verses as Q  # noqa: E402

MIN_CUT = 400
MAX_CHARS = 6000


def ref_pattern(surah, ayah):
    return re.compile(
        rf"\(\s*{surah}\s*:\s*{ayah}\s*\)|\b{surah}\s*:\s*{ayah}\b"
        rf"|\b(?:verse|ayah|āyah|āyat|ayat|aya)\s+(?:no\.?\s*)?{ayah}\b",
        re.IGNORECASE)


def para_start(text, at):
    p = text.rfind("\n\n", 0, at)
    return 0 if p < 0 else p + 2


def cap(text):
    text = text.strip()
    if len(text) <= MAX_CHARS:
        return text, False
    head = text[:MAX_CHARS]
    cut = head.rfind("\n\n")
    if cut < MAX_CHARS // 2:
        m = list(re.finditer(r"[.!?؟。](?=\s)", head))
        cut = m[-1].end() if m and m[-1].end() > MAX_CHARS // 2 else head.rfind(" ")
    return head[:cut].rstrip() + " …", True


ENGLISH_NUMBERED = re.compile(r"(?:^|\s)(\d{1,3})\.\s*[“\"]([^”\"]{8,}?)[”\"]")
WORD = re.compile(r"[a-z]+")


def arabic_hits(text_tokens, verse_tokens):
    """Character offsets where the passage quotes a run of the verse's words: three words,
    or the whole verse when it is shorter."""
    v = [t[0] for t in verse_tokens]
    if not v:
        return []
    g = min(3, len(v))
    if g < 3 and sum(len(w) for w in v) < 6:
        return []                       # «فأمه هاوية» is long enough; two letters are not
    grams = {tuple(v[i:i + g]) for i in range(len(v) - g + 1)}
    w = [t[0] for t in text_tokens]
    return [text_tokens[i][1] for i in range(len(w) - g + 1) if tuple(w[i:i + g]) in grams]


def english_hits(text, translation):
    """Offsets where the passage repeats the start of its own translation of the verse."""
    words = WORD.findall(translation.lower())[:5]
    if len(words) < 3:
        return []
    pat = re.compile(r"\b" + r"\W+".join(map(re.escape, words)) + r"\b", re.IGNORECASE)
    return [m.start() for m in pat.finditer(text)]


def cuts(p, verses):
    """(verse_key, text, how) for each verse the passage covers."""
    text = p.get("text") or ""
    keys = p.get("verse_keys") or []
    if len(keys) <= 1:
        for k in keys:
            yield k, text, "single"
        return
    surah = p["surah_number"]
    ayahs = [int(k.split(":")[1]) for k in keys]
    starts = {int(a): int(o) for a, o in (p.get("verse_starts") or {}).items()}
    text_tokens = Q.tokens(text)
    hits = {a: arabic_hits(text_tokens, Q.tokens((verses.get(k) or {}).get("text_arabic") or ""))
            for k, a in zip(keys, ayahs)}
    # The header: the verses quoted together at the top, then (Enlightening Commentary) the
    # numbered translation. A verse's own part starts at its first quotation after that.
    header_end = 0
    firsts = [h[0] for h in hits.values() if h]
    if len(firsts) == len(keys) and max(firsts) < len(text) * 0.3:
        header_end = text.find("\n\n", max(firsts))
        header_end = len(text) if header_end < 0 else header_end + 2
    numbered = {}
    for m in ENGLISH_NUMBERED.finditer(text[:max(header_end, 1) + 3000] if header_end else text[:3000]):
        numbered.setdefault(int(m.group(1)), (m.group(2), m.end()))
    if numbered and set(ayahs) & set(numbered):
        header_end = max(header_end, text.find("\n\n", max(e for _, e in numbered.values())) + 2)
    found = {}
    for k, a in zip(keys, ayahs):
        if a in starts:
            begin = starts[a]
            if p.get("tafsir_slug") == "ar-kanz-al-daqaiq":
                # Kanz prints the verse in ﴿﴾, finishes glossing the one before, then glosses
                # this one word by word: «فكيف إذا جئنا من كل أمة بشهيد: …». Its part starts there.
                block_end = text.find("\n\n", begin)
                gloss = [o for o in hits[a] if block_end > 0 and o > block_end]
                begin = para_start(text, min(gloss)) if gloss else begin
            found[a] = (begin, "verse_start")
            continue
        at = [o for o in hits[a] if o >= header_end]
        if a in numbered:
            at += [o for o in english_hits(text, numbered[a][0]) if o >= header_end]
        m = ref_pattern(surah, a).search(text, header_end)
        if m:
            at.append(m.start())
        if at:
            found[a] = (para_start(text, min(at)), "quoted" if hits[a] or a in numbered else "reference")
    for k, a in zip(keys, ayahs):
        if a not in found:
            yield k, text, "opening"
            continue
        begin, how = found[a]
        later = [o for b, (o, _) in found.items() if b != a and o > begin]
        piece = text[begin:min(later) if later else len(text)]
        if len(piece.strip()) < MIN_CUT:
            piece = text[begin:]
        yield k, piece, how


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--passages", required=True)
    ap.add_argument("--quran", required=True, help="quran.jsonl: the verses' Arabic, to find where each is quoted")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    stats = Counter()
    with open(args.quran) as f:
        verses = {v["_id"]: v for v in map(json.loads, filter(str.strip, f))}
    with open(args.passages) as f, open(args.out, "w") as out:
        for line in f:
            if not line.strip():
                continue
            p = json.loads(line)
            stats["passages"] += 1
            for k, piece, how in cuts(p, verses):
                body, capped = cap(piece)
                stats[f"cut_{how}"] += 1
                stats[f"{p['tafsir_slug']}|{how}"] += 1
                stats["capped"] += capped
                out.write(json.dumps({
                    "tafsir_slug": p["tafsir_slug"], "tafsir_name": p.get("tafsir_name") or p["tafsir_slug"],
                    "language": p.get("language"), "section_title": p.get("section_title") or "",
                    "source_url": p.get("source_url") or "", "verse_keys": [k],
                    "surah_number": p["surah_number"], "ayah_start": p.get("ayah_start"),
                    "ayah_end": p.get("ayah_end"), "cut": how, "commentary_text": body,
                }, ensure_ascii=False) + "\n")
                stats["records"] += 1
    for k in sorted(stats):
        print(f"{k}: {stats[k]}")


if __name__ == "__main__":
    main()
