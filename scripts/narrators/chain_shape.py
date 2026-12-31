#!/usr/bin/env python3
"""Reads who took from whom in a chain, where the chain splits and where it comes together.

A chain is printed as one line and is often not one line of men: «محمد بن يحيى عن أحمد بن محمد
وعلي بن إبراهيم عن أبيه عن الحسن بن محبوب» is two routes that meet at Ibn Maḥbūb. This turns the
line into edges: for each step, the steps he took from.

Two questions stand at every «و». Where does the man after it start: beside the man before him, or
at the head of a new route? And where do two routes meet? The text answers with «جميعا», «قالا»
and its case endings; other chains answer where the text does not. What neither settles is left
open and named in `unclear`; it is never guessed.
"""
from collections import Counter
import re

import chain_mentions as cm

#: «مثله» closes a report; the men after it are another chain for the same words.
LIKE_IT = {"مثله", "نحوه"}
TOGETHER = {"جميعا", "جميعهم", "كلاهما", "كلهم", "معا", "قالا", "قالوا"}
#: Words that hand the report from one man to the next. After the verbs the next man is the
#: subject and stands in the nominative; after «عن» he does not.
VERBS = {"حدثنا", "حدثني", "حدثه", "حدثهم", "اخبرنا", "اخبرني", "انبانا", "روي", "رواه", "اجازني"}
_MARK = "\u064b-\u0652\u0670\u0640"
_DIPTOTE = {"احمد", "ابراهيم", "اسماعيل", "اسحاق", "يونس", "يوسف", "يعقوب", "يحيي", "عثمان",
            "عمر", "سليمان", "صفوان", "معاويه", "معاوية", "حمزة", "طلحة", "زرارة", "فضالة"}
#: A pair of men has to be seen this often in unbranched chains to count.
SEEN = 1
#: And a man has to open this many of a book's chains to count as its compiler's own source.
HEADS = 3


class Evidence:
    """What the rest of the corpus and the rijāl books say of who took from whom."""

    def __init__(self):
        self.pairs = Counter()        # (pupil, teacher) side by side in unbranched chains
        self.stated = set()           # (pupil, teacher) named by a rijāl book
        self.heads = Counter()        # (book, man) opening an unbranched chain

    def took(self, upper, lower):
        pair = (who(upper), who(lower))
        return self.pairs[pair] >= SEEN or pair in self.stated

    def opens(self, book, step):
        return self.heads[book, who(step)] >= HEADS

    def learn(self, result, book):
        """Count the pairs of one unbranched chain."""
        steps = result["steps"]
        if steps:
            self.heads[book, who(steps[0])] += 1
        for upper, lower in zip(steps, steps[1:]):
            self.pairs[who(upper), who(lower)] += 1


def who(step):
    """The man, or the words where no man is known."""
    return step.get("p") or "~" + " ".join(cm.bare(w) for w in step["t"].split())


def case(words):
    """"N", "G" or "" for the case the vowels put a name in."""
    parts = words.split()
    first = cm.bare(parts[0])
    if first in ("ابو", "اخوه", "ابوه"):
        return "N"
    if first in ("ابي", "ابيه", "اخيه") and len(parts) + (first != "ابي") > 1:
        return "G"
    for word in parts[1:3]:
        if cm.bare(word) == "بن":
            if "\u064f" in word[1:]:
                return "N"
            if "\u0650" in word[1:]:
                return "G"
    last = re.search(f"[{_MARK}]+$", parts[0])
    if not last:
        return ""
    if re.search("[\u064f\u064c]", last.group()):
        return "N"
    if re.search("[\u0650\u064d]", last.group()):
        return "G"
    return "G" if "\u064e" in last.group() and first in _DIPTOTE else ""


def _place(chain, step):
    """Where a stored step stands in this text; its offset can count from another origin."""
    words = step["t"]
    found = [m.start() for m in re.finditer(re.escape(words), chain)]
    return found


def steps_of(chain, people):
    """The steps of the chain: the stored ones, two men stored as one parted, missing men added.

    A stored step is kept as it is, with the man it was given. Only a step that holds a joining
    «و» is cut again, and its pieces carry no man: the link belonged to words nobody bears.
    """
    cut = [m for m in map(cm.tidied, cm.segment(chain)) if m["kind"] != "text"]
    kept, at = [], -1
    for step in sorted(people or [], key=lambda s: s.get("s", 0)):
        spots = [s for s in _place(chain, step) if s >= at]
        if not spots or not step["t"].strip():
            continue
        # A name printed twice: the copy nearest the stored offset, allowing for the origin.
        start = min(spots, key=lambda s: (abs(s - step["s"]) if step["s"] <= len(chain) else 0, s))
        end = start + len(step["t"])
        inside = [m for m in cut if m["start"] < end and m["end"] > start]
        if len(inside) > 1:
            kept += [{"s": m["start"], "e": m["end"], "t": m["text"], "p": "", "k": m["kind"],
                      "new": "split"} for m in inside]
        else:
            lead = re.match(f"[{_MARK}]*", step["t"]).end()   # «َعلي»: the vowel of the «و»
            kept.append({**step, "s": start + lead, "e": end, "t": step["t"][lead:]})
        at = end
    for m in cut:
        if not any(s["s"] < m["end"] and s["e"] > m["start"] for s in kept):
            kept.append({"s": m["start"], "e": m["end"], "t": m["text"], "p": "", "k": m["kind"],
                         "new": "added"})
    return sorted(kept, key=lambda s: s["s"])


