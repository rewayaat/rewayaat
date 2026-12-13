#!/usr/bin/env python3
"""Score a narrator index against the rijāl audits: the top 50 (2026-12-10), and with
`--audit blind` the 100 men outside them read blind on 2026-12-13.

The audit read 2,317 teacher and student rows on the fifty most-cited narrators, and a blind
second reading confirmed 70 of its serious findings. `expected.json` holds those findings as
checks a machine can run: a row that should be gone, a row that should be there, a direction,
two pages that are one man, a madhhab the overview should carry. `keep.json` holds every
linked row on those fifty pages that no finding objects to, frozen from the index that was
live when the audit ran. A fix has to clear findings without losing those.

A row the chains print side by side but the dates rule out is to be flagged, not deleted
(decided 2026-12-11), so where a finding is of that kind (`flag_ok`) a flagged row passes.

Usage:
    python3 scripts/narrators/rijal_audit/score.py --index rewayaat_narrators_20261207
    python3 scripts/narrators/rijal_audit/score.py --index NEW --site http://localhost:8092 -v
    python3 scripts/narrators/rijal_audit/score.py --freeze-keep --index rewayaat_narrators_20261207
"""
import argparse
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SIDES = {"from": ("narrated_from", "chain_from"), "to": ("narrated_to", "chain_to")}
# The mark batch 2 puts on a row the chain prints but the dates rule out. Not
# «unconfirmed»: that only says a book index names the pair and no chain does, and the
# ṭarīq rows the audit objected to already carry it.
FLAGS = ("date_doubt", "place_doubt", "era_doubt", "chain_doubt")
# All three draw the same doubt mark and title on the page (narrator.html, chains__row--doubt).
# So does an index row the chains here always hold with a man between them (unconfirmed with
# apart_in), and it is folded away under «a book's index names, not found in the chains here».


# Which audit to score: its findings, its pages, its frozen right rows. The blind audit's
# right rows are every linked row its findings do not object to, so a lost one is to be
# read, not assumed a regression: its first readers doubted about a fifth of rows they
# could decide, and only the serious findings had a second reading.
AUDITS = {
    "top50": ("expected.json", "top50.json", "keep.json"),
    "blind": ("expected_blind.json", "sample_blind.json", "keep_blind.json"),
}


def is_flagged(row):
    return any(row.get(f) for f in FLAGS) or bool(row.get("unconfirmed") and row.get("apart_in"))


def fetch(es, index, ids):
    body = json.dumps({"ids": sorted(set(ids))}).encode()
    req = urllib.request.Request(f"{es}/{index}/_mget", body, {"content-type": "application/json"})
    docs = json.load(urllib.request.urlopen(req, timeout=120))["docs"]
    return {d["_id"]: d.get("_source") for d in docs if d.get("found")}


