"""Give each Wasa'il narration its book and section, and list the chapters for translation.

    python3 -I scripts/ingest/wasail_sections.py --root DIR --sections scripts/data/wasail_sections.tsv

The digital text names few of al-Hurr's books and misses many of his sections, so both come from the table,
which gives the running number each section starts at.
"""
import argparse, collections, json, pathlib, re

ap = argparse.ArgumentParser()
ap.add_argument("--root", type=pathlib.Path, required=True)
ap.add_argument("--sections", type=pathlib.Path, required=True)
a = ap.parse_args()
sections, parts, book = [], {}, None
for line in open(a.sections):
    start, ar, en = line.rstrip("\n").split("\t")
    parts[ar] = en
    if start == "@":
        book = ar
    else:
        sections.append((int(start), book, ar))
src = a.root / "extracted/wasail.jsonl"
records = [json.loads(line) for line in open(src)]
chapters, at = collections.OrderedDict(), 0
for r in records:
    while at + 1 < len(sections) and sections[at + 1][0] <= r["number"]:
        at += 1
    r["part_ar"], r["sub_ar"] = sections[at][1:]
    if not r["chapter_ar"]:
        r["chapter_ar"] = "1 - باب وجوب العبادات الخمس: الصلاة، والزكاة، والصوم، والحج، والجهاد"
    if len(r["chapter_ar"]) > 300:                         # a narration run into the heading
        r["chapter_ar"] = re.split(r" ?[(\[] ?\d{1,5} ?[)\]]| \d - ", r["chapter_ar"])[0].strip()
    chapters.setdefault((r["volume"], r["part_ar"], r["sub_ar"], r["chapter_ar"]), r["id"])
src.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
rows = [{"n": n, "volume": v, "part_ar": p, "sub_ar": s, "chapter_ar": c, "first": i} for n, ((v, p, s, c), i) in enumerate(chapters.items(), 1)]
json.dump(rows, open(a.root / "extracted/chapters.json", "w"), ensure_ascii=False, indent=0)
json.dump(parts, open(a.root / "translate/parts_en.json", "w"), ensure_ascii=False, indent=0)
print(len(records), "narrations", len(rows), "chapters", len(parts), "names", "| longest", max(len(r["chapter_ar"]) for r in rows))