def joins(chain, steps):
    """How each step is tied to the one before: `rel` "from", "and" or "or", and what stands by it."""
    found = [{"rel": "head", "together": False, "verb": False, "again": False}]
    for before, step in zip(steps, steps[1:]):
        gap = [cm.bare(m.group()) for m in cm.WORD.finditer(chain[before["e"]:step["s"]])]
        gap = [w for w in gap if w]
        rel = "from"
        if LIKE_IT & set(gap):
            rel = "second chain"
        elif "او" in gap:
            rel = "or"
        elif gap and gap[-1] == "و" or not gap and re.search("و", chain[before["e"]:step["s"]]):
            rel = "and"
        else:
            # «عن فلان وعن فلان», «وحدثنا فلان»: the «و» is on the joining word itself, or loose
            # before it. «وقال» only carries the report on.
            for spot, word in enumerate(gap):
                carried = word[1:] if word.startswith("و") else ""
                loose = word == "و" and spot + 1 < len(gap)
                tied = gap[spot + 1] if loose else carried
                if tied == "عن" or tied in VERBS or tied.startswith("رويت"):
                    rel = "and"
        found.append({"rel": rel, "together": any(w in TOGETHER for w in gap),
                      "verb": any(w in VERBS or w[1:] in VERBS for w in gap),
                      "again": any("رويت" in w for w in gap)})
    return found


def read(chain, people, book, evidence, hide_together=False):
    """The shape of one chain: its steps, and for each the steps he took from."""
    steps = steps_of(chain, people)
    ties = joins(chain, steps)
    if hide_together:
        for tie in ties:
            tie["together"] = False
    total = len(steps)
    to = [set() for _ in steps]
    above = [set() for _ in steps]
    alt, unclear, why = [], set(), {}
    same = {}                                # a man printed again: his first place -> the later one
    closed = set()                           # where a chain ends before another begins
    disputed = set()

    def link(upper, lower):
        to[upper].add(lower)
        above[lower].add(upper)

    open_ends, waiting = {0} if steps else set(), []
    for at in range(1, total):
        tie = ties[at]
        if tie["rel"] == "from":
            joined = _meeting(at, open_ends, waiting, steps, ties, to, evidence, why, same, disputed)
            for upper in sorted(open_ends | joined):
                link(upper, at)
            open_ends = {at}
            continue
        before = at - 1
        if tie["rel"] == "second chain":
            for group in waiting:
                unclear |= {end for end in group if not to[end]}
            waiting = []
            closed |= open_ends
            open_ends = {at}
            why[at] = "second chain"
            continue
        if tie["rel"] == "or":
            if alt and alt[-1][-1] == before:
                alt[-1].append(at)
            else:
                alt.append([before, at])
            beside, reason = True, "or"
        else:
            beside, reason = _beside(at, steps, ties, above, waiting, book, evidence)
        why[at] = reason
        if beside is None:
            unclear.add(at)
        if beside:
            for upper in sorted(above[before]):
                link(upper, at)
            open_ends.add(at)
        else:
            waiting.append(open_ends)
            open_ends = {at}
    for group in waiting:
        unclear |= {end for end in group if not to[end]}
    for first in sorted(same, reverse=True):
        to[first] = set(to[same[first]])     # one man, so one set of teachers
        unclear.discard(first)
        if not to[first]:
            closed.add(first)
    result = {"steps": steps, "to": [sorted(s) for s in to], "alt": alt,
              "unclear": sorted(unclear), "same": sorted(map(list, same.items())),
              "closed": sorted(closed), "why": {str(k): v for k, v in sorted(why.items())}}
    split = any(tie["rel"] != "from" for tie in ties[1:])
    result["form"] = "unclear" if unclear else "branched" if split else "single"
    return result


def _next_tie(ties, at):
    """The next step a «عن» or a verb introduces after `at`, stopping at another «و»."""
    for place in range(at + 1, len(ties)):
        if ties[place]["rel"] == "from":
            return place
    return None


