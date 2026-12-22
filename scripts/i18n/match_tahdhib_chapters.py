#!/usr/bin/env python3
"""Arabic chapter titles for Tahdhīb al-Aḥkām, found by locating its narrations in the printed text.

match_chapters_by_matn.py's method (probe each narration's matn in the OpenITI text, let a
chapter's narrations vote for the bāb they sit in) with two changes this book needs:

* OpenITI's Tahdhīb marks every narration as a "### $" heading line and its abwāb at both
  "### |" and "### ||", so a bāb runs on through its narrations to the next bāb heading.
* Tahdhīb repeats chapter names (باب الزيادات closes many kutub), so a chapter is keyed by
  its kitāb (part) and name together, never by the name alone.

The printed heading often runs on into al-Mufīd's Muqniʿa text that al-Ṭūsī comments on
(«باب ... قال الشيخ أيده الله ...»); only the bāb title is kept.

    python3 scripts/i18n/match_tahdhib_chapters.py --es-host http://localhost:9202 \
        --index tahdhib_staging_20261217 --source <OpenITI file> --out <json>
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from match_chapters_by_matn import flatten, PROBE_AT, PROBE_LEN, MIN_TEXT  # noqa: E402


def squash(text):
    """flatten() with the spaces gone: Thaqalayn writes «و روي» and sometimes «ع ل ي» where the
    printing has «وروي» and «علي», and a space must not decide whether a narration is found."""
    return flatten(text).replace(" ", "")
import urllib.request  # noqa: E402


def segments(path):
    found, heading, body = [], None, []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("### |"):
            if heading is not None:
                found.append((heading, " ".join(body)))
            heading = re.sub(r"^\s*#+\s*\|+\s*", "", line).strip()
            body = []
            # A short bāb's first narration is often printed on the heading line itself:
            # "باب صلاة الشكر * (418) * 1 - محمد بن يعقوب ...". It belongs to the body.
            first = re.search(r"\(\d+\)\s*\*?\s*\d+\s*-?\s", heading)
            if first:
                body.append(heading[first.start():])
                heading = heading[:first.start()].strip()
        elif heading is not None:
            body.append(re.sub(r"^### \$\s*", "", line))
    if heading is not None:
        found.append((heading, " ".join(body)))
    return [(h, squash(b)) for h, b in found if h.strip()]


def tidy(heading):
    text = re.sub(r"\bms\d+\b|\*", " ", heading)
    text = re.sub(r"^[^ء-ي]*", "", text)           # leading numbers, dashes, marks
    text = re.split(r"\s(?:قال|وقال)\s+(?:الشيخ|محمد بن الحسن)|[:(«]|\.\.\.", text)[0]
    text = re.sub(r"[()\[\]]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def narrations(es_host, index):
    body = {"size": 1000, "_source": ["chapter", "part", "arabic"], "query": {"match_all": {}}}
    url = f"{es_host}/{index}/_search?scroll=5m"
    while True:
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        page = json.load(urllib.request.urlopen(req, timeout=120))
        if not page["hits"]["hits"]:
            return
        for hit in page["hits"]["hits"]:
            yield hit["_id"], hit["_source"]
        url, body = f"{es_host}/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", required=True)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--short-from", type=Path,
                    help="a second OpenITI edition whose headings stop at the bāb title; where one of "
                         "them starts the matched heading word for word, the title is cut to its length")
    args = ap.parse_args()
    bodies = segments(args.source)
    print(f"  {len(bodies)} bāb segments in the source")
    votes, members, probed, voted = defaultdict(Counter), defaultdict(list), 0, set()
    for hid, record in narrations(args.es_host, args.index):
        key = f"{record.get('part', '')}\t{record.get('chapter', '')}"
        members[key].append(hid)
        text = squash(record.get("arabic", ""))
        if len(text) < MIN_TEXT * 0.8:
            continue
        hits = Counter()
        for fraction in PROBE_AT:
            start = int(len(text) * fraction)
            probe = text[start:start + PROBE_LEN]
            if len(probe) < 30:
                continue
            for i, (_, body) in enumerate(bodies):
                if probe in body:
                    hits[i] += 1
        # Al-Ṭūsī repeats narrations (a kitāb's closing الزيادات gathers many again), so a
        # narration votes for every bāb it is printed in, not the first: the bāb that holds
        # all of a chapter's narrations then wins over one that holds only some.
        places = [i for i, n in hits.items() if n >= 2]
        if places:
            probed += 1
            voted.add(hid)
            for i in places:
                votes[key][i] += 1
    matched, weak = {}, []
    for key in members:
        counter = votes.get(key)
        if not counter:
            weak.append((key, "no narration found in the source"))
            continue
        i, count = counter.most_common(1)[0]
        voters = sum(1 for hid in members[key] if hid in voted)
        if count * 2 > voters and (len(counter) == 1 or counter.most_common(2)[1][1] < count):
            matched[key] = {"chapter_ar": tidy(bodies[i][0]), "raw": bodies[i][0][:200],
                            "votes": count, "of": voters, "narrations": len(members[key])}
        else:
            weak.append((key, f"no majority {dict(counter)}"))
    if args.short_from:
        shorts = [flatten(tidy(h)).split() for h, _ in segments(args.short_from)]
        shorts = [w for w in shorts if len(w) >= 2]
        for value in matched.values():
            words = value["chapter_ar"].split()
            folded = flatten(value["chapter_ar"]).split()
            fits = [len(w) for w in shorts if folded[:len(w)] == w and len(flatten(" ".join(words[:len(w)])).split()) == len(w)]
            if fits and max(fits) < len(words):
                value["chapter_ar"] = " ".join(words[:max(fits)])
    print(f"  probed {probed} narrations; {len(members)} chapters; matched {len(matched)}; unmatched {len(weak)}")
    for key, why in weak:
        print("   unmatched:", key.replace("\t", " / "), "-", why)
    args.out.write_text(json.dumps({"matched": matched, "members": members}, ensure_ascii=False, indent=1) + "\n")
    print(f"  written: {args.out}")


if __name__ == "__main__":
    main()
