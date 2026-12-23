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
EDITION = "English translated from the Arabic by AI for the Hadith Database (2026)"
EDITION_AR = "ترجمة إنجليزية بالذكاء الاصطناعي (٢٠٢٦)"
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
                             r"printed (inside|together)|words begin with|one passage", x)]
    text = " ".join(keep).strip(" ;")
    return text[:1].upper() + text[1:]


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
    heading = was = None                                   # a chapter heading the edition's text ran into a narration
    out = open(root / "build/docs.jsonl", "w")
    ins = open(root / "build/insights.jsonl", "w")
    for r in rows(root / "extracted" / f"{a.book}.jsonl"):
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
        title = {"title_ar": heading["ar"], "title_en": heading["en"]} if heading else chapters.get(key, {})
        notes, notes_ar = [], []
        if title.get("rest_ar") and key not in opened and len(title["rest_ar"].split()) > 6:
            notes.append(f"<p><strong>{b['who']}</strong>, opening this chapter: {html.escape(title['rest_en'])}</p>")
            notes_ar.append(f"<p><strong>{b['who_ar']}</strong> في أول الباب: {html.escape(title['rest_ar'])}</p>")
        opened.add(key)
        for i, remark in enumerate(r["remarks_ar"]):
            if i in drop:
                continue
            plain = i in fix.get("plain", [])              # a narrator's words, not the compiler's
            if en:
                text = re.sub(r"^\[Al-Ṭūsī(?: says)?:\] ", "", en["remarks_en"][i])
                notes.append(f"<p><strong>{'After this narration' if plain else b['who'] + '</strong>, after this narration'}{'</strong>' if plain else ''}: "
                             f"{html.escape(text)}</p>")
            notes_ar.append(f"<p><strong>{'بعد هذه الرواية</strong>' if plain else b['who_ar'] + '</strong> بعد هذه الرواية'}: {html.escape(remark)}</p>")
        if en and reader_note(en.get("note")):
            notes.append(f"<p><strong>On the translation:</strong> {html.escape(reader_note(en['note']))}</p>")
            tally["translation notes"] += 1
        mine = next((old_tags[t] for t in twins[r["id"]] if old_tags.get(t)), None)
        tally["tags from twin" if mine else "tags from pass" if tags.get(r["id"]) else "no tags"] += 1
        doc = {"_id": r["id"], "book": b["book"], "book_ar": b["book_ar"], "source": b["source"], "source_ar": b["source_ar"],
               "volume": str(r["volume"]), "number": str(r["number"]),
               "part": parts.get(r["part_ar"], ""), "part_ar": r["part_ar"],
               "section": parts.get(r["sub_ar"], ""), "section_ar": r["sub_ar"],
               "chapter": title.get("title_en", ""), "chapter_ar": re.sub(r"^\d+ ?-? ?", "", title.get("title_ar") or r["chapter_ar"]),
               "arabic": r["arabic"], "english": en["english"] if en else "", "ai_generated": True,
               "edition": EDITION, "edition_ar": EDITION_AR, "topic_tags": mine or tags.get(r["id"]) or [],
               "notes": "".join(notes), "notes_ar": "".join(notes_ar), "tags": ["source:openiti", "translation:ai"]}
        out.write(json.dumps({k: v for k, v in doc.items() if v not in ("", [])}, ensure_ascii=False) + "\n")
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
            ins.write(json.dumps({**linked, "hadith_id": r["id"], "hadith_book": b["book"], "hadith_chapter": doc["chapter"],
                                  "quotes": quotes, "copied_from": linked["hadith_id"]}, ensure_ascii=False) + "\n")
            tally["verse links copied"] += 1
    near = collections.defaultdict(list)
    for k, v in json.load(open(a.pairs)).items():
        if isinstance(v, dict) and v.get("verdict") == "similar":   # a few old entries are bare strings
            x, _, y = k.partition("||")
            near[x].append((y, v))
            near[y].append((x, v))
    with open(root / "build/pairs.jsonl", "w") as f:
        for i, ts in twins.items():
            seen = {i}
            for t in ts:
                if t not in seen:
                    seen.add(t)
                    f.write(json.dumps({"pair": "||".join(sorted((i, t))), "verdict": "similar", "match_type": "wording",
                                        "reason": "The same report, given in both books.", "source": "twin"}, ensure_ascii=False) + "\n")
                    tally["pairs with twins"] += 1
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
