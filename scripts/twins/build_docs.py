#!/usr/bin/env python3
"""Join a new book's text, English and tags into documents, reusing what its twins already have.

    python3 -I scripts/twins/build_docs.py --book istibsar --root DIR --hadith hadith.jsonl \
        --insights insights.jsonl --pairs pairs_cache.json [--partial]

From every twin that is the same report (found so by rule, or confirmed by a reader):
  topic_tags      the twin's; a narration without a twin takes the tagging pass's
  similar pairs   the twin itself, and every narration the twin was judged similar to
  verse links     the twin's verses and reasons, with the Arabic quote found again in this text
Writes ROOT/build/{docs,insights,pairs}.jsonl and lists what is still without English.
"""
import argparse
import collections
import glob
import html
import json
import re
from pathlib import Path

BOOKS = {
    "istibsar": {"book": "Al-Istibṣār", "book_ar": "الاستبصار", "source": "Shaykh Muḥammad b. al-Ḥasan al-Ṭūsī",
                 "source_ar": "الشيخ محمد بن الحسن الطوسي", "who": "Al-Shaykh al-Ṭūsī", "who_ar": "الشيخ الطوسي"},
    "wasail": {"book": "Wasāʾil al-Shīʿa", "book_ar": "وسائل الشيعة", "source": "Shaykh Muḥammad b. al-Ḥasan al-Ḥurr al-ʿĀmilī",
               "source_ar": "الشيخ محمد بن الحسن الحر العاملي", "who": "Al-Ḥurr al-ʿĀmilī", "who_ar": "الحر العاملي"},
}
FOLD = str.maketrans("أإآٱىیکةؤئ", "ااااييكهوي")


def rows(pattern):
    for f in sorted(glob.glob(str(pattern))):
        for line in open(f):
            if line.strip():
                yield json.loads(line)


def folded(text):
    """The text's letters only, with each letter's place in the original."""
    out, at = [], []
    for i, c in enumerate(text):
        if "\u0621" <= c <= "\u064a" and c != "\u0640" and not "\u064b" <= c <= "\u065f" or c in "ٱیک":
            out.append(c.translate(FOLD))
            at.append(i)
    return "".join(out), at


def find_quote(quote, folded_text):
    q, _ = folded(quote)
    text, at = folded_text
    i = text.find(q) if len(q) >= 8 else -1
    return None if i < 0 or text.find(q, i + 1) >= 0 else (at[i], at[i + len(q) - 1] + 1)


OWN = re.compile(r"(?i)(?:not al-Ṭūsī.s(?: words)?|rest of the narration|end of the narration|belongs? to the narration|text of the narration|"
                 r"continuation of the narration|the Imām.s answer, not|end of the Imām.s sentence)")


def tail(note, count):
    """How many of the first remarks are really the end of the narration, by the translator's note."""
    for line in re.split(r"(?<=[.;]) ", note or ""):
        if not re.search(r"(?i)\b(remarks?|item|items)\b", line) or not OWN.search(line):
            continue
        if re.search(r"(?i)\bbegins with\b|preceding narration|title page|narrator's comment|words; only|Zurāra", line):
            return 0
        if re.search(r"(?i)first two", line):
            return 2
        if re.search(r"(?i)\bfirst\b", line):
            return 1
        return count
    return 0


def reader_note(note):
    """The translator's note without what only describes how the source file is divided."""
    keep = [x for x in re.split(r"(?<=[.;]) ", note or "")
            if not re.search(r"(?i)\bremarks\b.*\b(is|are|narration)\b|\bitems? (under|in) remarks|(first )?remarks? (is|contains|runs|repeats|only)|"
                             r"printed as the (first )?remark|belongs to the narration|run (together|into)|stray|title page|PageV|holds two|contains two|"
                             r"printed (inside|together)|words begin with|one passage|^Translated in place|^Omitted|^Both translated|^The heading is translated|"
                             r"^Only its last sentence|only the third is al-Ṭūsī|Faḍḍāl.s words|^Mahziyār$|^It may stand for|^Continues the last sentence|^The second begins at|"
                             r"last sentence runs on into|discussion begins inside|start of al-Ṭūsī.s discussion|introduces the next narration|^It repeats", x)]
    text = " ".join(keep).strip(" ;")
    return text[:1].upper() + text[1:]


