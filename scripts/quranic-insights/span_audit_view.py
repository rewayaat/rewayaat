#!/usr/bin/env python3
"""Print a span-pass batch for a human audit: each span in context, the verse it names,
the proposed verses the agent rejected, and the new links.

    python3 scripts/quranic-insights/span_audit_view.py <input.jsonl> <output.jsonl> [--only-books X,Y]
"""
import json
import os
import sys

QURAN = os.environ.get("QURAN_JSONL", "tmp/qlight-v2/sources/quran.jsonl")


def nth(hay, needle, n):
    i = -1
    for _ in range(n):
        i = hay.find(needle, i + 1)
        if i < 0:
            return -1
    return i


def main():
    inp = {json.loads(l)["hadith_id"]: json.loads(l) for l in open(sys.argv[1]) if l.strip()}
    out = [json.loads(l) for l in open(sys.argv[2]) if l.strip()]
    verses = {}
    for line in open(QURAN):
        v = json.loads(line)
        verses[v["_id"]] = v
    for o in out:
        r = inp[o["hadith_id"]]
        print(f"\n=== {o['hadith_id']}  [{r['book']}]")
        for sp in o["spans"]:
            src = r.get(sp["field"]) or ""
            i = nth(src, sp["text"], sp.get("occurrence") or 1)
            ctx = src[max(0, i - 50):i].replace("\n", " ") + "⟦" + sp["text"] + "⟧" + src[i + len(sp["text"]):i + len(sp["text"]) + 30].replace("\n", " ")
            t = sp["target"]
            ve = (verses.get(t.split("-")[0]) or {}).get("text_english", "") if not t.startswith("surah") else ""
            print(f"  {sp['field'][:2]} {sp['kind']:13} {sp['confidence']:6} {t:10} {ctx[:200]}")
            if ve:
                print(f"  {'':34} V: {ve[:120]}")
        rej = [d["verse_key"] for d in o["verses"] if not d["in_text"]]
        if rej:
            print("  not in text:", ", ".join(f"{k}({(next((c for c in r['verses'] if c['verse_key'] == k), {}) or {}).get('reviewed') or 'cand'})" for k in rej))
        for s in o["surahs"]:
            if not s["in_text"]:
                print("  surah rejected:", s["surah"])
        for ln in o["new_links"]:
            print(f"  NEW LINK {ln['verse_key']} {ln['kind']}: {ln['reason_en']}")
            print(f"                 {ln['reason_ar']}")


if __name__ == "__main__":
    main()
