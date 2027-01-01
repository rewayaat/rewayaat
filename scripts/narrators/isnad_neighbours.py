#!/usr/bin/env python3
"""Who stands next to whom in the chains this database actually holds.

The «In the same isnād» list on a narrator page is built from the chain indexes printed
in the rijāl books — al-Khūʾī's Muʿjam and Tanqīḥ al-Maqāl, mostly. Those indexes are a
summary of the books their authors read, and they are not the chains we serve: for Aḥmad
b. Idrīs the books give 66 names, while he stands in 1,093 resolved steps here, beside 121
men, 108 of whom no index names.

So this reads the corpus itself. Every narration carries `chain_links`, the spans the
resolver settled, each with the id of the man it names; sorted by where they fall in the
printed chain, consecutive spans are a man and the man he took from. Counting those pairs
over the whole corpus gives, for each narrator, who came immediately before and after him
and in how many narrations.

Two deliberate limits, both of them on the men no book index names at all — where an
index has named the pairing, `beside` reports it whatever the corpus says about the order
and however few times it holds it:

* A pairing seen in a single narration is not reported. Half of them are singletons, and a
  single pair is exactly what one mis-resolved name produces; the ones worth printing are
  the ones the corpus repeats. `LEAST_NARRATIONS` is that floor.
* The fourteen are skipped. They have their own section on the page, settled by different
  machinery, and a man who appears in both lists reads as two different claims about him.

What this cannot say is that a man was another's teacher. Standing next to someone in an
isnād is the same weak claim the book indexes make, which is why this feeds that section
rather than «narrates from».
"""
import json
import os
import re
import sys
import urllib.request
from collections import Counter, defaultdict

#: Report a pairing only once the corpus has it this many times over.
LEAST_NARRATIONS = 2

#: The fourteen, who are listed in their own section.
IMAM_PREFIX = "i"


def _post(host, path, body):
    request = urllib.request.Request(host + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(request))


#: How much stronger one direction must be before a pair the corpus holds both ways round is
#: printed at all. Ṣahl b. Ziyād beside al-ʿAṭṭār is 65 one way and 60 the other: that is
#: not a teacher and a pupil but a resolver that cannot tell two men apart, and printing
#: either direction would be a guess.
DOMINANT = 3

#: The words that may stand between a man and the man he took from. Anything else in the
#: gap means the two are not one step apart: an unresolved name («عن الحلبي عن»), an unnamed
#: link («عن رجل عن», «عن بعض أصحابه عن», «عمن ذكره»), a skipped stretch («رفعه»), or — most
#: often — «و», which joins two men who took from the same teacher, or two parallel chains:
#: al-Kāfī's «علي بن إبراهيم عن أبيه، ومحمد بن إسماعيل عن الفضل… جميعاً» read straight
#: through gave Ibrāhīm b. Hāshim a teacher in Muḥammad b. Ismāʿīl 173 times.
CONNECTORS = {"عن", "قال", "قالا", "حدثنا", "حدثني", "حدثنى", "اخبرنا", "اخبرني", "اخبرنى",
              "سمعت", "جميعا", "انه", "يقول", "يرفعه"}
_HONORIFIC = re.compile(r"(رحمهما|رحمهم|رحمه) الله|رض[يى] الله عن(هما|هم|ه)|قدس سره|"
                        r"رحمة الله عليه|عليه الرحمة|\bره\b|\bرض\b")
_MARKS = re.compile("[\u064B-\u0652\u0670\u0640]")
_PUNCT = re.compile(r"[،,:؛.()\[\]«»\"'\-–—/]")


def _fold(text):
    text = _MARKS.sub("", text or "")
    text = text.replace("ی", "ي").replace("ک", "ك").replace("أ", "ا").replace("إ", "ا")
    text = _PUNCT.sub(" ", text)
    return _HONORIFIC.sub(" ", text)


def joined(gap):
    """True when the text between two named men says only that one took from the other."""
    words = _fold(gap).split()
    return all(word in CONNECTORS for word in words)


def _locate(text, span):
    """Where a span's words really are. About one span in fourteen is stored a character
    early, which would hand the gap a stray letter of the name beside it."""
    start, end, words = span.get("s", 0), span.get("e", 0), span.get("t")
    if not words or text[start:end] == words:
        return start, end
    found = text.find(words, max(0, start - 4), end + 4 + len(words))
    return (found, found + len(words)) if found >= 0 else (start, end)