PAGE_MARK = re.compile(r"\s*PageV\d+P\d+\s*")
PRINT_NO = re.compile(r"(?:[\s\]\[(]*\d{1,4}\)?(?:\s*[-–]\s*\d*)?\s*[\]\-–.]*)+\s*$")
CITED = re.compile(r"(?<!\[)\bV?([1-4]):(\d{2,4})\b(?!\])|(?<![\d:\[])\b(\d{3,4})\b(?![\d:])")


def renumber(note, volume, new_id):
    """A translator's note cites other narrations by the number they had before the book was numbered again."""
    if "Tahdhīb" in note:
        return note
    def new(m):
        v, n = (m[1], m[2]) if m[1] else (volume, m[3])
        got = new_id.get(f"Al-Istibsar-Volume-{v}-Tusi:{n}")
        return m[0] if not got or m[1] and int(n) < 200 and not m[0].startswith("V") else (f"{v}:" if m[1] else "") + got.rpartition(":")[2]
    return CITED.sub(new, note)


def restructure(records, english, tags, twins, fix):
    """Mend entries the edition's file cut in the wrong place, and number the book again without gaps.

    A second narration run into the first gets the key "ID+", a restored one "ID<" (before ID).
    """
    records, out = list(records), []
    by_id = {r["id"]: r for r in records}
    for r in records:
        i = r["id"]
        if i in fix.get("join", {}).values():
            continue
        if i in fix.get("insert", {}):
            new = fix["insert"][i]
            out.append({**r, "id": i + "<", "arabic": new["arabic"], "remarks_ar": []})
            english[i + "<"] = {"id": i + "<", "english": new["english"], "remarks_en": [], "note": new["note"]}
            tags[i + "<"], twins[i + "<"] = tags.get(i, []), []
        if i in fix.get("join", {}):
            j = fix["join"][i]
            r = {**r, "arabic": r["arabic"] + " " + by_id[j]["arabic"], "remarks_ar": r["remarks_ar"] + by_id[j]["remarks_ar"]}
            gap = "" if english[j]["english"].startswith("(") else " "
            first = re.sub(r", who said:$", ", who said:", english[i]["english"])
            second = re.sub(r"^He said: ", "", english[j]["english"]) if first.endswith("who said:") or not gap == "" else english[j]["english"]
            if gap and not first.endswith(":"):
                first += ", who said:"
            english[i] = {**english[i], "english": first + (gap or " ") + second, "note": "",
                          "remarks_en": english[i]["remarks_en"] + english[j]["remarks_en"]}
            twins[i] = twins[i] + [t for t in twins[j] if t not in twins[i]]
        if i in fix.get("split", {}):
            ar, en = fix["split"][i]
            a, e = r["arabic"].index(ar), english[i]["english"].index(en)
            first = {**r, "arabic": PRINT_NO.sub("", r["arabic"][:a]).rstrip("] "), "remarks_ar": []}
            out.append(first)
            r = {**r, "id": i + "+", "arabic": r["arabic"][a:]}
            t = english[i]
            english[i + "+"] = {**t, "id": i + "+", "english": t["english"][e:], "note": ""}
            english[i] = {**t, "english": PRINT_NO.sub("", t["english"][:e]).strip(), "remarks_en": [], "note": ""}
            tags[i + "+"], twins[i + "+"] = tags.get(i, []), []
        out.append(r)
    twins.update(fix.get("twins", {}))
    return out


OPEN_END = re.compile(r"(?:[:,;]|(?<=\w))\s*</p>$")


