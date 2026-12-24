#!/usr/bin/env python3
"""Read al-Istibsar's narrations, chapters and al-Tusi's remarks out of the OpenITI text.

    python3 -I scripts/ingest/istibsar_extract.py --root /mnt/share/rewayaat-backup/istibsar

Writes ROOT/extracted/istibsar.jsonl, one narration a line, in the book's order, and prints
every break in the printed numbering so that each can be explained. Numbers restart in each
chapter of the print; `number` counts through the volume, `printed` is the book's own.
"""
import argparse
import collections
import json
import re
from pathlib import Path

NARR = re.compile(r"^### \$\s*-?\s*(\d+)?\s*-?\s*")
# First narrations of a chapter often lost their mark: "97# - 1 ...", "1- ...", "#(951) 1 - ..."
INLINE = re.compile(r"^(?:\d+)?#?\s*(?:\(\d+\))?\s*-?\s*(\d{1,2})\s*-?\s+(?!-?\s*باب)(?=\S)|^#?\s*(\d{1,2})\s*-\s*(?!\s*باب)(?=\S)")
HEAD = re.compile(r"^#+ ?[|$ ]*\[?\s*(?=(?:\d+\s*-?\s*باب|باب |كتاب (?!نا)|[أا]بواب )|بسم الله الرحمن الرحيم كتاب)")
BOOKS = ("الطهارة الصلاة الزكاة الصيام الحج الجهاد الديون الشهادات القضايا المكاسب البيوع النكاح الطلاق "
         "العتق الايمان الصيد الأطعمة الوقوف الوصايا الفرائض الحدود الديات").split()
CHAIN = re.compile(r"^(?!قال|فالوجه|ويحتمل|سألت|أبو عبد الله عليه|فقال|قلت|لأنه|فلا |ولا |وما يجري|زرارة قال)")
PAGE = re.compile(r"^#? ?PageV(\d+)P(\d+)")


def tidy(s):
    s = re.sub(r"\s*ms\d+\s*", " ", s)
    s = re.sub(r"\((?:\d{1,2})\)", " ", s)      # note marks whose notes the file does not hold
    return re.sub(r"\s+", " ", s).replace(" ،", "،").replace(" .", ".").strip()


def printed(m):
    """The narration's printed number; the file writes 10 as "0"."""
    n = next((g for g in m.groups() if g), None) if m.re.groups else None
    return None if n is None else 10 if n == "0" else int(n)


OPENER = re.compile(r" (?=(?:و?[أا]خبرني|محمد بن|علي بن|[أا]حمد بن|الحسين بن|الحسن بن|سعد بن|موسى بن|يونس عن|"
                    r"الصفار عن|عنه عن|ما رواه) )")