#: Whose book it is: the man each chain in it was heard by. A compiler is never printed in
#: his own chains, so the indexes never list al-Kulaynī among his shaykhs' pupils, and his
#: page listed no teachers from al-Kāfī at all. Al-Faqīh is left out: its chains open with
#: the author of the source al-Ṣadūq took the narration from («روى زرارة»), not with his
#: shaykh. So are the books whose chains are not the compiler's (Mishkāt, the Muʿjam).
COMPILERS = {
    "Al-Kāfi": "n001052",
    "Al-Amālī": "n001075", "Al-Khiṣāl": "n001075", "Thawāb al-Aʿmāl wa ʿiqāb al-Aʿmāl": "n001075",
    "Maʿānī al-ʾAkhbār": "n001075", "ʿUyūn akhbār al-Riḍā": "n001075", "Al-Tawḥīd": "n001075",
    "Ṣifāt al-Shīʿa": "n001075", "Faḍaʾil al-Shīʿa": "n001075",
    "Kāmil al-Ziyārāt": "n000339",
    "Kitāb al-Ghayba": "n001093",
    "Kitāb al-Zuhd": "n067140", "Kitāb al-Muʾmin": "n067140",
}
#: Al-Istibṣār is al-Ṭūsī's own selection from Tahdhīb al-Aḥkām, so a chain in it is as a rule
#: one Tahdhīb already prints: one witness, not two. Its narrations are counted and listed like
#: any other, but where another book holds a pair, that book alone says which way round it is.
#: Counted twice, the one line printing Muʿāwiya b. Wahb ahead of Ṣafwān («موسى بن القاسم عن
#: معاوية بن وهب عن صفوان») outweighed the five that print him after.
REPEATS = {"Al-Istibṣār"}
_OPENING = re.compile(r"^[\s\d٠-٩\-–.:,،()]*(?:(?:حدثنا|حدثني|اخبرنا|اخبرني)[\s:،,]*)?$")


_IDDA = re.compile(r"عده من اصحابنا|جماعه من اصحابنا")
#: How often a man must open the book's chains after «عدة» to count as a head of the ʿidda.
IDDA_HEAD = 10
#: How many chains must place a man before his median place is read.
LEAST_PLACES = 5


def opens_the_chain(prefix):
    """Only a number and «حدثنا» stand before the first name: he is the compiler's shaykh.
    «عدة من أصحابنا عن», «وبهذا الإسناد عن» and a name left unread do not qualify."""
    folded = _fold(prefix or "").replace("ی", "ي")
    return bool(_OPENING.match(folded))


_AND = re.compile(r"(?<!\S)و(?=\s|عن|حدث|اخبر|$)")


def joins(source, links):
    """Who took from whom, as `chain_shape` records it, for a chain that splits: (the steps, as
    pairs of places in `links`; the places of men no one in the chain took from), or None.

    Printed order is not enough there: «علي بن إبراهيم عن أبيه، ومحمد بن إسماعيل عن الفضل، جميعا
    عن ابن أبي عمير» has Ibrāhīm b. Hāshim take from Ibn Abī ʿUmayr with two men printed between,
    and read by order alone that step was lost. None where the chain is straight, where the shape
    was made for other steps, or where the text leaves the joins open; order is then read, which
    counts only men with «عن» between them.
    """
    shape, people = source.get("chain_shape"), source.get("chain_people") or []
    if not shape or shape.get("unclear") or [p["s"] for p in people] != shape.get("at"):
        return None
    text = source.get("arabic") or ""
    place = {link["s"]: n for n, link in enumerate(links)}
    steps, taken = [], set()
    for i, to in enumerate(shape["to"]):
        for j in to:
            taken.add(j)
            if people[i]["s"] not in place or people[j]["s"] not in place:
                continue
            _, end = _locate(text, people[j - 1])
            start, _ = _locate(text, people[j])
            gap = text[end:start]
            # «رفعه», or a word nobody read, before the man taken from is a step not stated.
            if joined(gap if j == i + 1 else _AND.sub("", _fold(gap))):
                steps.append((place[people[i]["s"]], place[people[j]["s"]]))
    heads = []
    for j in range(1, len(people)):
        if j not in taken and people[j]["s"] in place:
            _, end = _locate(text, people[j - 1])
            start, _ = _locate(text, people[j])
            if not _AND.sub("", _fold(text[end:start])).split():
                heads.append(place[people[j]["s"]])
    return steps, heads


