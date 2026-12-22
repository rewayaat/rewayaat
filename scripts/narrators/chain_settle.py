#!/usr/bin/env python3
"""Settle a shared name the resolver left as «one of N», from the chains that name its men in full.

The resolver gives a bare shared name — «أحمد بن محمد», «الحلبي», «علي بن محمد» — to a man only
where a rijāl book places one candidate beside the name next to it; otherwise the step is left
`several`, a list of men for the reader. 8,507 steps were left so (2026-12-22), and the
candidates on them were the wrong list: the men filed under the bare name, mostly stubs. The
1,650 bare «أحمد بن محمد» steps listed three notices called «أحمد بن محمد» and neither Ibn ʿĪsā
nor al-Barqī; the 472 «الحلبي» steps did not list ʿUbayd Allāh.

The tamyīz the scholars practise is the one `chain_tamyiz` applies to «حماد»: who stands beside
the name. Here it runs over every such step:

- the men a bare name may be are the men the corpus names in full with it — «أحمد بن محمد بن
  عيسى» for «أحمد بن محمد», «عبيد الله بن علي الحلبي» for «الحلبي» — five chains or more where
  the printed name alone says who (outcome `one`), together with the resolver's own list;
- each is scored by the chains that print him beside the same men this step has: the man before
  him took from him there, he took from the man after;
- a man is chosen when that count is at least LEAST and RATIO times the next man's. The
  compiler's word alone never settles it: that a name opens al-Kulaynī's chain separates his
  shaykhs from older men, not from each other, and a bare «أحمد» opening a suspended chain
  went to Aḥmad b. Idrīs on it;
- a chain that opens on a bare name and not on the compiler's shaykh hangs on the chain before
  it (taʿlīq): «أحمد عن ابن فضال» is the Aḥmad the previous chain names before Ibn Faḍḍāl;
- an Imam's kunya («أبي الحسن») after a man who is printed taking from one of the Imams it may
  be, five times or more, and from none of the others, is that Imam;
- a man who died after the compiler is never a reading of the name.

«أحدهما» is one of two by its nature and is never settled.

Measured before it writes (2026-12-22): on the blind chain sample's «one of N» steps it settled
28 that two readers had both settled, and agreed with them on 27; the one it did not was a
reading from the readers' own knowledge against 14 chains to 1.

It writes into `chain_links` and `chain_people` of the narration, like chain_tamyiz, and logs
every settlement; the log read backwards is the rollback. chain_links_load.py runs it again
after any reload.

Usage:
    python3 scripts/narrators/chain_settle.py --es-host http://localhost:9202                 # plan
    python3 scripts/narrators/chain_settle.py --es-host http://localhost:9202 --kit DIR       # blind check
    python3 scripts/narrators/chain_settle.py --es-host http://localhost:9202 --live --log settled.json
"""
import argparse
import glob
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chain_tamyiz import COMPILERS, fold, post  # noqa: E402
from isnad_neighbours import joined, opens_the_chain  # noqa: E402

HADITH = "rewayaat_hadith"
LINKED = ("one", "chosen", "convention")
#: The evidence a man needs beside these neighbours, and how far ahead of the next man.
LEAST, RATIO = 10, 3
#: How many chains must name a man in full with this name before he is one of its readings.
LEAST_FORM = 5
#: An Imam's kunya: how often the man before it must name this Imam, and never the others.
IMAM_LEAST = 5
NEVER = {"احدهما"}
#: Names whose readings are two pages that may be one man: settling would only spread a guess.
#: Ibn Abī ʿUmayr's «جعفر بن عثمان» before Samāʿa is linked to Jaʿfar al-Awdī (n000342) in the
#: chains that print him, while readers take him for al-Rawāsī b. Sharīk (n000341).
HOLD = {"جعفر بن عثمان"}
#: A step that opens on a kinsman («أبيه محمد بن الحسن») names the man before it's relative; the
#: name after it only confirms which — it is never read as a bare name.
#: Third person only: «أبي …» is far more often a kunya («أبي عبد الله», «أبي بصير») than "my father".
RELATIVE_LED = re.compile(r"^(ابيه|عمه|اخيه|جده|خاله|ابنه)\s")
COMPILER_DIED = {"n001052": 329, "n001075": 381, "n000339": 368, "n001093": 460, "n067140": 250}


