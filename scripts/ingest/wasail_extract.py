#!/usr/bin/env python3
"""Read Wasa'il al-Shi'a out of OpenITI's Al al-Bayt text: narrations, chapters, remarks, sources.

    python3 -I scripts/ingest/wasail_extract.py --root /mnt/share/rewayaat-backup/wasail

The text runs on, so a narration starts at its running number, "(21982) 2 - " or "[ 4918 ] 6 - ".
Page numbers and note marks look alike, so only the longest rising run of numbers counts.
After the report come other routes («ورواه») and al-Hurr's own words («أقول»), kept apart.
Each page's notes name the source of its narrations by their number in the chapter: "2 - الكافي 5: 85 / 7."
"""
import argparse
import bisect
import collections
import json
import re
from pathlib import Path

PAGE = re.compile(r"\n# --- PageV(\d+)P(\d+)[^\n]*")
MARK = re.compile(r"[(\[] ?(\d{1,5}) ?[)\]] ?(\d{1,3}) ?(?:- ?|(?=[\u0621-\u064a]))")
CHAPTER = re.compile(r"(?<![\d(])(\d{1,3}) ?- ?باب ")
GROUP = re.compile(r"(?:(كتاب [\u0621-\u064a ]{3,60}?) )?([أا]بواب [\u0621-\u064a ،()]{3,90}?)(?= ?\d{1,3} ?- ?باب )")
AFTER = re.compile(r"(?<=[.؟:)\]] )(?=(?:و?رواه|ورواها|وروى|أقول|اقول|ورواهما) )|(?<= )(?=(?:أقول|اقول) ?:)")
NOTE = re.compile(r"(?:(?<=\s)|^)(\d{1,3}) ?- ?(?=\S)")


