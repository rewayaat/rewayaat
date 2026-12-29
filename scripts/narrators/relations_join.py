#!/usr/bin/env python3
"""One man, one row: join the teacher and student rows that name the same person.

A narrator page lists who he narrated from and to, and each row carries the books that
record the link. The rows are grouped by the name as a book spelled it, so one man
arrives as several rows whenever two books spell him differently — and they do, in three
ways. A book writes «أحمد ابن أبي عبد الله» where another writes «أحمد بن أبي عبد الله»;
Khoei's index is read in English and the rest in Arabic, so «هلال الحفار» and
«Hilal al-Haffar» sit one above the other; and a man filed under his kunya in one book is
filed under his nasab in the next, «Ibn Abi Nasr» beside «al-Bazanti».

So the rows are regrouped by the man rather than by the spelling: each name is looked up
against the names the corpus holds for every narrator, and rows reaching the same person
become one row carrying both books. A name reaching nobody, or reaching more than one, is
left exactly as it was — a row that cannot be placed is better than a row placed wrongly.

The lookup consults a man's aliases as well as the headings he is filed under, which is
what joins «Ibn Abi Nasr» to «al-Bazanti» and «أحمد بن عبد الواحد» to «أحمد بن عبدون».
Those merges are only as good as the alias lists: where an alias belongs to the wrong man,
two rows that are two men will become one. Measured over the whole index, 639 of 42,546
rows join, on 310 pages of 15,518.

Resolving also places a person id on every row it can, whether or not anything merged,
which is what lets the page link a teacher's name to his own page.
"""
import argparse
import json
import re
import os
import sys
import urllib.request
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import imams  # noqa: E402
from narrator_schema import normalize_arabic, normalize_english  # noqa: E402

#: The six lists a narrator page draws its teachers and students from. Each is regrouped on
#: its own: «a book states this of him» and «he stands in a chain with him» are different
#: claims, kept in different fields, and merging across them would blur the two.
RELATION_FIELDS = ("narrated_from", "narrated_to", "chain_from", "chain_to",
                   "unsaid_from", "unsaid_to")

#: «ابن» and «بن» are the same word doing the same work. normalize_arabic folds the hamza
#: off «أحمد» but leaves these two apart, so «هارون ابن مسلم» and «هارون بن مسلم» were two
#: men. Folded here rather than in normalize_arabic, which the whole identity build keys on.
_LINK = {"ابن"}

#: A single word names nobody in particular. «بشر» alone, or «Ali», would collapse rows that
#: have nothing to do with each other, so a name must have at least two words to be looked up.
_LEAST_WORDS = 2


def arabic_key(name):
    """The Arabic folding, with «ابن» read as «بن»."""
    folded = normalize_arabic(name or "")
    if not folded:
        return ""
    return " ".join("بن" if word in _LINK else word for word in folded.split())


def english_key(name):
    return normalize_english(name or "")


def _has_arabic(text):
    return any("؀" <= ch <= "ۿ" for ch in text or "")


def lookup(documents):
    """Name → the one man who answers to it, in each script.

    A name two men answer to is dropped rather than given to either: the whole point is to
    join rows that are certainly one person, and «محمد بن علي» being ambiguous is a fact
    about the name, not a problem to be broken by picking a winner.
    """
    arabic, english = defaultdict(set), defaultdict(set)
    for doc in documents:
        pid = doc.get("person_id")
        if not pid:
            continue
        if str(doc.get("moved_to") or "").startswith("i"):
            pid = doc["moved_to"]    # al-Ṭūsī's line on al-Riḍā is al-Riḍā, not a second man
        # «_join_ar», where index_people supplies it, is the names as the books print them,
        # before a run-on heading was cut back to the name: a cut name can be the name of a
        # second record of the same man, and two holders would make it reach nobody.
        joined = doc.get("_join_ar")
        if joined is None:
            joined = list(doc.get("headings_ar") or []) + list(doc.get("names_ar") or []) \
                + [doc.get("display_ar")]
        for name in joined:
            folded = arabic_key(name)
            if folded and len(folded.split()) >= _LEAST_WORDS:
                arabic[folded].add(pid)
        joined_en = doc.get("_join_en")
        if joined_en is None:
            joined_en = list(doc.get("names_en") or []) + [doc.get("display_en")]
        for name in joined_en:
            folded = english_key(name)
            if folded and len(folded.split()) >= _LEAST_WORDS:
                english[folded].add(pid)
    # An Imam's name is his as well as any narrator's who bears it, whether or not the Imams'
    # own pages are in this set yet: «الحسين بن علي» among al-Ḥakam's teachers went to the
    # pupil of Ḥumayd b. Ziyād (d. 310), the one narrator headed so.
    for name, who in arabic.items():
        who.update(imams.identify(name))
    return ({name: next(iter(who)) for name, who in arabic.items() if len(who) == 1},
            {name: next(iter(who)) for name, who in english.items() if len(who) == 1})


