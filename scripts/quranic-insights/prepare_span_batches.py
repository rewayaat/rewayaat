#!/usr/bin/env python3
"""Build the span-pass batches: every narration that may point at the Qur'an, with the
verses and surahs each detector proposes for it.

A narration is in the pass when any of these holds:
  * quoted_verses.py found a quote or an English citation;
  * the link review kept a verse for it (all of them: about one in eight linked narrations
    with no shared wording still has a phrase worth linking, per the 2026-11-27 blind read);
  * verse_mentions.py found a lead-in quote, a surah, a named verse, a spelled-out
    reference, a chapter title, or an echo;
  * its text carries a Qur'an-specific marker (سورة، الآية، القرآن، نزلت، قرأ، "verse", "Surah").

Batches are sized by text, not by count, so a batch of long narrations is not a wall.

    python3 scripts/quranic-insights/prepare_span_batches.py --root tmp/qlight-v2
        # writes tmp/qlight-v2/spans/inputs/batch_NNNN.jsonl
    python3 scripts/quranic-insights/prepare_span_batches.py --root tmp/qlight-v2 --pilot 120
        # writes a stratified pilot to tmp/qlight-v2/spans/pilot-inputs/ instead

    # later: only what is new or whose text changed since a finished run
    python3 scripts/quranic-insights/prepare_span_batches.py --root tmp/qlight-v2 \
        --skip-done tmp/qlight-v2/spans/outputs --out tmp/qlight-v2/spans/inputs-<date>
"""

import argparse
import hashlib
import json
import os
import random
import re
from collections import Counter, defaultdict

BATCH_CHARS = 60000
BATCH_MAX = 70
MAX_VERSES = 24        # a narration that recites a whole passage still gets every verse up to this

DIA = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ‌-‏]")
MARK_EN = re.compile(r"\b(?:verses?|[aā]y[aā][th]|s[uū]ra[ht]?|qur['’]?[aā]n|koran)\b", re.I)
MARK_AR = [re.compile(p) for p in (
    r"(?:^|[\s«(\[])(?:ال|ب|بال|و|ف)?[آا]ي(?:ة|ه|ات)(?![ء-ي])",
    r"(?:^|\s)(?:ال|ب|بال|و|ف|ل)?سور(?:ة|ه)(?![ء-ي])",
    r"(?:^|\s)(?:ال|ب|بال|و|ف|لل)?قرآن",
    r"(?:^|\s)(?:ف|و)?(?:قرأ|يقرأ|قرأت|اقرأ|تلا|يتلو)(?![ء-ي])",
    r"(?:^|\s)(?:ف|و)?(?:نزلت|أنزل الله)(?![ء-ي])",
    r"[﴿﴾]")]


def jsonl(path):
    with open(path) as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def text_hash(h):
    raw = "\x1f".join([h.get("arabic") or "", h.get("english") or "", h.get("chapter") or ""])
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def expand(target):
    """'2:255' → ['2:255']; '21:52-58' → each verse; 'surah:112' → []."""
    if target.startswith("surah:"):
        return []
    m = re.fullmatch(r"(\d+):(\d+)(?:-(\d+))?", target)
    if not m:
        return []
    a, b = int(m[2]), int(m[3] or m[2])
    return [f"{m[1]}:{i}" for i in range(a, min(b, a + 7) + 1)]


def build(root):
    verses = {v["_id"]: v for v in jsonl(f"{root}/sources/quran.jsonl")}
    surah_names = {}
    for v in verses.values():
        surah_names.setdefault(v["surah_number"], (v.get("surah_name_english") or "", v.get("surah_name_arabic") or ""))
    hadith = {h["_id"]: h for h in jsonl(f"{root}/sources/hadith.jsonl")}
    quoted = {d["hadith_id"]: d["quotes"] for d in jsonl(f"{root}/quoted_verses.jsonl")}
    mentions = {d["hadith_id"]: d["mentions"] for d in jsonl(f"{root}/verse_mentions.jsonl")}
    linked = {}
    for d in jsonl(f"{root}/insights_v2.jsonl"):
        linked[d["hadith_id"]] = {c["verse_key"]: c for c in d["candidates"]}

    records = []
    why = Counter()
    for hid, h in hadith.items():
        ar, en = h.get("arabic") or "", h.get("english") or ""
        plain = DIA.sub("", ar.translate({ord("ی"): "ي", ord("ک"): "ك"}))
        sources = set()
        sig = defaultdict(list)          # verse_key → signals
        surahs = defaultdict(list)       # surah number → signals
        for q in quoted.get(hid, []):
            sources.add("quoted")
            label = {"arabic_quote": "the Arabic quotes", "reference": "the English cites it as",
                     "reference_quote": "the English quotes"}.get(q["source"], q["source"])
            sig[q["verse_key"]].append(f"{label}: «{q['text'][:160]}»")
            for k in q.get("also_matches", [])[:3]:
                sig[k].append(f"the same words are also in this verse: «{q['text'][:80]}»")
        for vk, c in linked.get(hid, {}).items():
            sources.add("linked")
            sig[vk].append(f"reviewed link ({c.get('kind')}): {c.get('reason')}")
        for m in mentions.get(hid, []):
            sources.add(m["source"])
            where = "" if m["field"] == "arabic" else f" ({m['field']})"
            for t in m["targets"]:
                if t.startswith("surah:"):
                    n = t.split(":")[1]
                    for part in re.split(r"[,]", n):
                        if "-" in part:
                            a, b = map(int, part.split("-"))
                            for x in range(a, b + 1):
                                surahs[x].append(f"{m['source']}{where}: «{m['text'][:120]}»")
                        else:
                            surahs[int(part)].append(f"{m['source']}{where}: «{m['text'][:120]}»")
                else:
                    for k in expand(t):
                        tag = "ambiguous " if m.get("ambiguous") else ""
                        sig[k].append(f"{tag}{m['source']}{where}: «{m['text'][:120]}»")
        if MARK_EN.search(en) or any(r.search(plain) for r in MARK_AR):
            sources.add("marker")
        if not sources:
            continue
        for s in sources:
            why[s] += 1
        cand = []
        for vk in sorted(sig, key=lambda k: (k not in linked.get(hid, {}), -len(sig[k]))):
            if vk not in verses:
                continue
            v = verses[vk]
            cand.append({"verse_key": vk, "verse_ar": v.get("text_arabic") or "",
                         "verse_en": v.get("text_english") or "",
                         "reviewed": (linked.get(hid, {}).get(vk) or {}).get("kind"),
                         "signals": sig[vk][:4]})
            if len(cand) >= MAX_VERSES:
                break
        records.append({
            "hadith_id": hid, "book": h.get("book") or "", "text_hash": text_hash(h),
            "chapter": h.get("chapter") or "", "arabic": ar, "english": en,
            "verses": cand,
            "surahs": [{"surah": n, "name_en": surah_names[n][0], "name_ar": surah_names[n][1],
                        "signals": s[:3]} for n, s in sorted(surahs.items()) if n in surah_names],
            "_sources": sorted(sources),
        })
    return records, why