def _beside(at, steps, ties, above, waiting, book, evidence):
    """Whether the man after «و» stands beside the one before him. None where nothing says."""
    before = at - 1
    if ties[at]["again"]:
        return False, "restart"
    if cm.bare(steps[at]["t"].split()[0]) in ("غيره", "غيرهما", "غير"):
        return True, "others"
    if {"ابنا", "ابني"} & {cm.bare(w) for w in steps[at]["t"].split()[1:]}:
        return True, "brothers"             # «الحسن ومحمد ابنا علي بن يوسف»
    if not above[before]:
        return True, "pair"                 # both are the compiler's own sources
    if ties[at]["rel"] == "and" and ties[at]["verb"]:
        return False, "new report"          # «وحدثنا فلان»
    mine = case(steps[at]["t"])
    subject = ties[before]["verb"]
    under = any(evidence.took(steps[u], steps[at]) for u in above[before])
    heads = evidence.opens(book, steps[at])
    if mine == "N" and not subject:
        return False, "case, against evidence" if under and not heads else "case"
    if mine == "G":
        return True, "case, against evidence" if heads and not under else "case"
    if at == len(steps) - 1:
        return True, "pair"
    lower = _next_tie(ties, at)
    # Without vowels: his place is told by who else opens this book, and by whom the man above
    # is known to take from.
    if ties[lower]["together"] if lower else False:
        return (True, "marked") if under or not heads else (None, "start?")
    if under and not heads:
        return True, "attested"
    if heads and not under:
        return False, "heads"
    if lower and evidence.took(steps[before], steps[lower]) and not heads:
        return True, "attested"
    return None, "start?"


def _meeting(at, open_ends, waiting, steps, ties, to, evidence, why, same, disputed):
    """The ends of earlier routes that come together at this step; they leave `waiting`."""
    for group in list(waiting):
        # «… عن ابن أبي عمير ومحمد بن يحيى عن أحمد جميعا عن ابن أبي عمير»: one man printed twice.
        for place in [at, *sorted(open_ends)]:
            if len(group) == 1 and who(steps[place]) == who(steps[min(group)]):
                same[min(group)] = place
                why[min(group)] = "same man"
                waiting.remove(group)
                break
    if not waiting:
        return set()
    if ties[at]["together"]:
        ends = set()
        since = max(i for i in range(at) if ties[i]["rel"] in ("and", "or"))
        for group in list(waiting):
            # Of several routes, one may have met the last before the word: «علي عن أبيه ومحمد عن
            # الفضل عن ابن أبي عمير … جميعا عن سالمة». The word does not say, so it is not used.
            earlier = [k for k in range(since + 1, at) if ties[k]["rel"] == "from"
                       and any(evidence.took(steps[end], steps[k]) for end in group)]
            if len(waiting) > 1 and earlier:
                continue
            ends |= group
        waiting[:] = [group for group in waiting if not group <= ends]
        for end in ends:
            why[end] = "marked"
        return ends
    if any(tie["together"] for tie in _until_and(ties, at)):
        return set()                         # the text says further on where they meet
    ends = set()
    for group in list(waiting):
        reasons = {_joins_here(end, at, open_ends, steps, to, evidence, disputed) for end in group}
        if None in reasons or len(reasons) != 1:
            continue
        waiting.remove(group)
        for end in group:
            why[end] = next(iter(reasons))
        ends |= group
    return ends


def _until_and(ties, at):
    for tie in ties[at + 1:]:
        if tie["rel"] == "and":
            return
        yield tie


def _depth(end, to_upper):
    """How many men stand on the route down to `end`."""
    longest = 1
    for upper in to_upper.get(end, ()):
        longest = max(longest, 1 + _depth(upper, to_upper))
    return longest


def _joins_here(end, at, open_ends, steps, to, evidence, disputed):
    """The reason this step is where a waiting route joins, or None."""
    up = {}
    for upper, lowers in enumerate(to):
        for lower in lowers:
            up.setdefault(lower, []).append(upper)
    if not evidence.took(steps[end], steps[at]) or end in disputed:
        return None
    if {_depth(end, up)} == {_depth(other, up) for other in open_ends}:
        return "attested+equal"
    disputed.add(end)                        # he could have joined here; a later step proves nothing
    return None


def faults(result):
    """What is wrong with a shape, in words; an empty list is a sound one."""
    to, total, found = result["to"], len(result["steps"]), []
    if len(to) != total:
        found.append("a step has no entry")
    for upper, lowers in enumerate(to):
        if any(lower <= upper or lower >= total for lower in lowers):
            found.append(f"step {upper} takes from a step printed before him")
    ends = {i for i, lowers in enumerate(to) if not lowers}
    last = _tail(result) | set(result["closed"])
    for end in sorted(ends - last - set(result["unclear"])):
        found.append(f"step {end} ends without being marked unclear")
    return found


def _tail(result):
    """The last step and the men printed beside him."""
    to = result["to"]
    if not to:
        return set()
    last = len(to) - 1
    above = [upper for upper, lowers in enumerate(to) if last in lowers]
    beside = {lower for upper in above for lower in to[upper] if not to[lower]}
    tail = {last} | beside
    if not above:                            # a chain that is one step wide throughout
        tail |= {i for i, lowers in enumerate(to) if not lowers}
    return tail