def tidy(s):
    s = re.sub(r"\s*ms\d+\s*", " ", s)
    s = re.sub(r"\((?:\d{1,2}|\*)\)", " ", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[ (\[]*\(\d{2,5}\)[ -]*$", "", s)       # the next narration's running number, left behind
    return re.sub(r" ([،.؛:؟])", r"\1", s).strip(" -*")


def rising(marks):
    """The longest strictly rising run of running numbers."""
    tails, at, prev = [], [], [-1] * len(marks)
    for i, m in enumerate(marks):
        k = bisect.bisect_left(tails, m[0])
        prev[i] = at[k - 1] if k else -1
        if k == len(tails):
            tails.append(m[0])
            at.append(i)
        else:
            tails[k], at[k] = m[0], i
    out, i = [], at[-1]
    while i >= 0:
        out.append(marks[i])
        i = prev[i]
    return out[::-1]


def recover(text, marks):
    """Narrations whose running number the file dropped: found by their number in the chapter.

    Every fifth one is printed "- 15 - " alone. Between two marks that leave a gap, the next
    number in the chapter (or 1, after a new heading) is looked for, no more often than the gap allows.
    """
    out = []
    for i, m in enumerate(marks):
        out.append(m)
        end = marks[i + 1] if i + 1 < len(marks) else None
        if not end:
            continue
        num, k, at = m[0], m[1], m[3]
        for _ in range(end[0] - m[0] - 1):
            want = [k + 1]
            hit = None
            for w in want + [1]:
                area = text[at:end[2]]
                base = 0
                if w == 1:
                    h = CHAPTER.search(area)
                    if not h:
                        continue
                    base = h.end()
                found = re.compile(r"(?<=[\s.:)؟])(?:- ?%d ?-?|%d ?-) ?(?=[\u0621-\u064a(])(?!باب)" % (w, w)).search(area, base)
                if found and (hit is None or found.start() < hit[1].start()):
                    hit = (w, found)
            if not hit:
                break
            k, num = hit[0], num + 1
            out.append((num, k, at + hit[1].start(), at + hit[1].end()))
            at += hit[1].end()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    root = ap.parse_args().root
    raw = (root / "openiti" / "Zaydiyya0000248-ara1.txt").read_text().split("#META#Header#End#")[1]
    raw = raw[raw.index("أبواب مقدمة العبادات 1 ms00083"):]
    raw = re.sub(r"\n### [| ]*(?:AUTO|CHECK)?(?: ### [| ]*AUTO)?", "\n", raw)
    bits = PAGE.split("\n# --- PageV01P012 [ 13 ]\n" + raw)
    text, starts, notes, pos = [], [], {}, 0
    for i in range(1, len(bits) - 2, 3):
        key = (int(bits[i]), int(bits[i + 1]))
        body, _, foot = bits[i + 2].partition("\n# ---\n")
        body = re.sub(r"\s*\n(?:~~|# ?)?", " ", body)
        # On some pages the notes follow the text without a rule, after "* (هامش)": they are notes, not text.
        body, _, more = re.sub(r"\*? ?\(? ?هامش ?\)(?! المخطوط)", "\0", body, count=1).partition("\0")
        foot += more
        starts.append((pos, key))
        notes[key] = re.sub(r"\s*\n(?:~~|# ?)?", " ", foot)
        text.append(body)
        pos += len(body)
    text = "".join(text)
    offsets = [s[0] for s in starts]
    marks = rising([(int(m[1]), int(m[2]), m.start(), m.end()) for m in MARK.finditer(text) if int(m[1]) <= 35900])
    marks = recover(text, marks)
    group, chapter, records, last = ("", ""), "", [], 0
    for n, (num, k, start, end) in enumerate(marks):
        gap = text[last:start]                       # from the last mark to this one: narration, then any headings
        heads = list(CHAPTER.finditer(gap)) if k <= 2 or not records else []
        if heads:
            cut = heads[0].start()
            g = [m for m in GROUP.finditer(gap)]
            if g:
                cut = min(cut, g[0].start())
                group = (tidy(g[-1][1]) if g[-1][1] else group[0], tidy(g[-1][2]))
            chapter = tidy(gap[heads[-1].start():])
            if records:
                records[-1]["raw"] = gap[:cut]
        elif records:
            records[-1]["raw"] = gap
        page = starts[bisect.bisect_right(offsets, start) - 1][1]
        records.append({"number": num, "in_chapter": k, "volume": page[0], "page": page[1], "part_ar": group[0],
                        "sub_ar": group[1], "chapter_ar": chapter, "raw": ""})
        last = end
    records[-1]["raw"] = text[last:last + 3000]
    for r in records:
        pieces = AFTER.split(r.pop("raw"))
        r["arabic"] = tidy(pieces[0])
        r["remarks_ar"] = [tidy(p) for p in pieces[1:] if len(tidy(p)) > 8]
        r["id"] = f"Wasail-al-Shia-Volume-{r['volume']}-Hurr:{r['number']}"
        r["ref"] = ""
    by_page = collections.defaultdict(list)
    for r in records:
        by_page[(r["volume"], r["page"])].append(r)
    for key, rs in by_page.items():
        parts = NOTE.split(notes.get(key, ""))
        items = [(int(parts[i]), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
        at = 0
        for r in rs:
            for j in range(at, len(items)):
                if items[j][0] == r["in_chapter"]:
                    r["ref"] = tidy(re.split(r"\(\d", items[j][1])[0])[:160]
                    at = j + 1
                    break
    with open(root / "extracted" / "wasail.jsonl", "w") as out:
        for r in records:
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
    have = {r["number"] for r in records}
    gone = [n for n in range(1, max(have) + 1) if n not in have]
    words = [len(r["arabic"].split()) for r in records]
    print(len(records), "narrations | last", max(have), "| missing", len(gone), gone[:30])
    print("volumes", dict(sorted(collections.Counter(r["volume"] for r in records).items())))
    print("chapters", len({(r["volume"], r["sub_ar"], r["chapter_ar"]) for r in records}), "| groups", len({r["sub_ar"] for r in records}),
          "| remarks", sum(len(r["remarks_ar"]) for r in records), "| with source", sum(bool(r["ref"]) for r in records))
    print("words", sum(words), "| under 5", sum(w < 5 for w in words), "| over 600", sum(w > 600 for w in words),
          "| remark words", sum(len(x.split()) for r in records for x in r["remarks_ar"]), "| long titles", sum(len(r["chapter_ar"]) > 260 for r in records))


if __name__ == "__main__":
    main()
