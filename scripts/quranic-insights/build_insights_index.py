#!/usr/bin/env python3
"""Build the v2 Quranic-insights documents from the link review, offline, as JSONL.

One document per narration that kept at least one link. Each link carries the reviewer's
kind and reason (English and Arabic), the verse, and up to three cleaned English tafsir
passages plus one Arabic one, chosen by snippets.py. The document also carries `quotes`:
every place the narration's own text quotes or cites a kept verse, with offsets, so a
page can turn that text into a link to the verse.

    python3 scripts/quranic-insights/build_insights_index.py --generated-at 2026-11-25T00:00:00Z
        # reads tmp/qlight-v2/{sources,review/inputs,review/outputs,quoted_verses.jsonl}
        # writes tmp/qlight-v2/insights_v2.jsonl and tmp/qlight-v2/insights_v2_mapping.json

With --spans (the span pass, SPAN_INSTRUCTIONS.md), the narration's `quotes` come from the
pass instead: every phrase that quotes, cites, names or echoes a verse or surah, in the
Arabic, the English or the chapter title, with kind and confidence. New verses the pass
linked join `candidates`. It also writes `verse_links.jsonl`: one record per verse (or
surah) and narration, for a page that lists the narrations behind a verse.

    python3 scripts/quranic-insights/build_insights_index.py --generated-at <ISO time> \
        --spans tmp/qlight-v2/spans/outputs --out insights_v3

Load with load_insights_index.py.
"""

import argparse
import glob
import hashlib
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import snippets as S  # noqa: E402

KIND_ORDER = {"quoted": 0, "explains": 1, "ruling": 2, "theme": 3, "mention": 4}
# A medium-confidence echo, story or paraphrase is kept in the data but not shown: two
# careful readers agreed on fewer than half of them in the 2026-11-27 blind read.
HIDDEN_WHEN_MEDIUM = {"echo", "story", "paraphrase"}
COMBINING = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
ARABIC_LETTER = re.compile(r"[\u0621-\u064a\u066e-\u06d3\u06fa-\u06ff]")

MAPPING = {
    "dynamic": False,
    "properties": {
        "hadith_id": {"type": "keyword"},
        "hadith_book": {"type": "keyword"},
        "top_verse_keys": {"type": "keyword"},
        "candidate_count": {"type": "integer"},
        "generated_at": {"type": "date"},
        "version": {"type": "keyword"},
        "span_verse_keys": {"type": "keyword"},
        "span_surahs": {"type": "integer"},
    },
}

VERSE_LINKS_MAPPING = {
    "dynamic": False,
    "properties": {
        "verse_key": {"type": "keyword"},
        "surah_number": {"type": "integer"},
        "ayah_number": {"type": "integer"},
        "hadith_id": {"type": "keyword"},
        "hadith_book": {"type": "keyword"},
        "link_kind": {"type": "keyword"},
        "span_kinds": {"type": "keyword"},
        "shown": {"type": "boolean"},
        "generated_at": {"type": "date"},
    },
}


def text_hash(h):
    raw = "\x1f".join([h.get("arabic") or "", h.get("english") or "", h.get("chapter") or ""])
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def place(text, sp):
    """Offsets of a span in its field, the end snapped to the end of its word: an agent may
    stop before a word's last vowel mark («يَتَساءَلُون» for «يَتَساءَلُونَ»), and a mark left
    outside the link would be drawn detached from its letter."""
    i = -1
    for _ in range(sp.get("occurrence") or 1):
        i = text.find(sp["text"], i + 1)
        if i < 0:
            return None
    s, e = i, i + len(sp["text"])
    while e < len(text) and (COMBINING.match(text[e]) or (
            ARABIC_LETTER.match(text[e]) and (ARABIC_LETTER.match(text[e - 1]) or COMBINING.match(text[e - 1])))):
        e += 1
    return s, e