def whose(row, tables):
    """The man a row names, read from its Arabic first and its transliteration second."""
    return whose_arabic(row, tables) or whose_english(row, tables)


def whose_arabic(row, tables):
    written = row.get("name") or ""
    folded = arabic_key(row.get("name_ar") or (written if _has_arabic(written) else ""))
    return tables[0].get(folded) if folded else None


def whose_english(row, tables):
    latin = english_key(row.get("name") or "")
    return tables[1].get(latin) if latin else None


#: The letters a careful Arabic typesetter writes and a hasty one drops. Counting them is
#: how «أحمد بن أبي عبد الله» is told from «احمد ابن ابي عبد الله» — the same name, one of
#: them pointed. Length cannot tell them apart; the unpointed spelling is the longer of the
#: two, so picking the longer printed the worse one.
_POINTED = set("أإآؤئةى") | {chr(c) for c in range(0x064B, 0x0653)}


def _pointing(name):
    return sum(1 for ch in name or "" if ch in _POINTED)


def _fuller(one, other):
    """Which of two rows gives the merged row its name.

    The Arabic wins over a transliteration — an Arabic page should not read «روى عنه Abu
    al-Hasan Musa». Between two Arabic spellings of the same name the better pointed one
    wins; between two different names, the fuller, since «سليم بن قيس الهلالي» says more
    than «سليم بن قيس» and they are the same man.
    """
    left, right = one.get("name") or "", other.get("name") or ""
    if _has_arabic(right) and not _has_arabic(left):
        return other
    if _has_arabic(left) and not _has_arabic(right):
        return one
    if _has_arabic(left) and arabic_key(left) == arabic_key(right):
        return other if _pointing(right) > _pointing(left) else one
    return other if len(right) > len(left) else one


def _merge(rows, pid, slugs, displays=None):
    """One row out of several, carrying every book that recorded the link."""
    chosen = rows[0]
    for row in rows[1:]:
        chosen = _fuller(chosen, row)
    merged = dict(chosen)
    for field in ("books", "books_ar"):
        seen, out = set(), []
        for row in rows:
            for book in row.get(field) or []:
                if book not in seen:
                    seen.add(book)
                    out.append(book)
        if out:
            merged[field] = out
    # The Arabic of the name may be on a row that did not win the display, and an Arabic
    # page reads name_ar: «روى عنه Abu al-Hasan Musa» is what its absence looks like.
    if not merged.get("name_ar"):
        for row in rows:
            if row.get("name_ar"):
                merged["name_ar"] = row["name_ar"]
                break
    # Every Arabic spelling the books gave him, not only the one that won the display. The
    # chain resolver reads a man's teachers and students by name, and a chain writes him the
    # way it writes him: once «معلى بن محمد» and «المعلى بن محمد» were folded into the row
    # «المعلى بن محمد البصري», al-Kāfī's «الحسين بن محمد عن معلى بن محمد» no longer found
    # al-Ashʿarī al-Qummī's own list, and 500 chains fell back to a three-line Ṭūsī notice.
    spellings = []
    for row in rows:
        for name in (row.get("name_ar"), row.get("name")):
            if name and _has_arabic(name) and name not in spellings:
                spellings.append(name)
    if len(spellings) > 1:
        merged["spellings_ar"] = spellings
    if pid:
        merged["person_id"] = pid
        if slugs.get(pid):
            merged["slug"] = slugs[pid]
        # The man's own display names, so a page can read in its own script. A row carries
        # the name the book printed, and the book decides the script: Khoei's index was
        # read in English, so «أحمد بن الحسن الميثمي» reaches an Arabic page as "Ahmad ibn
        # al-Hasan al-Mithamani", and the Arabic books reach an English one as Arabic.
        # Only offered here — which of the two a page shows is the template's decision,
        # and it keeps the book's own wording whenever that is already in the right script.
        for field in ("display_ar", "display_en"):
            name = (displays or {}).get(pid, {}).get(field)
            if name:
                merged[field] = name
    return merged