def point_to_next(docs):
    """End a comment that introduces the next narration with a link to it.

    The compiler argues by quoting: «what indicates this is:», then the narration that does. Each
    narration has a page of its own here, so there the comment would stop at the colon. The Arabic
    prints a full stop as often as a colon in that place, so the English decides for both.
    """
    pointed = 0
    for doc, after in zip(docs, docs[1:]):
        if after["volume"] != doc["volume"] or 'class="next-narration"' in doc.get("notes", ""):
            continue
        said, mark, ours = doc.get("notes", "").partition("<p><strong>On the translation:")
        if not OPEN_END.search(said) or not doc.get("notes_ar", "").endswith("</p>"):
            continue
        link = '<a class="next-narration" href="{}/hadith/{}">{}</a>'
        en = link.format("", after["_id"], f"see the next narration, no. {after['number']}")
        number = after["number"].translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        ar = link.format("/ar", after["_id"], f"انظر الرواية التالية، رقم {number}")
        doc["notes"] = OPEN_END.sub(lambda m: f": [{en}]</p>", said) + mark + ours
        doc["notes_ar"] = re.sub(r"\s*[:.،]?\s*</p>$", lambda m: f": [{ar}]</p>", doc["notes_ar"])
        pointed += 1
    return pointed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--book", choices=BOOKS, required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--hadith", action="append", required=True)
    ap.add_argument("--insights", action="append", required=True)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--partial", action="store_true", help="build although some narrations have no English yet")
    a = ap.parse_args()
    b, root = BOOKS[a.book], a.root
    (root / "build").mkdir(exist_ok=True)
    english = {r["id"]: r for r in rows(root / "translate/out/*.jsonl")}
    for r in rows(root / "review/out/*.jsonl"):            # corrections: each applies only where its text is found once
        t = english.get(r["id"])
        field, _, i = r["field"].partition(".")
        if not t:
            continue
        old = t["remarks_en"][int(i)] if i else t["english"]
        if old.count(r["find"]) == 1:
            new = old.replace(r["find"], r["replace"])
            if i:
                t["remarks_en"][int(i)] = new
            else:
                t["english"] = new
    for t in english.values():                             # «أخبرني به»: some batches left out the "it"
        t["english"] = re.sub(r"\b((?:informed|narrated) (?:to )?(?:me|us)) of, ", r"\1 of it, ", t["english"])
    tags = {r["id"]: r["tags"] for r in rows(root / "tags/out/*.jsonl")}
    twins = {}
    for r in rows(root / "twins/twins.jsonl"):
        twins[r["id"]] = [t["id"] for t in r["twins"] if t["class"] == "same"]
    for r in rows(root / "twins/out/*.jsonl"):
        twins[r["id"]] += [v["id"] for v in r["verdicts"] if v["verdict"] == "same" and v["id"] not in twins[r["id"]]]
    old_tags = {}
    for f in a.hadith:
        for d in rows(f):
            old_tags[d.get("_id") or d["id"]] = d.get("topic_tags") or []
    insights = {d["hadith_id"]: d for f in a.insights for d in rows(f)}
    chapters = {}
    if (root / "translate/chapters_en.jsonl").exists():
        source = json.load(open(root / "extracted/chapters.json"))
        titles = {r["n"]: r for r in rows(root / "translate/chapters_en.jsonl")}
        for c in source:
            chapters[(c["volume"], c["part_ar"], c["sub_ar"], c["chapter_ar"])] = titles.get(c["n"], {})
    parts = json.load(open(root / "translate/parts_en.json")) if (root / "translate/parts_en.json").exists() else {}
    fixes = json.load(open(root / "remark_fixes.json")) if (root / "remark_fixes.json").exists() else {}
    tally, opened = collections.Counter(), set()
    mend = json.load(open(root / "entry_fixes.json")) if (root / "entry_fixes.json").exists() else {}
    records = restructure(rows(root / "extracted" / f"{a.book}.jsonl"), english, tags, twins, mend)
    count, new_id = collections.Counter(), {}
    dropped = {i for i, f in fixes.items() if "chapter" in f and not f["chapter"]["from"]}
    for r in records:
        if r["id"] not in dropped and (r["id"] in english or a.partial):
            count[r["volume"]] += 1
            new_id[r["id"]] = f"{r['id'].rpartition(':')[0].rstrip('+<')}:{count[r['volume']]}"
    heading = was = None                                   # a chapter heading the edition's text ran into a narration
    docs = []
    ins = open(root / "build/insights.jsonl", "w")
    for r in records:
        en = english.get(r["id"])
        if not en:
            tally["no english"] += 1
            if not a.partial:
                continue
        fix = fixes.get(r["id"], {})
        if en and "split" in fix:                          # the answer and the compiler's comment in one remark
            (ar1, ar2), (en1, en2) = (t.split(m, 1) for t, m in zip((r["remarks_ar"][0], en["remarks_en"][0]), fix["split"]))
            r["remarks_ar"][:1], en["remarks_en"][:1] = [ar1.strip(), fix["split"][0] + ar2], [en1.strip(), fix["split"][1] + en2]
            fix = {**fix, "tail": 1}
        own = fix.get("tail", tail(en.get("note"), len(r["remarks_ar"])) if en else 0)
        if own:                                            # the end of the narration was set apart as a remark
            r["arabic"] = " ".join([r["arabic"], *r["remarks_ar"][:own]])
            en["english"] = " ".join([en["english"], *en["remarks_en"][:own]])
            tally["narrations rejoined"] += 1
        drop = {*range(own), *fix.get("drop", [])}
        key = (r["volume"], r["part_ar"], r["sub_ar"], r["chapter_ar"])
        if key != was:
            was, heading = key, None
        if "chapter" in fix:
            heading = fix["chapter"]
            if not heading["from"]:                        # only a heading, no narration
                tally["headings, not narrations"] += 1
                continue
            r["arabic"] = r["arabic"][r["arabic"].index(heading["from"][0]):]
            if en:
                en["english"] = en["english"][en["english"].index(heading["from"][1]):]
        if cut := mend.get("comments", {}).get(r["id"]):   # the compiler's comment, printed inside the narration
            (r["arabic"], ar), (en["english"], text) = ([t[:t.index(c)].strip(), t[t.index(c):]] for t, c in zip((r["arabic"], en["english"]), cut))
            if r["id"] in mend["joined_comment"]:          # it runs on into the remarks, mid-sentence
                r["remarks_ar"], en["remarks_en"] = [" ".join([ar, *r["remarks_ar"]])], [" ".join([text, *en["remarks_en"]])]
            else:
                r["remarks_ar"], en["remarks_en"] = [ar, *r["remarks_ar"][own:]], [text, *en["remarks_en"][own:]]
                drop = {k - own + 1 for k in drop if k >= own}
                fix = {**fix, "plain": [k - own + 1 for k in fix.get("plain", [])]}
            tally["comments moved to notes"] += 1
        r["arabic"] = PAGE_MARK.sub(" ", r["arabic"]).strip()
        r["remarks_ar"] = [PAGE_MARK.sub(" ", x) for x in r["remarks_ar"]]
        title = {"title_ar": heading["ar"], "title_en": heading["en"]} if heading else mend.get("chapters", {}).get("|".join(map(str, key))) or chapters.get(key, {})
        notes, notes_ar = [], []
        if title.get("rest_ar") and key not in opened and len(title["rest_ar"].split()) > 6:
            notes.append(f"<p><strong>{b['who']}</strong>, opening this chapter: {html.escape(title['rest_en'])}</p>")
            notes_ar.append(f"<p><strong>{b['who_ar']}</strong> في أول الباب: {html.escape(title['rest_ar'])}</p>")
        opened.add(key)
        said = []                                          # [plain, Arabic, English] a paragraph
        for i, remark in enumerate(r["remarks_ar"]):
            if i in drop:
                continue
            plain = i in fix.get("plain", [])              # a narrator's words, not the compiler's
            text = re.sub(r"^\[Al-Ṭūsī[^\]]*\]:? ?", "", en["remarks_en"][i]) if en else ""
            if said and said[-1][0] == plain and (text[:1].islower() or not re.search(r"[.؟!]\s*$", said[-1][1])):   # a page break fell inside the sentence
                said[-1][1:] = said[-1][1] + " " + remark, said[-1][2] + " " + text
            else:
                said.append([plain, remark, text])
        for k, (plain, ar, text) in enumerate(said):
            again = k and said[k - 1][0] == plain          # the speaker is named once
            lead = "" if again else "<strong>After this narration:</strong> " if plain else f"<strong>{b['who']}</strong>, after this narration: "
            lead_ar = "" if again else "<strong>بعد هذه الرواية</strong>: " if plain else f"<strong>{b['who_ar']}</strong> بعد هذه الرواية: "
            if en:
                notes.append(f"<p>{lead}{html.escape(text)}</p>")
            notes_ar.append(f"<p>{lead_ar}{html.escape(ar)}</p>")
        if en and reader_note(en.get("note")):
            notes.append(f"<p><strong>On the translation:</strong> {html.escape(renumber(reader_note(en['note']), r['volume'], new_id))}</p>")
            tally["translation notes"] += 1
        mine = next((old_tags[t] for t in twins[r["id"]] if old_tags.get(t)), None)
        tally["tags from twin" if mine else "tags from pass" if tags.get(r["id"]) else "no tags"] += 1
        doc = {"_id": new_id[r["id"]], "book": b["book"], "book_ar": b["book_ar"], "source": b["source"], "source_ar": b["source_ar"],
               "volume": str(r["volume"]), "number": new_id[r["id"]].rpartition(":")[2],
               "part": parts.get(r["part_ar"], ""), "part_ar": r["part_ar"],
               "section": parts.get(r["sub_ar"], ""), "section_ar": r["sub_ar"],
               "chapter": title.get("title_en", ""), "chapter_ar": re.sub(r"^\d+ ?-? ?", "", title.get("title_ar") or r["chapter_ar"]),
               "arabic": r["arabic"], "english": en["english"] if en else "", "ai_generated": True,
               "topic_tags": mine or tags.get(r["id"]) or [],
               "notes": "".join(notes), "notes_ar": "".join(notes_ar), "tags": ["source:openiti", "translation:ai"]}
        docs.append({k: v for k, v in doc.items() if v not in ("", [])})
        linked = next((insights[t] for t in twins[r["id"]] if t in insights), None)
        if linked:
            place, quotes = folded(r["arabic"]), []
            for q in linked.get("quotes", []):
                if q["field"] != "arabic":
                    tally["english quotes to place"] += q.get("shown", False)
                    continue
                at = find_quote(q["text"], place)
                tally["arabic quotes placed" if at else "arabic quotes not found"] += 1
                if at:
                    quotes.append({**q, "start": at[0], "end": at[1], "text": r["arabic"][at[0]:at[1]], "occurrence": 1, "occurrences": 1})
            ins.write(json.dumps({**linked, "hadith_id": new_id[r["id"]], "hadith_book": b["book"], "hadith_chapter": doc["chapter"],
                                  "quotes": quotes, "copied_from": linked["hadith_id"]}, ensure_ascii=False) + "\n")
            tally["verse links copied"] += 1
    tally["notes that lead to the next narration"] = point_to_next(docs)
    with open(root / "build/docs.jsonl", "w") as out:
        out.writelines(json.dumps(d, ensure_ascii=False) + "\n" for d in docs)
    json.dump(new_id, open(root / "build/ids.json", "w"), indent=0)
    near = collections.defaultdict(list)
    for k, v in json.load(open(a.pairs)).items():
        if isinstance(v, dict) and v.get("verdict") == "similar":   # a few old entries are bare strings
            x, _, y = k.partition("||")
            near[x].append((y, v))
            near[y].append((x, v))
    with open(root / "build/pairs.jsonl", "w") as f:
        for old, ts in twins.items():
            if old not in new_id:
                continue
            i = new_id[old]
            seen = {i}
            for t in ts:
                if t not in seen:
                    seen.add(t)
                    f.write(json.dumps({"pair": "||".join(sorted((i, t))), "verdict": "similar", "match_type": "wording",
                                        "reason": "The same report, given in both books.", "source": "twin"}, ensure_ascii=False) + "\n")
                    tally["pairs with twins"] += 1
            for t in mend.get("near", {}).get(old, []):
                seen.add(t)
                f.write(json.dumps({"pair": "||".join(sorted((i, t))), "verdict": "similar", "match_type": "wording",
                                    "reason": "Largely the same report in other words.", "source": "reader"}, ensure_ascii=False) + "\n")
            for t in ts:
                for y, v in near[t]:
                    if y not in seen:
                        seen.add(y)
                        f.write(json.dumps({**v, "pair": "||".join(sorted((i, y))), "source": "twin of " + t}, ensure_ascii=False) + "\n")
                        tally["pairs copied"] += 1
            tally["narrations with similar"] += len(seen) > 1
    print(dict(tally))


if __name__ == "__main__":
    main()