def parts(source):
    """The narration's own chain and each chain printed after it, every one as a source of its own
    with its links. `chain_links` holds the links of all of them in printed order, and read as one
    line it would make the last man of the first chain a pupil of the first man of the next."""
    links = sorted(source.get("chain_links") or [], key=lambda span: span.get("s", 0))
    more = source.get("chain_more") or []
    if not more:
        return [(source, links)]
    found = []
    for people, shape in [(source.get("chain_people") or [], source.get("chain_shape"))] + [
            (chain["people"], chain.get("shape")) for chain in more]:
        own = {man["s"] for man in people}
        found.append((dict(source, chain_people=people, chain_shape=shape),
                      [link for link in links if link["s"] in own]))
    return found


def _spans(source, links, narration):
    text = source.get("arabic") or ""
    spans = [dict(span, h=narration) for span in links]
    if spans:
        start, _ = _locate(text, spans[0])
        spans[0]["opens"] = opens_the_chain(text[:max(start, 0)])
        spans[0]["after_idda"] = bool(_IDDA.search(
            _fold(text[:max(start, 0)]).replace("ة", "ه")))
        spans[0]["book"] = source.get("book")
        spans[0]["joins"] = joins(source, links)
    for previous, span in zip(spans, spans[1:]):
        _, end = _locate(text, previous)
        start, _ = _locate(text, span)
        span["joined"] = joined(text[end:start]) if start >= end else True
    return spans


def _chains(host, index):
    """Every narration's resolved chain, in printed order, one page held at a time.

    Each span after the first carries `joined`: whether the text between it and the span
    before says only that the one took from the other.
    """
    page = _post(host, f"/{index}/_search?scroll=5m",
                 {"size": 500, "_source": ["chain_links", "arabic", "book", "chain_people", "chain_shape",
                                         "chain_more"],
                  "query": {"exists": {"field": "chain_links"}}})
    scroll = page.get("_scroll_id")
    while True:
        hits = page["hits"]["hits"]
        if not hits:
            return
        for hit in hits:
            counted = set()                  # a pair two chains of one narration share is one witness
            for source, links in parts(hit["_source"]):
                spans = _spans(source, links, hit["_id"])
                if spans:
                    spans[0]["counted"] = counted
                yield spans
        page = _post(host, "/_search/scroll", {"scroll": "5m", "scroll_id": scroll})