def _spelling(row):
    """The fallback key for a row naming nobody we know: its own folded name.

    Arabic and Latin cannot share this key — normalize_arabic empties a Latin name — and
    that is right: two spellings we cannot resolve are two spellings we cannot join.
    """
    written = row.get("name") or ""
    folded = arabic_key(row.get("name_ar") or (written if _has_arabic(written) else ""))
    if folded:
        return ("arabic", folded)
    latin = english_key(written)
    return ("latin", latin) if latin else ("row", id(row))


def settled_for(settled, subject, field, row):
    """The man a judge settled this row on, where no name reaches one man.

    A name two men answer to is dropped by `whose` on purpose, and about half of those
    rows can still be settled by reading the page: the dating, the direction of the claim,
    which candidate the served chains stand beside him, which candidate's own entry names
    him back. That reading is done offline and lands in a table keyed by the man, the list
    and the folded name — the same row the page prints. The judge's answer is consulted
    only after the Arabic name has failed, so it can never overrule an Arabic name that does
    reach one man; it comes before the transliteration, which is weaker evidence than his
    reading.
    """
    if not settled or not subject or not field:
        return None
    kind, key = _spelling(row)
    if kind not in ("arabic", "latin"):
        return None
    # A name that has moved between «his teachers» and «men beside him in a chain» on the same
    # page is the same name on the same side, and the answer read for it still stands.
    kinds, side = ("narrated", "chain", "unsaid"), field.rsplit("_", 1)[-1]
    for kept in (field, *(f"{kind}_{side}" for kind in kinds)):
        answer = settled.get(f"{subject}|{kept}|{key}")
        if answer:
            return answer.get("person_id")
    return None


def join_rows(rows, tables, slugs, displays=None, settled=None, subject=None, field=None):
    """Regroup one relation list by the man each row names, keeping the printed order."""
    if not rows:
        return []
    order, groups = [], defaultdict(list)
    by_name, by_judge = set(), set()
    for row in rows:
        # The Arabic, then the judge, then the transliteration. A judge reads the rows whose
        # Arabic two men answer to, and the English that happens to be one man's spelling is
        # weaker evidence than his reading: al-Ṣaffār's student «محمد بن علي بن الحسين», which
        # a judge gave to al-Ṣadūq, went to the line al-Ṭūsī gives Imam al-Bāqir the day that
        # line's English lost its «ʿAliham al-Salam» and became the only page spelt so.
        pid = whose_arabic(row, tables)
        if pid:
            by_name.add(pid)
        else:
            pid = settled_for(settled, subject, field, row)
            if pid:
                by_judge.add(pid)
            else:
                pid = whose_english(row, tables)
                if pid:
                    by_name.add(pid)
        # A row reaching nobody falls back to its own spelling, which is what the grouping
        # did before any of this: two rows that are the same name are the same row whether
        # or not we can say whose name it is. Only a row with no key at all stands alone,
        # so two unplaceable *different* names never collapse into each other.
        gkey = ("man", pid) if pid else _spelling(row)
        if gkey not in groups:
            order.append(gkey)
        groups[gkey].append(row)
    out = []
    for gkey in order:
        members = groups[gkey]
        pid = gkey[1] if gkey[0] == "man" else None
        joined = (_merge(members, pid, slugs, displays)
                  if (len(members) > 1 or pid) else members[0])
        # Said on the row, because it is a different kind of claim from a name that
        # reaches one man, and a reader is entitled to know which one he is reading.
        if pid and pid in by_judge and pid not in by_name:
            joined["settled_by"] = "judge"
        out.append(joined)
    return out


