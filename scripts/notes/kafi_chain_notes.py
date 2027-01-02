#!/usr/bin/env python3
"""Footnotes on al-Kāfī's chains, from who the chain says each man is.

reading_aids.py goes by the words, so it left the group unexplained before a lone «أحمد بن محمد». The chain's own
decision (chain_people) has since settled most of those. Two rules, each its own <p class="aid">:

  idda    «عدة من أصحابنا», where a narration has no such note yet: who they are, or the two lists where the
          Aḥmad b. Muḥammad after them is undecided.
  before  a chain that opens partway (chain_supplied, list "before"): which name the missing start goes before, and
          the narration that prints it.

    python3 scripts/notes/kafi_chain_notes.py --es-host URL --index I --supplied before.jsonl --names NARRATORS --out notes.jsonl

Writes {id, notes, notes_ar}: what the two fields should hold, every note already there kept.
"""
import argparse
import collections
import html
import json
import re
import urllib.request

from reading_aids import idda_note, wrap

LIST = {"n000220": "ibn_isa", "n000205": "barqi", "n000515": "sahl"}
GROUP = "عدة من أصحابنا"
MARKS = re.compile("[\u064b-\u065f\u0670\u0640]")
INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def plain(words):
    return re.sub(r"\s+", " ", MARKS.sub("", words or "")).strip()


def his(steps, i, arabic):
    """The phrase is al-Kulaynī's only where he is the one speaking (KulayniGroups.isHis)."""
    words = plain(steps[i]["t"])
    if words != GROUP:
        return words.endswith((" و" + GROUP, " و " + GROUP))
    lead = plain(arabic[max(0, steps[i].get("s", 0) - 40):steps[i].get("s", 0)])
    return not (lead == "عن" or lead.endswith(" عن"))


def lists_for(man):
    if man.get("p") in LIST:
        return [LIST[man["p"]]]
    return ["ibn_isa", "barqi"] if not man.get("p") and plain(man["t"]) == "أحمد بن محمد" else []


def group_note(keys, english):
    en, ar = idda_note(keys, english)
    if len(keys) == 2:
        en = en[:-1] + ". Two men are called Aḥmad b. Muḥammad here, and which one is meant is not settled."
        ar = ar[:-1] + "، ولم يتعيّن أيّ الرجلين هو «أحمد بن محمد» هنا."
    return en, ar


def before_note(route, first, name_en, same):
    n = route["number"]
    words = plain(first["t"])
    pointer = words in ("عنه", "وعنه")
    who_en = "“from him” (<i>ʿanhu</i>)" if pointer else f"“{html.escape(name_en or words)}”"
    at_en, at_ar = ("this chain", "هذا السند") if same else ("one of the chains here", "أحد الأسانيد هنا")
    return (f"<b>The start of {at_en}</b>: al-Kulaynī left out whoever comes before {who_en}, having named them in "
            f'<a href="/hadith/{route["entry"]}">hadith {n}</a>. The Rijāl tab shows the full chain.',
            f"<b>أول {at_ar}</b>: حذف الكليني من يأتي قبل «{words}» لأنه ذكرهم قبل ذلك في "
            f'<a href="/ar/hadith/{route["entry"]}">الحديث {n.translate(INDIC)}</a>. والسند كاملًا في تبويب الرجال.')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--es-host", "--index", "--supplied", "--names", "--out"):
        p.add_argument(name, required=True)
    a = p.parse_args()

    def ask(path, body):
        r = urllib.request.Request(f"{a.es_host}/{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(r, timeout=90))

    supplied = {d["id"]: d["chain_supplied"] for d in map(json.loads, open(a.supplied, encoding="utf-8"))}
    docs, after = {}, None
    while True:
        body = {"size": 2500, "_source": ["arabic", "english", "notes", "notes_ar", "chain_people", "chain_links_en"],
                "query": {"term": {"book": "Al-Kāfi"}}, "sort": [{"_doc": "asc"}]}
        page = ask(f"{a.index}/_search?scroll=2m", body) if after is None else ask("_search/scroll", {"scroll": "2m", "scroll_id": after})
        after = page["_scroll_id"]
        if not page["hits"]["hits"]:
            break
        docs.update((h["_id"], h["_source"]) for h in page["hits"]["hits"])
    firsts = sorted({docs[i]["chain_people"][r["at"]].get("p") for i, rs in supplied.items() for r in rs} - {"", None})
    names = {}
    for at in range(0, len(firsts), 200):
        for d in ask(f"{a.names}/_mget", {"ids": firsts[at:at + 200]})["docs"]:
            names[d["_id"]] = (d.get("_source") or {}).get("name_en") or ""
    counts = collections.Counter()
    with open(a.out, "w", encoding="utf-8") as out:
        for ident, doc in docs.items():
            steps, en, ar = doc.get("chain_people") or [], [], []
            old_en, old_ar = doc.get("notes") or "", doc.get("notes_ar") or ""
            for route in supplied.get(ident, [])[:1]:
                first = steps[route["at"]]
                link = next((x for x in doc.get("chain_links_en") or [] if first.get("p") and x.get("p") == first["p"]), {})
                note = before_note(route, first, link.get("t") or names.get(first.get("p")), route["at"] == 0)
                en.append(wrap("before", note[0])), ar.append(wrap("before", note[1]))
                counts["before"] += 1
            keys = []
            if 'data-aid="idda"' not in old_en:
                for i, step in enumerate(steps[:-1]):
                    if GROUP in plain(step["t"]) and his(steps, i, doc["arabic"]):
                        keys = keys or lists_for(steps[i + 1])
                for route in supplied.get(ident, []):
                    men = route["people"]
                    for i, man in enumerate(men):
                        if plain(man["t"]) == GROUP:
                            for to in route["to"][i]:
                                keys = keys or lists_for(men[to] if to < len(men) else steps[route["at"]])
            if keys:
                note = group_note(keys, doc.get("english"))
                en.append(wrap("idda", note[0])), ar.append(wrap("idda", note[1]))
                counts["idda " + "+".join(keys)] += 1
            if en:
                out.write(json.dumps({"id": ident, "notes": old_en + "".join(en), "notes_ar": old_ar + "".join(ar)},
                                     ensure_ascii=False) + "\n")
                counts["narrations"] += 1
    print(dict(counts))


if __name__ == "__main__":
    main()