def bare(text):
    folded = fold(text)
    return folded[1:] if folded.startswith("و") and len(folded) > 3 and not folded.startswith("وه") else folded


def number(hid):
    book, _, n = hid.rpartition(":")
    return book, int(n) if n.isdigit() else -1


def chains(host, index=HADITH):
    """Every narration's steps in order, each knowing whether it is joined to the one before."""
    out = []
    page = post(host, f"/{index}/_search?scroll=5m",
                {"size": 1000, "_source": ["chain_people", "arabic", "book"],
                 "query": {"exists": {"field": "chain_people"}}})
    while page["hits"]["hits"]:
        for hit in page["hits"]["hits"]:
            src, text = hit["_source"], hit["_source"].get("arabic") or ""
            steps = sorted((dict(z) for z in src["chain_people"]), key=lambda z: z["s"])
            for a, b in zip(steps, steps[1:]):
                b["j"] = joined(text[a["e"]:b["s"]]) if b["s"] >= a["e"] else True
            compiler = COMPILERS.get(src.get("book"))
            if steps and compiler and opens_the_chain(text[:steps[0]["s"]]):
                steps[0]["comp"] = compiler
            out.append({"id": hit["_id"], "book": src.get("book"), "compiler": compiler,
                        "text": text, "sp": steps})
        page = post(host, "/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})
    out.sort(key=lambda c: number(c["id"]))
    return out


def neighbour(steps, i, side, settled=None):
    """The man beside step i on one side, if the chain joins them and he is linked."""
    settled = settled or {}
    if side < 0 and i == 0:
        return "c:" + steps[0]["comp"] if steps[0].get("comp") else None
    j = i + side
    if j < 0 or j >= len(steps):
        return None
    if not (steps[i] if side < 0 else steps[j]).get("j", True):
        return None
    pid = steps[j].get("p") if steps[j].get("o") in LINKED else settled.get(j)
    return pid if pid and not pid.startswith("i") else None


def profiles(all_chains):
    took, taken = defaultdict(Counter), defaultdict(Counter)
    for c in all_chains:
        steps = c["sp"]
        for i, s in enumerate(steps):
            if s.get("k") != "name" or s.get("o") not in LINKED or not s.get("p"):
                continue
            after, before = neighbour(steps, i, +1), neighbour(steps, i, -1)
            if after:
                took[s["p"]][after] += 1
            if before:
                taken[s["p"]][before] += 1
    return took, taken


def fuller_men(all_chains):
    """bare name → the men printed with it as the start of a fuller name, or, for a nisba, the end."""
    out = defaultdict(Counter)
    for c in all_chains:
        for s in c["sp"]:
            if s.get("k") != "name" or s.get("o") != "one" or not s.get("p"):
                continue
            words = bare(s["t"]).split()
            for n in range(1, len(words)):
                out[" ".join(words[:n])][s["p"]] += 1
            # a nisba: «الحلبي», «الكوفي». «العلاء» is a name with the article, and matching
            # it at the end gave «العلاء» to Yaḥyā b. al-ʿAlāʾ.
            if len(words) >= 2 and words[-1].startswith("ال") and words[-1].endswith("ي"):
                out[words[-1]][s["p"]] += 1
    return {name: {p for p, n in men.items() if n >= LEAST_FORM} for name, men in out.items()}


def imam_profile(all_chains):
    out = defaultdict(Counter)
    for c in all_chains:
        steps = c["sp"]
        for a, b in zip(steps, steps[1:]):
            if (b.get("k") == "imam" and b.get("o") == "one" and b.get("j", True) and a.get("p")
                    and a.get("o") in LINKED and not a["p"].startswith("i")):
                out[a["p"]][b["p"]] += 1
    return out


def died(host, pids, index):
    found = {}
    pids = sorted(p for p in pids if p and not p.startswith("i"))
    for start in range(0, len(pids), 1000):
        docs = post(host, f"/{index}/_mget?_source_includes=life.died",
                    {"ids": pids[start:start + 1000]})["docs"]
        for d in docs:
            when = ((d.get("_source") or {}).get("life") or {}).get("died")
            if isinstance(when, (int, float)):
                found[d["_id"]] = when
    return found


def candidates(step, wider):
    listed = [x["p"] if isinstance(x, dict) else x for x in step.get("c") or []]
    if step.get("k") == "imam":
        return listed
    return list(dict.fromkeys(listed + sorted(wider.get(bare(step["t"]), ()))))


def plan(all_chains, host, narrators):
    took, taken = profiles(all_chains)
    wider = fuller_men(all_chains)
    imams = imam_profile(all_chains)
    pool = {p for c in all_chains for s in c["sp"] if s.get("o") == "several" for p in candidates(s, wider)}
    death = died(host, pool, narrators)
    out, counts = [], Counter()
    settled_at = defaultdict(dict)       # narration → {step index: man}

    for c in all_chains:
        steps, last = c["sp"], COMPILER_DIED.get(c["compiler"])
        for i, s in enumerate(steps):
            if s.get("o") != "several" or bare(s["t"]) in NEVER:
                continue
            counts[f"{s.get('k')} steps left one of N"] += 1
            if bare(s["t"]) in HOLD or RELATIVE_LED.match(bare(s["t"])):
                continue
            men = [p for p in candidates(s, wider) if not (last and death.get(p, 0) > last)]
            if s.get("k") == "imam":
                before = neighbour(steps, i, -1)
                if not before or before.startswith("c:"):
                    continue
                score = {m: imams[before].get(m, 0) for m in men}
                ranked = sorted(score, key=lambda m: -score[m])
                if ranked and score[ranked[0]] >= IMAM_LEAST and not any(score[m] for m in ranked[1:]):
                    settled_at[c["id"]][i] = ranked[0]
                    out.append(_row(c, i, ranked[0], "imam", score))
                continue
            before, after = neighbour(steps, i, -1), neighbour(steps, i, +1)
            printed = before if before and not before.startswith("c:") else None
            score = {m: (taken[m].get(printed, 0) if printed else 0) + (took[m].get(after, 0) if after else 0)
                     for m in men}
            if not score:
                continue
            # Each side must point at the same man, or say nothing. Ibn Maḥbūb's «إبراهيم» is
            # Abū Ayyūb a hundred times over, but the one who takes from Ṭalḥa b. Zayd is
            # al-Karkhī: a strong word from one side does not outvote the other.
            sides = [{m: taken[m].get(printed, 0) for m in men} if printed else {},
                     {m: took[m].get(after, 0) for m in men} if after else {}]
            leaders = {max(side, key=side.get) for side in sides if side and max(side.values()) > 0}
            if len(leaders) > 1:
                counts["sides disagree, left one of N"] += 1
                continue
            ranked = sorted(score, key=lambda m: -score[m])
            second = score[ranked[1]] if len(ranked) > 1 else 0
            if score[ranked[0]] >= LEAST and score[ranked[0]] >= RATIO * max(second, 1):
                settled_at[c["id"]][i] = ranked[0]
                out.append(_row(c, i, ranked[0], "neighbours", score))

    # taʿlīq, read once the first pass has settled what it could in the chain before
    for prev, cur in zip(all_chains, all_chains[1:]):
        (b1, n1), (b2, n2) = number(prev["id"]), number(cur["id"])
        steps = cur["sp"]
        if b1 != b2 or n2 != n1 + 1 or len(steps) < 2 or steps[0].get("comp"):
            continue
        if steps[0].get("o") != "several" or 0 in settled_at[cur["id"]] or not steps[1].get("j", True):
            continue
        name = bare(steps[0]["t"])
        nxt = steps[1].get("p") if steps[1].get("o") in LINKED else settled_at[cur["id"]].get(1)
        if not nxt or name in NEVER:
            continue
        ps, done = prev["sp"], settled_at[prev["id"]]
        hits = set()
        for j in range(len(ps) - 1):
            man = ps[j].get("p") if ps[j].get("o") in LINKED else done.get(j)
            following = ps[j + 1].get("p") if ps[j + 1].get("o") in LINKED else done.get(j + 1)
            if man and following == nxt and (bare(ps[j]["t"]) + " ").startswith(name + " "):
                hits.add(man)
        if len(hits) == 1:
            man = hits.pop()
            settled_at[cur["id"]][0] = man
            out.append(_row(cur, 0, man, "taliq", {"previous": prev["id"]}))
    for row in out:
        counts[f"settled by {row['rule']}"] += 1
    return out, counts


# Al-Ṭūsī's shaykh's «أحمد بن محمد عن أبيه»: al-Mufīd (b. 336) and al-Ghaḍāʾirī could not hear
# Ibn ʿĪsā, whom the «أحمد بن محمد» convention names, so the step is one of the two Qummī sons
# who narrate from their fathers — Ibn al-Walīd's son or al-ʿAṭṭār's. Where the corpus prints the
# route in full it is Ibn al-Walīd's son every time (35 chains), and the father's next man
# confirms it where only Ibn al-Walīd takes from him: al-Ḥusayn b. al-Ḥasan b. Abān (al-Ṭūsī's
# own route to al-Ḥusayn b. Saʿīd's books), al-Ṣaffār, Saʿd, and Muḥammad b. Yaḥyā — who cannot
# be «his father» in a chain that then names him. Anything else is left one of the two.
SHAYKH_BEFORE = re.compile(r"(الشيخ|المفيد|الحسين بن عبيد الله)[^.:]{0,40}$")
LATE_AHMAD = {"n000220"}
IBN_WALID_SON, IBN_WALID, ATTAR_SON = "n031678", "n001068", "n016517"
IBN_WALID_TEACHERS = {"الحسين بن الحسن بن ابان", "سعد بن عبد الله", "محمد بن يحيي",
                      "محمد بن الحسن الصفار", "الصفار", "محمد بن الحسن"}
# «محمد بن يحيى عن عبد الله بن محمد [بن عيسى]» is al-Kulaynī's al-ʿAṭṭār, not al-Fārisī.
ATTAR, FARISI = "n034836", "n002000"


def routes(all_chains):
    """Links that a known route overrules, whatever the resolver said."""
    out = []
    for c in all_chains:
        steps = c["sp"]
        for i, s in enumerate(steps):
            name = bare(s["t"])
            nxt = bare(steps[i + 1]["t"]) if i + 1 < len(steps) else ""
            if name == "محمد بن يحيي" and s.get("p") == FARISI and nxt.startswith("عبد الله بن محمد"):
                out.append(dict(_row(c, i, ATTAR, "route", {}), relink=True, old=FARISI))
                continue
            if name != "احمد بن محمد" or not nxt.startswith("ابيه"):
                continue
            if not (s.get("p") in LATE_AHMAD or s.get("o") in ("several", "none")):
                continue
            if not SHAYKH_BEFORE.search(fold(c["text"][max(0, s["s"] - 60):s["s"]])):
                continue
            father = steps[i + 1]
            after = bare(steps[i + 2]["t"]) if i + 2 < len(steps) else ""
            if nxt == "ابيه محمد بن الحسن" or (nxt == "ابيه" and after in IBN_WALID_TEACHERS):
                out.append(dict(_row(c, i, IBN_WALID_SON, "route", {}), relink=True, old=s.get("p") or ""))
                if father.get("p") != IBN_WALID:
                    out.append(dict(_row(c, i + 1, IBN_WALID, "route", {}), relink=True,
                                    old=father.get("p") or ""))
            else:
                out.append(dict(_row(c, i, None, "route open", {}), relink=True, old=s.get("p") or "",
                                cands=[IBN_WALID_SON, ATTAR_SON]))
    return out


def _row(chain, i, man, rule, score):
    s = chain["sp"][i]
    return {"narration": chain["id"], "i": i, "s": s["s"], "e": s["e"], "t": s["t"],
            "name": bare(s["t"]), "kind": s.get("k"), "new": man, "rule": rule,
            "evidence": {k: v for k, v in score.items() if v}}


W = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def _english(ids):
    """English chains and resolver mentions for these narrations, for the aligner."""
    english, mentions = {}, {}
    from chain_mentions import not_a_man
    # The 21 books' run, and each book loaded since by its own run (tahdhib/ …).
    for run in [f"{W}/tmp/narrators_chains"] + sorted(glob.glob(f"{W}/tmp/narrators_chains/*/")):
        run = run.rstrip("/")
        if not os.path.exists(f"{run}/chains_served.jsonl") or not os.path.exists(f"{run}/resolved.jsonl"):
            continue
        with open(f"{run}/chains_served.jsonl") as handle:
            for line in handle:
                row = json.loads(line)
                if row["id"] in ids and row.get("chain_en"):
                    english[row["id"]] = row["chain_en"]
        with open(f"{run}/resolved.jsonl") as handle:
            for line in handle:
                row = json.loads(line)
                if row["id"] in ids:
                    mentions[row["id"]] = [m for m in row["mentions"]
                                           if m["kind"] != "text" and not not_a_man(m["text"])]
    return english, mentions


def apply(host, index, planned, narrators, live=False, log=None):
    """Stamp the settlements: the link, the step, and the English name where it aligns.
    Returns (narrations written, English links placed, failures)."""
    import urllib.request
    from chain_links_en import AGREE, link_chain, slots
    men = sorted({r["new"] for r in planned if r["new"]} | {p for r in planned for p in r.get("cands") or ()})
    slug_of, card = {}, {}
    for start in range(0, len(men), 500):
        for d in post(host, f"/{narrators}/_mget?_source_includes=slug,display_en,display_ar",
                      {"ids": men[start:start + 500]})["docs"]:
            if d.get("found"):
                slug_of[d["_id"]] = d["_source"].get("slug", "")
                card[d["_id"]] = {"p": d["_id"], "g": slug_of[d["_id"]], "h": d["_source"].get("display_en", ""),
                                  "n": d["_source"].get("display_ar", "")}
    by_narration = defaultdict(list)
    for row in planned:
        by_narration[row["narration"]].append(row)
    english, mentions = _english(set(by_narration))
    lines, before, placed, written = [], [], 0, 0
    for hid, rows in by_narration.items():
        doc = post(host, f"/{index}/_doc/{urllib.request.quote(hid)}?_source_includes="
                         "chain_links,chain_people,chain_links_en")["_source"]
        before.append({"_id": hid, **doc})
        steps = sorted(doc.get("chain_people") or [], key=lambda z: z["s"])
        at = {(r["s"], r["e"]): r for r in rows}
        links = list(doc.get("chain_links") or [])
        # A relink takes the old man's English link away by its place among his links: the
        # English chain names the men in the Arabic order.
        unlink_en, seen = [], Counter()
        for step in steps:
            row = at.get((step["s"], step["e"]))
            if row and row.get("relink") and row.get("old"):
                unlink_en.append((row["old"], seen[row["old"]], sum(1 for z in steps if z.get("p") == row["old"])))
            if step.get("p"):
                seen[step["p"]] += 1
        for step in steps:
            row = at.get((step["s"], step["e"]))
            if not row or (step.get("o") != "several" and not row.get("relink")):
                continue
            links = [z for z in links if (z["s"], z["e"]) != (step["s"], step["e"])]
            step.pop("rf", None)
            if not row["new"]:
                step.update({"p": "", "g": "", "o": "several",
                             "c": [card[p] for p in row["cands"] if p in card]})
                continue
            step.update({"p": row["new"], "g": slug_of.get(row["new"], ""), "o": "chosen"})
            step.pop("c", None)
            links.append({"s": step["s"], "e": step["e"], "t": step["t"], "p": row["new"], "g": step["g"]})
        links.sort(key=lambda z: z["s"])
        changed = {"chain_links": links, "chain_people": steps}
        have = list(doc.get("chain_links_en") or [])
        if unlink_en:
            for old, k, n_ar in unlink_en:
                olds = sorted((z for z in have if z["p"] == old), key=lambda z: z["s"])
                if len(olds) == n_ar:
                    have = [z for z in have if z is not olds[k]]
            changed["chain_links_en"] = sorted(have, key=lambda z: z["s"])
        # English: the aligner reads the chain against the Arabic names, which line up one to
        # one with the served steps; only the settled man's own name is taken from it.
        chain, said = english.get(hid), mentions.get(hid)
        if chain and said and len(said) == len(steps) and all(
                bare(m["text"]) == bare(z["t"]) for m, z in zip(said, steps)):
            fed = []
            for m, z in zip(said, steps):
                m = dict(m, outcome=z.get("o"))
                m.pop("person_id", None)
                m.pop("imam_id", None)
                if z.get("p"):
                    m["imam_id" if z["p"].startswith("i") else "person_id"] = z["p"]
                fed.append(m)
            places = slots(chain)
            found = link_chain(chain, places, fed, AGREE, slug_of, Counter()) if places else []
            wanted = {(bare(r["t"]), r["new"]) for r in rows if r["new"]}
            for link in found:
                if (bare(link.get("a", "")), link["p"]) not in wanted:
                    continue
                if any(not (link["e"] <= z["s"] or link["s"] >= z["e"]) for z in have):
                    continue
                have.append({k: link[k] for k in ("s", "e", "t", "p", "g")})
                placed += 1
            changed["chain_links_en"] = sorted(have, key=lambda z: z["s"])
        lines += [{"update": {"_index": index, "_id": hid}}, {"doc": changed}]
        written += 1
    if log:
        with open(log, "w") as handle:
            json.dump(before, handle, ensure_ascii=False)
    failures = 0
    if live:
        for start in range(0, len(lines), 400):
            payload = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines[start:start + 400])
            request = urllib.request.Request(host + "/_bulk", data=payload.encode(),
                                             headers={"Content-Type": "application/x-ndjson"})
            answer = json.load(urllib.request.urlopen(request, timeout=600))
            failures += sum(1 for item in answer["items"] if item["update"].get("error"))
        post(host, f"/{index}/_refresh")
    return written, placed, failures