def fold(s):
    s = re.sub(r"[ً-ْٰـ]", "", s or "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        s = s.replace(a, b)
    return " ".join(s.split())


class Index:
    def __init__(self, es, index, ids):
        self.docs = fetch(es, index, ids)
        missing = [i for i in set(ids) if i not in self.docs]
        self.gone = set(missing)

    def where(self, pid):
        """The page a man is served on now: his own, or the one he was moved to."""
        seen = set()
        while pid in self.docs and self.docs[pid].get("moved_to") and pid not in seen:
            seen.add(pid)
            pid = self.docs[pid]["moved_to"]
        return pid

    def rows(self, page, side):
        doc = self.docs.get(self.where(page)) or {}
        for field in SIDES[side]:
            for row in doc.get(field) or []:
                yield row

    def linked(self, page, side, other):
        """His rows on that side naming the other man (wherever the other now lives)."""
        target = self.where(other)
        return [r for r in self.rows(page, side)
                if r.get("person_id") and self.where(r["person_id"]) == target]


def count(rows):
    ids = set()
    for r in rows:
        ids.update(r.get("narration_ids") or [])
    return len(ids)


def flagged(rows):
    return rows and all(is_flagged(r) for r in rows)


def check(ix, a, site):
    k = a["kind"]
    if k == "row":
        rows = ix.linked(a["page"], a["side"], a["other"])
        n = count(rows)
        e = a["expect"]
        if e == "absent":
            return not rows or (a.get("flag_ok") and flagged(rows)), f"{len(rows)} rows, {n} narrations"
        if e == "present":
            return bool(rows), f"{len(rows)} rows"
        if e == "at_most":
            return n <= a["n"], f"{n} narrations (at most {a['n']})"
        if e == "at_least":
            return n >= a["n"], f"{n} narrations (at least {a['n']})"
    if k == "one_row":
        target = ix.where(a["other"])
        own = [r.get("person_id") for r in ix.rows(a["page"], a["side"])
               if r.get("person_id") and ix.where(r["person_id"]) == target]
        return len(own) <= 1, f"{len(own)} rows: {own}"
    if k == "same_man":
        a1, a2 = a["pages"]
        return ix.where(a1) == ix.where(a2), f"{a1}->{ix.where(a1)}, {a2}->{ix.where(a2)}"
    if k == "distinct":
        a1, a2 = a["pages"]
        return ix.where(a1) != ix.where(a2), f"{a1}->{ix.where(a1)}, {a2}->{ix.where(a2)}"
    if k == "sect":
        doc = ix.docs.get(ix.where(a["page"])) or {}
        flags = json.dumps(doc.get("sect_flags") or [], ensure_ascii=False)
        return a["contains"] in flags, flags[:80]
    if k == "entry_absent":
        doc = ix.docs.get(ix.where(a["page"])) or {}
        held = {e.get("source_key") for e in doc.get("entries") or []}
        left = [e for e in a["entries"] if e in held]
        return not left, f"still held: {left}" if left else "gone"
    if k == "name_absent":
        doc = ix.docs.get(ix.where(a["page"])) or {}
        names = {fold(n) for n in doc.get("names_ar") or []}
        return fold(a["name"]) not in names, ""
    if k == "unidentified_absent":
        left = []
        for side in SIDES:
            for r in ix.rows(a["page"], side):
                if not r.get("person_id"):
                    text = fold(r.get("name_ar") or r.get("name") or "")
                    left += [n for n in a["names"] if fold(n) in text]
        return not left, f"still unidentified: {sorted(set(left))}" if left else "gone"
    if k == "heading_not":
        doc = ix.docs.get(ix.where(a["page"])) or {}
        return fold(doc.get("display_ar")) != fold(a["heading"]), doc.get("display_ar", "")
    if k == "page_count_zero":
        if not site:
            return None, "needs --site"
        html = urllib.request.urlopen(f"{site}/narrator/{a['page']}", timeout=60).read().decode()
        m = re.search(r'corpus-band__count"[^>]*>([^<]+)<', html)
        return bool(m) and m.group(1).strip() in ("0", "٠"), m.group(1) if m else "no band"
    if k == "chain_count_at_most":
        doc = ix.docs.get(ix.where(a["page"])) or {}
        n = doc.get("chain_count") or 0
        return n <= a["n"], f"{n} narrations (at most {a['n']})"
    if k == "grade_absent":
        doc = ix.docs.get(ix.where(a["page"])) or {}
        held = [v for v in doc.get("verdicts") or [] if v.get("grade") == a["grade"] and v.get("stated")]
        return not held, f"still graded by {[v.get('source_key') for v in held]}" if held else "gone"
    if k == "manual":
        return None, a.get("note", "")
    return None, f"unknown kind {k}"


def freeze_keep(ix, expected, pages):
    objected = {(a["page"], a["side"], a["other"]) for a in expected
                if a["kind"] == "row" and a["expect"] in ("absent", "at_most")}
    keep = []
    for page in pages:
        for side in SIDES:
            for r in ix.rows(page, side):
                other = r.get("person_id")
                if other and (page, side, other) not in objected:
                    keep.append({"page": page, "side": side, "other": other})
    uniq = {json.dumps(k, sort_keys=True) for k in keep}
    return [json.loads(k) for k in sorted(uniq)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--es", default="http://localhost:9202")
    p.add_argument("--index", required=True)
    p.add_argument("--site", help="a running app, for the page-level checks")
    p.add_argument("--freeze-keep", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--audit", choices=sorted(AUDITS), default="top50",
                   help="top50: the 2026-12-10 audit; blind: the 100 men outside it, 2026-12-13")
    args = p.parse_args()

    expected_file, pages_file, keep_file = AUDITS[args.audit]
    expected = json.load(open(os.path.join(HERE, expected_file)))
    pages = json.load(open(os.path.join(HERE, pages_file)))
    ids = set(pages)
    for a in expected:
        ids.update(x for x in (a.get("page"), a.get("other")) if x)
        ids.update(a.get("pages") or [])
    keep_path = os.path.join(HERE, keep_file)
    keep = [] if args.freeze_keep else json.load(open(keep_path))
    ids.update(k["other"] for k in keep)
    ix = Index(args.es, args.index, ids)
    # Every man the pages name, so a row under a retired id can be followed to the man it
    # joined, and a moved page's target.
    named = {r.get("person_id") for p in list(ix.docs) for side in SIDES
             for r in ix.rows(p, side) if r.get("person_id")}
    more = (named | {d["moved_to"] for d in ix.docs.values() if d and d.get("moved_to")}) - set(ix.docs)
    if more:
        ix.docs.update(fetch(args.es, args.index, more))
    more = {d["moved_to"] for d in ix.docs.values() if d and d.get("moved_to")} - set(ix.docs)
    if more:
        ix.docs.update(fetch(args.es, args.index, more))

    if args.freeze_keep:
        keep = freeze_keep(ix, expected, pages)
        json.dump(keep, open(keep_path, "w"), indent=0)
        print(f"froze {len(keep)} rows from {args.index}")
        return

    by_key = {}
    for a in expected:
        ok, why = check(ix, a, args.site)
        by_key.setdefault(a["key"], []).append((ok, why, a))
    passed = failed = manual = withdrawn = 0
    for key, results in by_key.items():
        oks = [r[0] for r in results]
        # A finding the books themselves answer the other way, with the reason kept beside it.
        if any(r[2].get("withdrawn") for r in results):
            withdrawn += 1
            state = "wdrn"
        elif any(o is False for o in oks):
            failed += 1
            state = "FAIL"
        elif all(o is None for o in oks):
            manual += 1
            state = "----"
        else:
            passed += 1
            state = "pass"
        if args.verbose or state == "FAIL":
            for ok, why, a in results:
                what = a.get("other") or a.get("pages") or a.get("page")
                mark = {True: "ok", False: "NO", None: "--"}[ok]
                print(f"{state} {key:12} {mark} {a['kind']:19} {a.get('side', ''):4} {what} {why}")
    lost = [k for k in keep if not ix.linked(k["page"], k["side"], k["other"])]
    print(f"\nfindings: {passed} fixed, {failed} open, {manual} to read by hand, "
          f"{withdrawn} withdrawn on the books' evidence (of {len(by_key)})")
    print(f"right rows kept: {len(keep) - len(lost)} of {len(keep)} "
          f"({100 * (len(keep) - len(lost)) / max(len(keep), 1):.1f}%)")
    if lost and args.verbose:
        for k in lost[:40]:
            print(f"  lost {k['page']} {k['side']} {k['other']}")
    sys.exit(0)


if __name__ == "__main__":
    main()