def build(host="http://localhost:9200", index="rewayaat_hadith",
          least=LEAST_NARRATIONS):
    """{person id: {"before": {id: narrations}, "after": {id: narrations}}}.

    Both halves of a pair are recorded from one walk, so the result is symmetric: if B is
    counted after A, A is counted before B with the same number.
    """
    before = defaultdict(Counter)
    after = defaultdict(Counter)
    # Which narrations hold each pair, so a page can list them under the count it prints.
    held = defaultdict(lambda: defaultdict(set))
    # Pairs that share a narration's chain at all, side by side or not. An index that calls
    # two men teacher and pupil when the chains hold them together, always with someone
    # between, is summarising a longer line (relations_check reads this).
    together = defaultdict(Counter)
    steps = 0
    # Who is printed nearer the compiler, at any distance, in the chains that hold both. A
    # chain runs from the compiler back to the Imam, so the man printed first is the later
    # one: an index that calls him the other's teacher has the pair the wrong way round, or
    # the wrong man (relations_check.turn_by_order reads this).
    ahead = defaultdict(Counter)
    # The same three counts from the books that repeat another's chains (REPEATS), kept apart.
    again = defaultdict(Counter)
    ahead_again = defaultdict(Counter)
    # The compiler's shaykhs: the man a chain opens with, nothing but «حدثنا» before him. And
    # the men al-Kāfī opens chains with after «عدة من أصحابنا»: a chain that opens with one
    # of them bare is suspended (taʿlīq) from the one before, not heard from him directly —
    # al-Barqī opens 271 chains bare and 798 after the ʿidda, al-Kulaynī's own shaykhs at most 4.
    compiled = defaultdict(lambda: defaultdict(set))
    idda = defaultdict(Counter)
    # Each man's place: how many links he stands from the Imam who closes a chain, counted
    # back to the first «و» parallel. Its median is his generation as the chains print it,
    # which reaches men whose death years no book gives (relations_check.flag_places).
    places = defaultdict(list)
    for links in _chains(host, index):
        repeats = bool(links) and links[0].get("book") in REPEATS
        # The steps of this chain: as its shape records them, or else each man from the next.
        split = links[0].get("joins") if links else None
        steps_of = split[0] if split else [(n, n + 1) for n in range(len(links) - 1)
                                           if links[n + 1].get("joined", True)]
        # His place is read from the last line alone, split chain or not: it is a rough guide, used
        # to unlink names the books print, and more chains behind it unlinked ones they have right.
        if links and (links[-1].get("p") or "").startswith(IMAM_PREFIX):
            depth = 0
            for j in range(len(links) - 2, -1, -1):
                if not links[j + 1].get("joined", True):
                    break
                depth += 1
                who = links[j].get("p")
                if who and not who.startswith(IMAM_PREFIX):
                    places[who].append(depth)
        present = {span.get("p") for span in links
                   if span.get("p") and not span["p"].startswith(IMAM_PREFIX)}
        for one in present:
            for other in present:
                if one != other:
                    together[one][other] += 1
        # Within one unbroken line only: «عدة من أصحابنا عن أحمد بن محمد، وعلي بن إبراهيم عن
        # أبيه» prints ʿAlī b. Ibrāhīm after Ibn ʿĪsā in a parallel chain, not below him.
        segment, order = [], []
        for position, span in enumerate([] if split else links):
            if position and not span.get("joined", True):
                order.append(segment)
                segment = []
            who = span.get("p")
            if who and not who.startswith(IMAM_PREFIX) and who not in segment:
                segment.append(who)
        order.append(segment)
        pairs = set()
        if split:
            for n in range(len(links)):
                reached, line = set(), [n]
                for at in line:
                    for i, j in steps_of:
                        if i == at and j not in reached:
                            reached.add(j)
                            line.append(j)
                one = links[n].get("p")
                pairs.update((one, links[j]["p"]) for j in reached
                             if one and links[j].get("p") and one != links[j]["p"]
                             and not one.startswith(IMAM_PREFIX)
                             and not links[j]["p"].startswith(IMAM_PREFIX))
        for segment in order:
            for i, one in enumerate(segment):
                for other in segment[i + 1:]:
                    pairs.add((one, other))
        for one, other in pairs:
            if (other, one) not in pairs:
                (ahead_again if repeats else ahead)[one][other] += 1
        compiler = COMPILERS.get(links[0].get("book")) if links else None
        shaykh = links[0].get("p") if links else None
        if compiler and shaykh and shaykh != compiler and not shaykh.startswith(IMAM_PREFIX):
            if links[0].get("opens"):
                compiled[shaykh][compiler].add(links[0]["h"])
            elif links[0].get("after_idda"):
                idda[compiler][shaykh] += 1
        # «محمد بن يحيى عن أحمد، وعلي بن إبراهيم عن أبيه جميعا»: the compiler heard both.
        if split and compiler and (links[0].get("opens") or links[0].get("after_idda")):
            for n in split[1]:
                head = links[n].get("p")
                if head and head != compiler and not head.startswith(IMAM_PREFIX):
                    compiled[head][compiler].add(links[0]["h"])
        nexts = defaultdict(list)
        for i, j in steps_of:
            nexts[i].append(j)
        counted = links[0].get("counted", set()) if links else set()
        seen = set()
        for position, span in enumerate(links):
            who = span.get("p")
            if not who:
                continue
            steps += 1
            # «عنه» heading a chain points back at the man who headed the one before, and the
            # resolver guesses which: al-ʿAṭṭār was given al-Ṣādiq's companions for teachers
            # through it. Its step to the next man is not counted.
            if position == 0 and _fold(span.get("t") or "").split() in (["عنه"], ["وعنه"]):
                continue
            for other in nexts[position]:
                nxt = links[other].get("p")
                # A man the text prints at the head of both routes took from each teacher once.
                if split and (who, nxt) in seen or (who, nxt) in counted:
                    continue
                seen.add((who, nxt))
                # A name repeated across two spans is one man, not a pair. «أبيه» resolved
                # to the same id as the name before it is the common way that happens.
                if nxt and nxt != who:
                    after[who][nxt] += 1
                    before[nxt][who] += 1
                    if repeats:
                        again[who][nxt] += 1
                    if span.get("h"):
                        held[who][nxt].add(span["h"])
                        held[nxt][who].add(span["h"])
        counted |= seen
    only_again = [(one, other, count) for one, others in ahead_again.items()
                  for other, count in others.items()
                  if not ahead[one].get(other) and not ahead[other].get(one)]
    for one, other, count in only_again:
        ahead[one][other] = count

    def weight(one, other):
        """How many chains say `one` took from `other`: the other books' where they hold the
        pair at all, either way round, and the repeating books' only where they do not."""
        forth, back = after[one].get(other, 0), after[other].get(one, 0)
        own = forth - again[one].get(other, 0)
        return own if own or back - again[other].get(one, 0) else forth

    shaykhs = defaultdict(dict)
    for shaykh, by in compiled.items():
        for compiler, ids in by.items():
            suspended = idda[compiler].get(shaykh, 0)
            if suspended >= IDDA_HEAD and suspended >= len(ids) / 10:
                continue
            shaykhs[shaykh][compiler] = sorted(ids)
    import statistics
    place = {who: statistics.median(d) for who, d in places.items() if len(d) >= LEAST_PLACES}
    out = {}
    for who in set(before) | set(after) | set(together) | set(ahead) | set(shaykhs) | set(place):
        kept_before = {k: v for k, v in before[who].items()
                       if not k.startswith(IMAM_PREFIX) and weight(k, who) >= least
                       and weight(k, who) >= DOMINANT * weight(who, k)}
        kept_after = {k: v for k, v in after[who].items()
                      if not k.startswith(IMAM_PREFIX) and weight(who, k) >= least
                      and weight(who, k) >= DOMINANT * weight(k, who)}
        # And the same pairings with both limits lifted: every man the corpus ever stands
        # next to him, which way round and how often not asked. Neither limit holds once a
        # rijālī index has named the pairing itself. The order is then the book's claim and
        # not ours — the books put ʿAlī b. al-Ḥasan b. Faḍḍāl above Aḥmad b. Muhammad b.
        # Saʿīd where the corpus has him below, 51 times — and a lone co-occurrence is no
        # longer an unsupported singleton, because the index is the support.
        beside = Counter()
        beside.update(before[who])
        beside.update(after[who])
        beside = {k: v for k, v in beside.items() if not k.startswith(IMAM_PREFIX)}
        if (kept_before or kept_after or beside or together[who] or ahead[who] or shaykhs.get(who)
                or who in place):
            out[who] = {"before": kept_before, "after": kept_after, "beside": beside,
                        "ids": {k: sorted(v) for k, v in held[who].items() if k in beside},
                        "together": dict(together[who]),
                        # men he is printed ahead of (later than), and men printed ahead of him
                        "ahead_of": dict(ahead[who]),
                        "behind": {k: v[who] for k, v in ahead.items() if who in v},
                        # the compilers who heard from him: {compiler id: narration ids}
                        "compiled_by": shaykhs.get(who, {}),
                        "place": place.get(who)}
    return out, steps


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--es-host", default="http://localhost:9200")
    parser.add_argument("--index", default="rewayaat_hadith")
    parser.add_argument("--least", type=int, default=LEAST_NARRATIONS)
    parser.add_argument("--show", help="print one man's neighbours and stop")
    args = parser.parse_args()

    print("reading the chains this database serves", file=sys.stderr)
    table, steps = build(args.es_host, args.index, args.least)
    pairs = sum(len(v["before"]) + len(v["after"]) for v in table.values())
    print(f"{steps:,} resolved chain steps; {len(table):,} men have a neighbour the corpus "
          f"repeats; {pairs:,} pairings at {args.least}+ narrations")
    if args.show:
        print(json.dumps(table.get(args.show, {}), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