def kit(planned, all_chains, host, narrators, out_dir, size=200, seed=20261223):
    """Blind packets: the settled man among the others it might have been, nothing marking ours."""
    from rijal_audit.chain_sample import card, PER_PACKET, CARDS
    rng = random.Random(seed)
    by_id = {c["id"]: c for c in all_chains}
    wider = fuller_men(all_chains)
    by_name = defaultdict(list)
    for row in planned:
        by_name[row["name"]].append(row)
    # every name at least once, the rest in proportion to how many it settles
    picked = [rng.choice(rows) for rows in by_name.values()]
    rest = [r for r in planned if r not in picked]
    picked += rng.sample(rest, max(0, min(len(rest), size - len(picked))))
    rng.shuffle(picked)
    items, key, men_needed = [], [], set()
    for n, row in enumerate(picked, 1):
        c = by_id[row["narration"]]
        step = c["sp"][row["i"]]
        others = [m for m in candidates(step, wider) if m != row["new"]]
        others.sort(key=lambda m: -row["evidence"].get(m, 0))
        pool = [row["new"]] + others[:CARDS - 1]
        rng.shuffle(pool)
        text = c["text"]
        lo = max(0, row["s"] - 160)
        hi = min(len(text), row["e"] + 120)
        chain = text[lo:row["s"]] + "⟦" + text[row["s"]:row["e"]] + "⟧" + text[row["e"]:hi]
        iid = f"set{n:03d}"
        item = {"id": iid, "book": c["book"], "chain": re.sub(r"\s+", " ", chain),
                "name_as_printed": row["t"], "choices": pool}
        if row["i"] == 0:
            # A chain that opens on a bare name may hang on the one before it (taʿlīq).
            book, n = number(row["narration"])
            before = by_id.get(f"{book}:{n - 1}")
            if before:
                item["previous_narration_opens"] = re.sub(r"\s+", " ", before["text"][:260])
        items.append(item)
        key.append({"id": iid, **row})
        men_needed |= set(pool)
    docs = {d["_id"]: d["_source"] for start in range(0, len(sorted(men_needed)), 500)
            for d in post(host, f"/{narrators}/_mget", {"ids": sorted(men_needed)[start:start + 500]})["docs"]
            if d.get("found")}
    os.makedirs(f"{out_dir}/packets", exist_ok=True)
    os.makedirs(f"{out_dir}/out", exist_ok=True)
    letters = "ABCDEF"
    for p, start in enumerate(range(0, len(items), PER_PACKET), 1):
        chunk = items[start:start + PER_PACKET]
        local = {}
        for it in chunk:
            for pid in it["choices"]:
                local.setdefault(pid, f"M{len(local) + 1}")
        packet = {"men": {m: card(docs[pid]) for pid, m in local.items() if pid in docs},
                  "items": [{**it, "choices": {letters[j]: local[pid] for j, pid in enumerate(it["choices"])}}
                            for it in chunk]}
        for it in chunk:
            for k in key:
                if k["id"] == it["id"]:
                    k["cards"] = {letters[j]: pid for j, pid in enumerate(it["choices"])}
        with open(f"{out_dir}/packets/v{p:02d}.json", "w") as handle:
            json.dump(packet, handle, ensure_ascii=False, indent=1)
    with open(f"{out_dir}/key.json", "w") as handle:
        json.dump(key, handle, ensure_ascii=False, indent=1)
    print(f"{len(items)} items, {len(by_name)} names, in {(len(items) + PER_PACKET - 1) // PER_PACKET} packets")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--es-host", default="http://localhost:9200")
    ap.add_argument("--index", default=HADITH)
    ap.add_argument("--narrators", default="rewayaat_narrators")
    ap.add_argument("--kit")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--log", default="chain_settle.json")
    ap.add_argument("--plan-only", action="store_true", help="write the plan and stop")
    ap.add_argument("--book", help="build the kit from this book's settlements only")
    ap.add_argument("--routes", action="store_true", help="first relink steps a known route overrules")
    args = ap.parse_args()
    all_chains = chains(args.es_host, args.index)
    if args.routes:
        fixed = routes(all_chains)
        print("  routes:", Counter((r["name"], r["new"]) for r in fixed).most_common())
        with open(args.log + ".routes", "w") as handle:
            json.dump(fixed, handle, ensure_ascii=False, indent=0)
        if not args.plan_only:
            written, english, failed = apply(args.es_host, args.index, fixed, args.narrators,
                                             live=args.live, log=args.log + ".routes.before")
            print(f"  {written:7,}  narrations {'re-routed' if args.live else 'to re-route'}"
                  f"; English links placed {english}" + (f"; {failed} failed" if failed else ""))
            if args.live:
                all_chains = chains(args.es_host, args.index)
    planned, counts = plan(all_chains, args.es_host, args.narrators)
    for label, n in sorted(counts.items()):
        print(f"  {n:7,}  {label}")
    by = Counter((r["name"], r["new"]) for r in planned)
    print("  most settled:", by.most_common(12))
    with open(args.log, "w") as handle:
        json.dump(planned, handle, ensure_ascii=False, indent=0)
    if args.kit:
        chosen = [r for r in planned if not args.book or r["narration"].startswith(args.book)]
        kit(chosen, all_chains, args.es_host, args.narrators, args.kit)
    if args.plan_only:
        return
    written, english, failed = apply(args.es_host, args.index, planned, args.narrators,
                                     live=args.live, log=args.log + ".before")
    print(f"  {written:7,}  narrations {'written' if args.live else 'to write'}"
          f"; English links placed {english}" + (f"; {failed} failed" if failed else ""))
    if not args.live:
        print("dry run — nothing written; pass --live")


if __name__ == "__main__":
    main()
