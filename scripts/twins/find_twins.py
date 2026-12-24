#!/usr/bin/env python3
"""Find each new narration's twin among the narrations the database already holds.

    python3 -I scripts/twins/find_twins.py --new istibsar.jsonl --corpus hadith.jsonl [--corpus more.jsonl] --out twins.jsonl

The report (matn) is compared, not the chain: a run of common words in the chains would make
every report by the same men look alike. Scores are shares of three-word runs, in both
directions, so a twin that says more than the new narration is seen to say more.

  same   both directions >= 0.8, and no negation or number on one side only
  close  the new one is mostly inside the other (>= 0.6): an agent decides before anything is copied
  none   everything else, and every «مثله/نحوه» entry, which has no text of its own to compare
"""
import argparse
import collections
import json
import re
import sys

DROP = {"عليه", "عليهم", "عليهما", "السلام", "ع", "ص", "صلي", "الله", "واله", "وسلم", "اله", "عزوجل", "تعالي", "عز", "وجل", "رض"}
NUMBERS = set("واحد واحده اثنان اثنين اثنتان ثلاث ثلاثه اربع اربعه خمس خمسه ست سته سبع سبعه ثمان ثمانيه تسع تسعه عشر عشره "
              "عشرون عشرين ثلاثون ثلاثين اربعون اربعين خمسون خمسين ستون ستين سبعون سبعين ثمانون ثمانين تسعون تسعين مايه مايتان مايتين الف الفان نصف ثلث ربع سدس ثمن".split())
NEGATION = {"لا", "لم", "ليس", "ليست", "لن", "ما", "غير", "فلا", "ولا", "ولم", "فليس", "وليس"}
SAID = re.compile(r"\b(?:قال|قالا|قالوا|يقول|قلت|سالت|سالته|سيل|كتبت|كتب|ان رسول|ان علي|ان امير|انه|في الرجل|في رجل|عن رجل|عن الرجل)\b")
LIKE = re.compile(r"\b(?:مثله|نحوه|مثل ذلك|نحو ذلك|مثل ما)\b")


def norm(s):
    s = re.sub("[\u064b-\u065f\u0670\u0640]", "", s)
    s = re.sub("[أإآٱ]", "ا", s)
    s = s.translate(str.maketrans("ىیکةؤئ", "ييكهوي"))
    s = re.sub("[^\u0621-\u064a]+", " ", s)
    return re.sub(r" و (?=\S)", " و", " " + s).strip()


def matn(text):
    """The words after the chain: from the first word of speech past the last early «عن»."""
    t = norm(text)
    start = 0
    for m in SAID.finditer(t):
        start = m.start()
        if t[m.end():m.end() + 130].count(" عن ") + t[m.end():m.end() + 60].count(" حدثني ") < 2:
            break
    words = [w for w in t[start:].split() if w not in DROP]
    return words if len(words) >= 5 else [w for w in t.split() if w not in DROP][-25:]


def runs(words):
    return {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}


def diff(a, b, kind):
    x, y = collections.Counter(w for w in a if w in kind), collections.Counter(w for w in b if w in kind)
    return sum(((x - y) + (y - x)).values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", required=True)
    ap.add_argument("--corpus", action="append", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    corpus = []
    for path in a.corpus:
        for line in open(path):
            d = json.loads(line)
            if d.get("arabic"):
                w = matn(d["arabic"])
                corpus.append((d.get("_id") or d["id"], w, runs(w), d.get("book", "")))
    index, df = collections.defaultdict(list), collections.Counter()
    for c in corpus:
        df.update(c[2])
    for i, c in enumerate(corpus):
        for r in c[2]:
            if df[r] <= 300:
                index[r].append(i)
    print("corpus", len(corpus), file=sys.stderr)
    tally, books = collections.Counter(), collections.Counter()
    with open(a.out, "w") as out:
        for line in open(a.new):
            d = json.loads(line)
            w = matn(d["arabic"])
            q = runs(w)
            votes = collections.Counter(i for r in q for i in index.get(r, ()))
            found = []
            for i, _ in votes.most_common(12):
                both = len(q & corpus[i][2])
                inside, back = both / max(1, len(q)), both / max(1, len(corpus[i][2]))
                neg, num = diff(w, corpus[i][1], NEGATION), diff(w, corpus[i][1], NUMBERS)
                like = bool(LIKE.search(norm(d["arabic"])[-60:])) and len(w) < 14
                kind = ("none" if like or len(q) < 4 else
                        "same" if min(inside, back) >= .8 and not neg and not num else
                        "close" if inside >= .6 else "none")
                if kind != "none":
                    found.append({"id": corpus[i][0], "class": kind, "inside": round(inside, 2), "back": round(back, 2)})
            found.sort(key=lambda f: (f["class"] != "same", -(f["inside"] + f["back"])))
            best = found[0]["class"] if found else "none"
            tally[best] += 1
            if found:
                books[re.sub(r"-Volume.*|:.*", "", found[0]["id"])] += 1
            out.write(json.dumps({"id": d["id"], "class": best, "twins": found[:5]}, ensure_ascii=False) + "\n")
    print(dict(tally), dict(books.most_common(8)))


if __name__ == "__main__":
    main()