def split_title(title):
    """A title that ran on into the chapter's first narration: (title, narration)."""
    if m := re.search(r" (?:\(?\d+\)? ?-? )?\(?1 ?- ?(?!باب)(?=\S)", title):
        return title[:m.start()].strip(" ]"), title[m.end():]
    if len(title) > 120:
        for m in OPENER.finditer(title, 12):
            if title[m.end():m.end() + 170].count(" عن ") >= 3:
                return title[:m.start()].strip(" ]"), title[m.end():]
    return title, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    root = ap.parse_args().root
    text = next((root / "openiti").glob("*.completed")).read_text().split("#META#Header#End#")[1]
    logical, page = [], False
    for line in text.split("\n"):
        if m := PAGE.match(line):
            logical.append(("page", int(m[1]), int(m[2])))
            page = True
        elif line.startswith("~~"):
            logical[-1] = (logical[-1][0], logical[-1][1] + " " + line[2:], *logical[-1][2:])
        elif line.strip():
            logical.append(("line", line, page))
            page = False
    vol, pg, part, sub, chapter, records, intro, cur, mode = 1, 1, "", "", "", [], [], None, None
    for item in logical:
        if item[0] == "page":
            vol, pg = item[1], item[2]
            continue
        line, after_page = item[1], item[2]
        h = HEAD.match(line)
        if h and line.startswith("# كتاب") and len(line.split()) > 7:
            h = None
        if h and "باب" not in line and "بواب" not in line and not any(k in line for k in BOOKS):
            h = None
        m = None if h else NARR.match(line) or INLINE.match(line)
        if not h and not m and line[0] != "#" and line[:160].count(" عن ") >= 3 and CHAIN.match(line):
            m = re.match("", line)                   # the opening of Zakat has no marks at all
        if m:
            cur = {"volume": vol, "page": pg, "part_ar": part, "sub_ar": sub, "chapter_ar": chapter,
                   "printed": printed(m), "arabic": line[m.end():], "remarks_ar": []}
            records.append(cur)
            mode = "narration"
        elif h or line.startswith("###"):
            head = tidy(re.sub(r"^[#| $]*", "", line)).replace("بسم الله الرحمن الرحيم ", "")
            body = ""
            if c := re.search(r"\]\s*(\d+) - ", line):            # heading and first narration on one line
                body, head = line[c.end():], tidy(line[line.index("[") + 1:line.index("]")])
            head = head.strip("[] .")
            c = re.search(r"(?:^| )(\d+)?\s*-?\s*باب ", head)
            above = head[:c.start()].strip() if c else head
            if above.startswith("كتاب"):
                bits = re.split(r" (?=[أا]بواب )", above, maxsplit=1)
                part, sub, chapter = bits[0], bits[1] if len(bits) > 1 else "", ""
            elif re.match("[أا]بواب", above):
                sub, chapter = above, ""
            if c:
                chapter = head[c.start():].strip().rstrip("]")
                if not body:
                    chapter, body = split_title(chapter)
            cur, mode = None, "chapter"
            if body:
                cur = {"volume": vol, "page": pg, "part_ar": part, "sub_ar": sub, "chapter_ar": chapter,
                       "printed": 1, "arabic": body, "remarks_ar": []}
                records.append(cur)
                mode = "narration"
        else:
            t = line.lstrip("# ")
            if cur is None:
                intro.append({"volume": vol, "page": pg, "chapter_ar": chapter, "text": tidy(t)})
            elif mode == "narration" and (after_page or cur["arabic"].rstrip().endswith((":", "،"))):
                cur["arabic"] += " " + t
            elif after_page and cur["remarks_ar"]:
                cur["remarks_ar"][-1] += " " + t
            else:
                cur["remarks_ar"].append(t)
                mode = "remark"
    records = [r for r in records if not re.match(r"[\d\s-]*باب ", r["arabic"]) or len(r["arabic"].split()) > 12]
    count, breaks, prev = collections.Counter(), [], None
    for r in records:
        count[r["volume"]] += 1
        r["number"] = count[r["volume"]]
        r["id"] = f"Al-Istibsar-Volume-{r['volume']}-Tusi:{r['number']}"
        r["arabic"] = re.sub(r"^[^\u0621-\u064a(\"\[]+", "", tidy(r["arabic"]).lstrip("] "))
        r["remarks_ar"] = [tidy(x) for x in r["remarks_ar"] if tidy(x)]
        key = (r["part_ar"], r["sub_ar"], r["chapter_ar"])
        want = prev[1] + 1 if prev and prev[0] == key else 1
        if r["printed"] is not None and r["printed"] != want:
            breaks.append((r["id"], r["page"], want, r["printed"], r["chapter_ar"][:40]))
        prev = (key, r["printed"] if r["printed"] is not None else want)
    with open(root / "extracted" / "istibsar.jsonl", "w") as out:
        for r in records:
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
    json.dump(intro, open(root / "extracted" / "unplaced.json", "w"), ensure_ascii=False, indent=1)
    print(len(records), "narrations", dict(count), "| remarks", sum(len(r["remarks_ar"]) for r in records),
          "| chapters", len({(r["volume"], r["part_ar"], r["sub_ar"], r["chapter_ar"]) for r in records}),
          "| unplaced passages", len(intro), "| no chapter", sum(not r["chapter_ar"] for r in records))
    print("numbering breaks:", len(breaks))
    for b in breaks[:40]:
        print("  ", *b)
    short = [r for r in records if len(r["arabic"].split()) < 8]
    print("short:", len(short), [(r["id"], r["arabic"]) for r in short[:12]])
    print("parts:", list(dict.fromkeys((r["volume"], r["part_ar"], r["sub_ar"]) for r in records)))


if __name__ == "__main__":
    main()