def resolve_overlaps(spans, h, stats):
    """A page cannot draw one link inside another, so overlapping spans in a field are settled
    here (about 0.1% of them). Longer and shown spans win. A span sitting inside a kept one is
    nearly always a word the narration explains later, given the wrong occurrence: move it to
    the word's next free occurrence, else drop it. The same range twice is merged."""
    kept = []
    for x in sorted(spans, key=lambda x: (not x["shown"], -(x["end"] - x["start"]), x["start"])):
        same = [k for k in kept if k["field"] == x["field"] and (k["start"], k["end"]) == (x["start"], x["end"])]
        if same:
            if x["target"] != same[0]["target"] and x["target"] not in same[0]["also"]:
                same[0]["also"] = same[0]["also"] + [x["target"]]
            stats["spans_merged_same_range"] += 1
            continue

        def free(a, b):
            return not any(k["field"] == x["field"] and a < k["end"] and k["start"] < b for k in kept)

        if not free(x["start"], x["end"]):
            text, n, moved = h.get(x["field"]) or "", 1, None
            while True:
                pos = place(text, {"text": x["text"], "occurrence": n})
                if not pos:
                    break
                if free(*pos):
                    moved = pos
                    break
                n += 1
            if not moved:
                stats["spans_dropped_overlap"] += 1
                continue
            x = dict(x, start=moved[0], end=moved[1], text=text[moved[0]:moved[1]])
            stats["spans_moved_overlap"] += 1
        kept.append(x)
    return sorted(kept, key=lambda x: (x["field"], x["start"]))


def with_occurrence(quotes, h):
    """Which appearance of its text each quote is, and how many there are. The page draws the
    field differently from the stored string (the chain apart, markup around words), so it
    finds a quote by its text, not by offset; these say which of several to take."""
    for q in quotes:
        text, field = q.get("text") or "", h.get(q.get("field")) or ""
        n, i, total = 0, -1, 0
        while text:
            i = field.find(text, i + 1)
            if i < 0:
                break
            total += 1
            if i < q["start"]:
                n += 1
        q["occurrence"] = n + 1
        q["occurrences"] = max(total, 1)
    return quotes


def expand_target(target):
    if target.startswith("surah:"):
        return []
    m = re.fullmatch(r"(\d+):(\d+)(?:-(\d+))?", target)
    if not m:
        return []
    a, b = int(m[2]), int(m[3] or m[2])
    return [f"{m[1]}:{i}" for i in range(a, min(b, a + 9) + 1)]


MENTION_WORDING = {
    "quote": ("The narration quotes this verse", "تقتبس الرواية هذه الآية"),
    "partial_quote": ("The narration quotes this verse", "تقتبس الرواية هذه الآية"),
    "number": ("The narration cites this verse", "تذكر الرواية هذه الآية"),
    "named_verse": ("The narration cites this verse", "تذكر الرواية هذه الآية"),
}
ECHO_WORDING = ("The narration echoes this verse's words", "تردّد الرواية ألفاظ هذه الآية")


def mention_reason(vk, spans):
    """A reason for a link that only a phrase in the text makes: what the phrase does, and the
    phrase itself, in the reader's language where the narration has one."""
    mine = [x for x in spans if x["shown"] and vk in expand_target(x["target"])]
    kinds = [x.get("kind") for x in mine]
    en, ar = next((MENTION_WORDING[k] for k in kinds if k in MENTION_WORDING), ECHO_WORDING)

    def quoted(field, opening, closing):
        x = next((x for x in mine if x["field"] == field), None)
        if not x:
            return ""
        t = re.sub(r"\s+", " ", x["text"]).strip()
        t = t if len(t) <= 90 else t[:90].rsplit(" ", 1)[0] + " …"
        return f": {opening}{t}{closing}"
    return {"reason_en": en + (quoted("english", "“", "”") or quoted("arabic", "«", "»")) + ".",
            "reason_ar": ar + (quoted("arabic", "«", "»") or quoted("english", "“", "”")) + "."}


def verse_card(v):
    return {"verse_key": v["_id"], "surah_number": v.get("surah_number"), "ayah_number": v.get("ayah_number"),
            "surah_name_english": v.get("surah_name_english") or "", "surah_name_arabic": v.get("surah_name_arabic") or "",
            "text_arabic": v.get("text_arabic") or "", "text_english": v.get("text_english") or ""}