def load_settled(path=None):
    """The judged rows, or nothing at all if the table has not been built."""
    path = path or os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "scripts", "data", "narrators", "settled_relations.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def follow_moves(settled, documents, moves=None):
    """The judged rows, re-keyed to the men the pages now are.

    A judge's answer is keyed by the page it was read on and names a man by his id, and a
    reviewed merge retires ids on both sides: al-Sābāṭī's page n067151 became Isḥāq b. ʿAmmār's
    n000183, and the answers read on it — «حفص بن قرط» is al-Nakhaʿī, «محمد بن خالد» al-Barqī —
    were still filed under the retired id, so the merged page settled none of them. A page's
    own answers win where a retired page it absorbed answered the same name otherwise.
    """
    moved = dict(moves or {})
    moved.update({d["person_id"]: d["moved_to"] for d in documents
                  if d.get("person_id") and d.get("moved_to")})

    def final(pid):
        seen = set()
        while pid in moved and pid not in seen:
            seen.add(pid)
            pid = moved[pid]
        return pid

    own, carried = {}, {}
    for key, answer in settled.items():
        subject, rest = key.split("|", 1)
        answer = dict(answer)
        if answer.get("person_id"):
            answer["person_id"] = final(answer["person_id"])
        target = own if final(subject) == subject else carried
        target[f"{final(subject)}|{rest}"] = answer
    return {**carried, **own}


def join(documents, settled=None, moves=None):
    """Regroup every relation list on every document. Returns how many rows went away."""
    if settled:
        settled = follow_moves(settled, documents, moves)
    tables = lookup(documents)
    slugs = {doc.get("person_id"): doc.get("slug") for doc in documents if doc.get("person_id")}
    displays = {doc["person_id"]: {"display_ar": doc.get("display_ar"),
                                   "display_en": doc.get("display_en")}
                for doc in documents if doc.get("person_id")}
    removed = 0
    for doc in documents:
        for field in RELATION_FIELDS:
            rows = doc.get(field)
            if not rows:
                continue
            joined = join_rows(rows, tables, slugs, displays, settled,
                               doc.get("person_id"), field)
            joined = not_himself(doc, field, joined)
            removed += len(rows) - len(joined)
            doc[field] = joined
    return removed


# A row that reaches the man whose page it is on. Abān b. Taghlib was listed among his own
# pupils, and Khoei's chain index put ninety men among their own teachers or students: the
# extraction read the subject's own name in the chain he heads. A row that is his own name
# goes; one that names someone else — «أبان بن محمد بن أبان بن تغلب (his son)» — keeps its
# words and loses the link, which was wrong whoever he is.
RELATIVE_NOTE = re.compile(r"\((his|her) |\b(son|father|brother|grandson|nephew|uncle)\b", re.I)
SELF_ROWS = defaultdict(int)


def _bare(name):
    return re.sub(r"\s*\([^()]*\)", "", name or "").strip()


def _his_own_name(row, own):
    """A row printing one of his own names in full (two words or more), with no note that
    it means a relative."""
    name = row.get("name") or ""
    if RELATIVE_NOTE.search(name):
        return False
    keys = {arabic_key(_bare(name)), english_key(_bare(name)),
            arabic_key(_bare(row.get("name_ar")))} - {""}
    return any(len(key.split()) >= _LEAST_WORDS and key in own for key in keys)


def not_himself(doc, field, rows):
    pid = doc.get("person_id")
    own = {arabic_key(n) for n in [doc.get("display_ar")] + list(doc.get("names_ar") or [])
           + list(doc.get("headings_ar") or []) if n}
    own |= {english_key(n) for n in [doc.get("display_en")] + list(doc.get("names_en") or [])
            if n}
    # For a row that links to nobody, only the name the page is headed by. His other names
    # hold kunyas and short forms — «أبو الحسن» for ʿAlī b. Mahziyār, «أحمد بن محمد» for
    # al-Barqī — which in a list of his teachers are the Imam, or Ibn ʿĪsā, not himself.
    heading = {arabic_key(doc.get("display_ar")), english_key(doc.get("display_en"))} - {""}
    out = []
    for row in rows:
        if not row.get("person_id") and field.startswith(("chain_", "unsaid_")) \
                and _his_own_name(row, heading):
            # The same reading as the linked case below, for a name too common to link: the
            # Muʿjam's chain index heads Ḥammād b. ʿĪsā's list with «حماد بن عيسى» because
            # two men answer to it, which is a reason not to link it, not a teacher.
            SELF_ROWS["dropped unlinked"] += 1
            continue
        if not pid or row.get("person_id") != pid:
            out.append(row)
            continue
        name = row.get("name") or ""
        keys = {arabic_key(_bare(name)), english_key(_bare(name)),
                arabic_key(_bare(row.get("name_ar")))} - {""}
        if keys & own or (field.startswith("chain_") and not RELATIVE_NOTE.search(name)):
            SELF_ROWS["dropped"] += 1
            continue
        for key in ("person_id", "slug", "display_ar", "display_en", "settled_by"):
            row.pop(key, None)
        SELF_ROWS["unlinked"] += 1
        out.append(row)
    return out