def size(r):
    return len(r["arabic"]) + len(r["english"]) + len(r["chapter"]) + sum(
        len(c["verse_ar"]) + len(c["verse_en"]) + sum(map(len, c["signals"])) for c in r["verses"])


def write_batches(records, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    batches, cur, cur_size = [], [], 0
    for r in records:
        s = size(r)
        if cur and (cur_size + s > BATCH_CHARS or len(cur) >= BATCH_MAX):
            batches.append(cur)
            cur, cur_size = [], 0
        cur.append(r)
        cur_size += s
    if cur:
        batches.append(cur)
    for i, b in enumerate(batches, 1):
        with open(os.path.join(out_dir, f"batch_{i:04d}.jsonl"), "w") as f:
            for r in b:
                f.write(json.dumps({k: v for k, v in r.items() if not k.startswith("_")}, ensure_ascii=False) + "\n")
    return batches


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="tmp/qlight-v2")
    ap.add_argument("--pilot", type=int, default=0, help="write a stratified pilot of about this many narrations")
    ap.add_argument("--skip-done", action="append", default=[],
                    help="output folder of an earlier run: narrations it did, with the same text_hash, are left out")
    ap.add_argument("--out", help="inputs folder (default <root>/spans/inputs)")
    args = ap.parse_args()
    records, why = build(args.root)
    if args.skip_done:
        done = {}
        for folder in args.skip_done:
            for f in sorted(os.listdir(folder)):
                if f.endswith(".jsonl"):
                    for d in jsonl(os.path.join(folder, f)):
                        done[d["hadith_id"]] = d.get("text_hash")
        before = len(records)
        records = [r for r in records if done.get(r["hadith_id"]) != r["text_hash"]]
        print(f"skipping {before - len(records)} narrations already done with the same text")
    print(f"{len(records)} narrations in the pass; by source: {dict(why.most_common())}")
    if args.pilot:
        rnd = random.Random(20261127)
        by_book, by_source = defaultdict(list), defaultdict(list)
        for r in records:
            by_book[r["book"]].append(r)
            for s in r["_sources"]:
                by_source[s].append(r)
        pick = {}
        for b, rs in by_book.items():                      # every book
            for r in rnd.sample(rs, min(2, len(rs))):
                pick[r["hadith_id"]] = r
        for s, rs in by_source.items():                    # every detector
            for r in rnd.sample(rs, min(3, len(rs))):
                pick[r["hadith_id"]] = r
        rest = [r for r in records if r["hadith_id"] not in pick]
        for r in rnd.sample(rest, max(0, args.pilot - len(pick))):
            pick[r["hadith_id"]] = r
        sel = list(pick.values())
        rnd.shuffle(sel)
        batches = write_batches(sel, f"{args.root}/spans/pilot-inputs")
        print(f"pilot: {len(sel)} narrations in {len(batches)} batches; books {len({r['book'] for r in sel})}")
    else:
        rnd = random.Random(1)
        rnd.shuffle(records)          # mix books and lengths across batches
        out_dir = args.out or f"{args.root}/spans/inputs"
        if os.path.isdir(out_dir) and os.listdir(out_dir):
            raise SystemExit(f"{out_dir} is not empty; batch names would collide with a run's outputs")
        batches = write_batches(records, out_dir)
        print(f"{len(batches)} batches")


if __name__ == "__main__":
    main()