def jsonl(path):
    with open(path) as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def tafsir_by_verse(path):
    by = defaultdict(list)
    for d in jsonl(path):
        keys = d.get("verse_keys") or ([d["verse_key"]] if d.get("verse_key") else [])
        if not keys and d.get("surah_number") and d.get("ayah_start"):
            end = d.get("ayah_end") or d["ayah_start"]
            keys = [f"{d['surah_number']}:{a}" for a in range(d["ayah_start"], end + 1)]
        for k in keys:
            by[k].append(d)
    return by


def snippet_record(s, i):
    d = s["doc"]
    return {
        "tafsir_slug": s["slug"],
        "tafsir_name": d.get("tafsir_name") or s["slug"],
        "section_title": d.get("section_title") or "",
        "source_url": d.get("source_url") or "",
        "language": s["lang"],
        "commentary_text": s["text"],
        "commentary_text_highlighted": s["highlighted"] or "",
        "preview": S.preview(s["text"], s["highlighted"]),
        "commentary_score": float(100 - i),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="tmp/qlight-v2")
    ap.add_argument("--generated-at", required=True)
    ap.add_argument("--spans", action="append", default=[],
                    help="span-pass output folder; repeat for several, a later one wins per narration")
    ap.add_argument("--out", default="insights_v2", help="output name under --root")
    ap.add_argument("--tafsir", help="tafsir records by verse (passage_sources.py); default <root>/sources/tafsir.jsonl")
    ap.add_argument("--link-overrides",
                    help="JSON {'<hadith_id>|<verse_key>': {decision, kind, verse, reason_en, reason_ar}} from a "
                         "re-judging pass. keep|move|hide|theme apply to a link of `kind` (default theme); "
                         "block takes the verse (or 'surah:N') off the narration everywhere")
    ap.add_argument("--mentions", action="store_true",
                    help="give every verse a shown phrase points at a place in the Tafsir tab, as kind 'mention'")
    args = ap.parse_args()
    root = args.root

    verses = {v["_id"]: v for v in jsonl(f"{root}/sources/quran.jsonl")}
    tafsir = tafsir_by_verse(args.tafsir or f"{root}/sources/tafsir.jsonl")
    hadith = {d["_id"]: d for d in jsonl(f"{root}/sources/hadith.jsonl")}
    live = {}
    for d in jsonl(f"{root}/sources/light.jsonl"):
        for c in d.get("candidates") or []:
            live[(d["_id"], c.get("verse_key"))] = c
    quoted = {d["hadith_id"]: d["quotes"] for d in jsonl(f"{root}/quoted_verses.jsonl")}
    span_out = {}
    for folder in args.spans:
        for f in sorted(glob.glob(f"{folder}/*.jsonl")):
            for d in jsonl(f):
                span_out[d["hadith_id"]] = d
    surah_info = {}
    for v in verses.values():
        n = v.get("surah_number")
        if n not in surah_info:
            surah_info[n] = {"surah_number": n, "surah_name_english": v.get("surah_name_english") or "",
                             "surah_name_arabic": v.get("surah_name_arabic") or "", "ayah_count": 0,
                             "opening_arabic": v.get("text_arabic") or "", "opening_english": v.get("text_english") or ""}
        surah_info[n]["ayah_count"] += 1
    inputs = {}
    for f in sorted(os.listdir(f"{root}/review/inputs")):
        for d in jsonl(f"{root}/review/inputs/{f}"):
            inputs[d["hadith_id"]] = d

    reviews = {}
    for f in sorted(os.listdir(f"{root}/review/outputs")):
        for o in jsonl(f"{root}/review/outputs/{f}"):
            reviews[o["hadith_id"]] = o
    order = list(reviews) + [h for h in span_out if h not in reviews]
    overrides = json.load(open(args.link_overrides)) if args.link_overrides else {}
    # Verses (or "surah:N") a narration must not be tied to at all: the only thing pointing at
    # them was the translator's English (a range like "2:255-257", a surah in parentheses).
    blocks = defaultdict(set)
    for key, o in overrides.items():
        if o.get("decision") == "block" or o.get("also_block"):
            h_, k_ = key.rsplit("|", 1)
            blocks[h_].add(k_)

    out_path = f"{root}/{args.out}.jsonl"
    links_path = f"{root}/verse_links{args.out[len('insights'):] if args.out.startswith('insights') else ''}.jsonl"
    stats = defaultdict(int)
    with open(out_path, "w") as out, open(links_path, "w") as vl_out:
        for hid in order:
            o = reviews.get(hid, {"hadith_id": hid, "links": []})
            if hid in reviews:
                stats["reviewed"] += 1
            h = hadith.get(hid, {})
            sp = span_out.get(hid)
            if sp and sp.get("text_hash") != text_hash(h):
                stats["spans_stale_text_changed"] += 1
                sp = None
            kept = [ln for ln in o["links"] if ln.get("keep") and ln["verse_key"] in verses]
            if sp:
                have = {ln["verse_key"] for ln in kept}
                for nl in sp.get("new_links", []):
                    if nl.get("kind") in KIND_ORDER and nl["verse_key"] in verses and nl["verse_key"] not in have:
                        kept.append({"verse_key": nl["verse_key"], "keep": True, "kind": nl["kind"],
                                     "reason_en": nl.get("reason_en", ""), "reason_ar": nl.get("reason_ar", ""),
                                     "added": True, "from_spans": True})
                        have.add(nl["verse_key"])
                        stats["links_added_by_spans"] += 1
            # A re-judged "same teaching" link: kept, moved to the verse that makes the point, or
            # hidden. Its loose phrases (an echo or a story) for the old verse go with it, so a
            # hidden link does not come back as a "mention"; a quotation or a verse number stays.
            blocked = blocks.get(hid, set())
            dropped_keys = set(blocked)
            if overrides:
                have = {ln["verse_key"] for ln in kept}
                rejudged = []
                for ln in kept:
                    o = overrides.get(f"{hid}|{ln['verse_key']}")
                    if o and o.get("kind", "theme") != ln.get("kind"):
                        o = None
                    # A blocked verse loses its link, unless the link is being moved off it.
                    if ln["verse_key"] in blocked and not (o and o["decision"] == "move"):
                        stats["links_blocked"] += 1
                        continue
                    if o and o["decision"] == "keep" and o.get("reason_en"):
                        ln = dict(ln, reason_en=o["reason_en"], reason_ar=o.get("reason_ar", ""))
                    if not o or o["decision"] == "keep":
                        rejudged.append(ln)
                        continue
                    stats[f"{ln.get('kind')}_{o['decision']}"] += 1
                    if o["decision"] == "theme":
                        # Makes the verse's own point but draws no ruling from it.
                        rejudged.append(dict(ln, kind="theme", reason_en=o.get("reason_en", ""),
                                             reason_ar=o.get("reason_ar", ""), relabelled_from=ln.get("kind")))
                        continue
                    dropped_keys.add(ln["verse_key"])
                    if o["decision"] == "move" and o["verse"] in verses and o["verse"] not in have:
                        have.add(o["verse"])
                        rejudged.append(dict(ln, verse_key=o["verse"], reason_en=o.get("reason_en", ""),
                                             reason_ar=o.get("reason_ar", ""), moved_from=ln["verse_key"]))
                kept = rejudged
            shown_spans = []
            if sp:
                for x in sp.get("spans", []):
                    pos = place(h.get(x["field"]) or "", x)
                    if not pos:
                        stats["spans_unplaced"] += 1
                        continue
                    shown = not (x.get("kind") in HIDDEN_WHEN_MEDIUM and x.get("confidence") != "high")
                    if shown and x.get("kind") in HIDDEN_WHEN_MEDIUM and set(expand_target(x["target"])) & dropped_keys:
                        shown = False
                        stats["spans_hidden_with_their_link"] += 1
                    keys = [k for k in expand_target(x["target"]) if k not in blocked]
                    if shown and ((x["target"].startswith("surah:") and x["target"] in blocked)
                                  or (not x["target"].startswith("surah:") and not keys)):
                        shown = False
                        stats["spans_blocked"] += 1
                    shown_spans.append({
                        "verse_key": keys[0] if keys else "", "target": x["target"],
                        "surah": int(x["target"][6:]) if x["target"].startswith("surah:") else None,
                        "source": "span", "kind": x.get("kind"), "confidence": x.get("confidence"),
                        "shown": shown, "field": x["field"], "start": pos[0], "end": pos[1],
                        "text": (h.get(x["field"]) or "")[pos[0]:pos[1]], "also": x.get("also") or []})
                    stats["spans_shown" if shown else "spans_hidden"] += 1
            shown_spans = resolve_overlaps(shown_spans, h, stats)
            if args.mentions:
                # A verse the narration visibly quotes, cites or echoes, which no reviewed link
                # covers, still belongs in the Tafsir tab: underlined, filterable, and then
                # absent from the tab was a contradiction (266 narrations showed Tafsir 0).
                have = {ln["verse_key"] for ln in kept}
                for x in shown_spans:
                    if not x["shown"] or x.get("surah"):
                        continue
                    for k in expand_target(x["target"]):
                        if k in verses and k not in have and k not in blocked:
                            kept.append(dict(mention_reason(k, shown_spans), verse_key=k, keep=True,
                                             kind="mention", added=True))
                            have.add(k)
                            stats["links_added_as_mentions"] += 1
            if not kept and not any(x["shown"] for x in shown_spans):
                stats["no_links"] += 1
                continue
            # Where each verse is first quoted in the narration, so quoted verses read
            # in the order the narration recites them.
            first_at = {}
            for q in quoted.get(hid, []):
                pos = q["start"] if q["field"] == "arabic" else 10**6 + q["start"]
                for k in [q["verse_key"]] + q.get("also_matches", []):
                    first_at[k] = min(first_at.get(k, 10**9), pos)

            def verse_number(vk):
                s_, a_ = vk.split(":")
                return int(s_) * 1000 + int(a_)

            kept.sort(key=lambda ln: (
                KIND_ORDER.get(ln.get("kind"), 9),
                first_at.get(ln["verse_key"], 10**9),
                -((live.get((hid, ln["verse_key"])) or {}).get("combined_score") or 0),
                verse_number(ln["verse_key"])))
            kept_keys = [ln["verse_key"] for ln in kept]

            # Where the narration's own text quotes or cites a kept verse: from the span
            # pass when it read this narration, else from quoted_verses.py.
            spans = shown_spans
            for q in ([] if sp else quoted.get(hid, [])):
                target = q["verse_key"] if q["verse_key"] in kept_keys else next(
                    (k for k in q.get("also_matches", []) if k in kept_keys), None)
                if not target:
                    continue
                span = {"verse_key": target, "source": q["source"], "field": q["field"],
                        "start": q["start"], "end": q["end"], "text": q["text"]}
                spans.append(span)
                if q.get("quoted_english"):
                    qe = q["quoted_english"]
                    spans.append({"verse_key": target, "source": "reference_quote", "field": "english",
                                  "start": qe["start"], "end": qe["end"], "text": qe["text"]})

            candidates = []
            for rank, ln in enumerate(kept):
                vk = ln["verse_key"]
                v = verses[vk]
                lv = live.get((hid, vk)) or {}
                english, arabic = S.choose(vk, v.get("text_arabic") or "", tafsir.get(vk, []),
                                           lv.get("tafsir_snippets"))
                chosen = english + ([arabic] if arabic else [])
                snips = [snippet_record(s, i) for i, s in enumerate(chosen)]
                stats["links"] += 1
                stats[f"kind_{ln.get('kind')}"] += 1
                stats["added" if ln.get("added") else "kept_candidate"] += 1
                if not english:
                    stats["links_without_english_tafsir"] += 1
                stats["snippets"] += len(snips)
                candidates.append({
                    "verse_key": vk,
                    "surah_number": v.get("surah_number"),
                    "ayah_number": v.get("ayah_number"),
                    "surah_name_english": v.get("surah_name_english") or "",
                    "surah_name_arabic": v.get("surah_name_arabic") or "",
                    "text_arabic": v.get("text_arabic") or "",
                    "text_english": v.get("text_english") or "",
                    "kind": ln.get("kind"),
                    "reason": ln.get("reason_en", "").strip(),
                    "reason_ar": ln.get("reason_ar", "").strip(),
                    "quoted": any(x["verse_key"] == vk for x in spans if x.get("shown", True)),
                    "rank": rank,
                    "combined_score": float(len(kept) - rank),
                    "tafsir_snippets": snips,
                })
            cand_keys = {c["verse_key"] for c in candidates}
            span_keys, span_surahs = [], []
            for x in spans:
                if not x.get("shown", True):
                    continue
                if x.get("surah"):
                    span_surahs.append(x["surah"])
                for k in expand_target(x.get("target") or x["verse_key"]):
                    if k in verses and k not in span_keys and k not in blocked:
                        span_keys.append(k)
            doc = {
                "hadith_id": hid,
                "hadith_book": h.get("book") or "",
                "hadith_chapter": re.sub(r"<[^>]+>", "", h.get("chapter") or ""),
                "candidate_count": len(candidates),
                "top_verse_keys": kept_keys,
                "quotes": with_occurrence(spans, h),
                "candidates": candidates,
                "generated_at": args.generated_at,
                "version": "v3" if sp else "v2",
            }
            if sp:
                # What a clicked phrase needs that the candidates do not carry.
                doc["span_verse_keys"] = span_keys
                doc["span_surahs"] = sorted(set(span_surahs))
                doc["span_verses"] = [verse_card(verses[k]) for k in span_keys if k not in cand_keys]
                doc["surahs"] = [surah_info[n] for n in sorted(set(span_surahs)) if n in surah_info]
                doc["text_hash"] = sp["text_hash"]
            out.write(json.dumps(doc, ensure_ascii=False) + "\n")
            stats["docs"] += 1
            stats["docs_with_spans" if sp else "docs_without_spans"] += 1

            # One record per verse (or surah) and narration, for a verse page.
            by_target = defaultdict(lambda: {"span_kinds": set(), "phrases": [], "shown": False})
            for x in spans:
                keys = [f"surah:{x['surah']}"] if x.get("surah") else (expand_target(x.get("target") or x["verse_key"]) or [x["verse_key"]])
                for k in keys:
                    if k in blocked:
                        continue
                    r = by_target[k]
                    r["span_kinds"].add(x.get("kind") or ("quote" if x.get("source") == "arabic_quote" else "number"))
                    r["shown"] = r["shown"] or x.get("shown", True)
                    r["phrases"].append({"field": x["field"], "text": x["text"], "kind": x.get("kind"),
                                         "confidence": x.get("confidence"), "shown": x.get("shown", True)})
            for c in candidates:
                by_target[c["verse_key"]]["shown"] = True
            for k, r in by_target.items():
                c = next((c for c in candidates if c["verse_key"] == k), None)
                v = verses.get(k) or {}
                sn = int(k[6:]) if k.startswith("surah:") else v.get("surah_number")
                vl_out.write(json.dumps({
                    "doc_id": f"{k}|{hid}", "verse_key": "" if k.startswith("surah:") else k,
                    "surah_number": sn, "ayah_number": v.get("ayah_number"),
                    "hadith_id": hid, "hadith_book": h.get("book") or "",
                    "link_kind": (c or {}).get("kind"), "reason": (c or {}).get("reason", ""),
                    "reason_ar": (c or {}).get("reason_ar", ""),
                    "span_kinds": sorted(r["span_kinds"]), "phrases": r["phrases"], "shown": r["shown"],
                    "generated_at": args.generated_at}, ensure_ascii=False) + "\n")
                stats["verse_link_records"] += 1
    with open(f"{root}/{args.out}_mapping.json", "w") as m:
        json.dump(MAPPING, m, indent=1)
    with open(links_path.replace(".jsonl", "_mapping.json"), "w") as m:
        json.dump(VERSE_LINKS_MAPPING, m, indent=1)
    for k in sorted(stats):
        print(f"{k}: {stats[k]}")
    print(f"wrote {out_path} and {links_path}")


if __name__ == "__main__":
    main()