# --- applying it to an index that is already built -------------------------------------

def _post(host, path, body):
    request = urllib.request.Request(host + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(request))


def _scan(host, index, fields):
    """Every document, one page held at a time."""
    page = _post(host, f"/{index}/_search?scroll=5m",
                 {"size": 500, "_source": fields, "query": {"match_all": {}}})
    scroll = page.get("_scroll_id")
    while True:
        hits = page["hits"]["hits"]
        if not hits:
            return
        for hit in hits:
            yield hit["_source"]
        page = _post(host, "/_search/scroll", {"scroll": "5m", "scroll_id": scroll})


def _bulk(host, index, updates):
    lines = []
    for pid, doc in updates:
        lines.append(json.dumps({"update": {"_index": index, "_id": pid}}))
        lines.append(json.dumps({"doc": doc}, ensure_ascii=False))
    body = "\n".join(lines) + "\n"
    request = urllib.request.Request(host + "/_bulk", data=body.encode(),
                                     headers={"Content-Type": "application/x-ndjson"})
    answer = json.load(urllib.request.urlopen(request))
    return sum(1 for item in answer.get("items", [])
               if item.get("update", {}).get("error"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="write the joined rows back")
    parser.add_argument("--es-host", default="http://localhost:9200")
    parser.add_argument("--index", default="rewayaat_narrators")
    parser.add_argument("--show", help="print one person's joined rows and stop")
    args = parser.parse_args()

    settled = load_settled()
    if settled:
        print(f"  {len(settled):,} rows a judge settled", file=sys.stderr)
    names = ["person_id", "slug", "headings_ar", "names_ar", "display_ar",
             "names_en", "display_en"]
    print("reading the names every narrator answers to", file=sys.stderr)
    people = list(_scan(args.es_host, args.index, names))
    tables = lookup(people)
    slugs = {p["person_id"]: p.get("slug") for p in people if p.get("person_id")}
    displays = {p["person_id"]: {"display_ar": p.get("display_ar"),
                                 "display_en": p.get("display_en")}
                for p in people if p.get("person_id")}
    print(f"  {len(people):,} people; {len(tables[0]):,} Arabic names and "
          f"{len(tables[1]):,} transliterations name exactly one man", file=sys.stderr)

    updates, removed, touched, rows = [], 0, 0, 0
    failures = 0
    for doc in _scan(args.es_host, args.index, ["person_id"] + list(RELATION_FIELDS)):
        pid = doc.get("person_id")
        if not pid:
            continue
        changed = {}
        for field in RELATION_FIELDS:
            before = doc.get(field) or []
            if not before:
                continue
            rows += len(before)
            after = join_rows(before, tables, slugs, displays, settled,
                              pid, field)
            if after != before:
                changed[field] = after
                removed += len(before) - len(after)
        if not changed:
            continue
        touched += 1
        if args.show and pid == args.show:
            print(json.dumps(changed, ensure_ascii=False, indent=2))
            return
        updates.append((pid, changed))
        if args.live and len(updates) >= 400:
            failures += _bulk(args.es_host, args.index, updates)
            updates = []
    if args.live and updates:
        failures += _bulk(args.es_host, args.index, updates)

    print(f"{rows:,} relation rows, {removed:,} of them joined into another")
    print(f"{touched:,} narrators changed")
    if args.live:
        print(f"written to {args.index}" + (f"; {failures} failed" if failures else ""))
    else:
        print("nothing written — pass --live")


if __name__ == "__main__":
    main()
