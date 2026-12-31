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
#: «سهل وعلي عن أبيه»: the father is ʿAlī's alone. «عن أبيهما» is the father of both.
HIS_KIN = {"ابيه", "جده", "عمه", "اخيه", "خاله", "امه", "ابنه"}
THEIR_KIN = {"ابيهما", "ابويهما", "ابيهم", "جدهما", "عمهما", "اخيهما"}
MY_KIN = {"عمي", "اخي", "خالي", "ابي", "جدي"}
#: Seen this many times more often with a man further on than with the next one, a narrator is
#: not taken to be handing on to the next one.
RATHER = 5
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

    def rather(self, upper, lower, later):
        """Whether he is known from `later` so much more than from `lower` that `lower` is in doubt."""
        near, far = self.pairs[who(upper), who(lower)], self.pairs[who(upper), who(later)]
        return far > 0 and far >= RATHER * near and (who(upper), who(lower)) not in self.stated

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
    return [m.start() for m in re.finditer(f"(?<![ء-ي{_MARK}])" + re.escape(step["t"]) + f"(?![ء-ي{_MARK}])",
                                           chain)] or \
        [m.start() for m in re.finditer(re.escape(step["t"]), chain)]


def named(mention):
    """Whether these words open as a name does. «يبول فيها الصبي» after «أو» does not."""
    words = [cm.bare(w) for w in mention["text"].split()]
    if words and words[0] in ("اله", "اما"):
        return False                         # «صلى الله عليه و آله», «و أما»
    return mention["kind"] != "name" or bool(words) and (
        words[0] in ("احدهما", "لقاسم") or bool(cm.LINK & set(words))
        or words[0] in cm.OPENERS or words[0] in cm.NAME_WORDS or cm.beside("و" + words[0]))


def steps_of(chain, people):
    """The steps of the chain: the stored ones, two men stored as one parted, missing men added.

    A stored step is kept as it is, with the man it was given. Only a step that holds a joining
    «و» is cut again, and its pieces carry no man: the link belonged to words nobody bears.
    """
    cut = [m for m in map(cm.tidied, cm.segment(chain)) if m["kind"] != "text" and named(m)]
    kept, at = [], -1
    for step in sorted(people or [], key=lambda s: s.get("s", 0)):
        spots = [s for s in _place(chain, step) if s >= at]
        if not spots or not step["t"].strip():
            continue
        if NO_MAN.match(" ".join(cm.bare(m.group()) for m in cm.WORD.finditer(step["t"]))):
            continue                         # «و آله», «وزاد فيه» stored as if they were men
        # «أبي» also stands inside «أحمد بن أبي عبد الله»: a place where a name opens comes first.
        opens = [s for s in spots if any(m["start"] - 3 <= s <= m["start"] + 1 for m in cut)]
        if not opens and any(m["start"] < s < m["end"] for m in cut for s in spots):
            continue
        spots = opens or spots
        # A name printed twice: the copy nearest the stored offset, allowing for the origin.
        start = min(spots, key=lambda s: (abs(s - step["s"]) if step["s"] <= len(chain) else 0, s))
        end = start + len(step["t"])
        inside = [m for m in cut if m["start"] < end and m["end"] > start]
        if len(inside) > 1:
            kept += [{"s": m["start"], "e": m["end"], "t": m["text"], "p": "", "k": m["kind"],
                      "new": "split"} for m in inside]
        else:
            lead = re.match(f"[{_MARK}]*", step["t"]).end()   # «َعلي»: the vowel of the «و»
            if inside and 0 < inside[0]["start"] - start <= 3:
                lead = inside[0]["start"] - start             # «عنه وأحمد»: the «و» is not his
            tail = re.search(r"\s+(?:وقد|واللفظ)$", step["t"])   # «أبي الخطاب وقد حدثني فلان»
            stop = tail.start() if tail else len(step["t"])
            kept.append({**step, "s": start + lead, "e": start + stop, "t": step["t"][lead:stop]})
        at = end
    for m in cut:
        if not any(s["s"] < m["end"] and s["e"] > m["start"] for s in kept):
            kept.append({"s": m["start"], "e": m["end"], "t": m["text"], "p": "", "k": m["kind"],
                         "new": "added"})
    return sorted(kept, key=lambda s: s["s"])


def joins(chain, steps):
    """How each step is tied to the one before: `rel` "from", "and" or "or", and what stands by it."""
    found = [{"rel": "head", "together": False, "verb": False, "again": False, "told": False,
              "said": False}]
    for before, step in zip(steps, steps[1:]):
        gap = [cm.bare(m.group()) for m in cm.WORD.finditer(chain[before["e"]:step["s"]])]
        gap = [{"وقد": "و", "فقد": "و"}.get(w, w) for w in gap if w and w != "قد"]
        rel = "from"
        if LIKE_IT & set(gap):
            rel = "second chain"
        elif "او" in gap and "عمن" not in gap:   # «عن حريز أو عمن رواه عن محمد»: one route, unsure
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
                      "again": any("رويت" in w for w in gap),
                      "told": bool(gap) and gap[-1] == "عن",
                      "said": gap == ["قال"]})
    return found


# A closed list on purpose: asking whether the words look like a name also throws out «هشيم», «الوشا»
NO_MAN = re.compile(r"و?(?:اله|زاد فيه|نص اخر|خبر اخر|حديث اخر|حديث طويل|قد|فقد|الا)$")


def by_name(gap):
    """«المعروف بابن مقبرة», «داود بن أبي يزيد وهو داود بن فرقد»: the man just named, named again."""
    words = [w for w in (cm.bare(m.group()) for m in cm.WORD.finditer(gap)) if w]
    return bool(words) and (words[-1] in cm.ALIAS or words[-1] in ("وهو", "هو"))


ASKED = re.compile(r"^و?(?:سال|سيل)")


def asked_from(chain, steps):
    """The first step that belongs to the question and not to the chain, or None.

    «عن أبي عبد الله عليه السلام في الرجل يؤذن وهو على ظهر الدابة»: after the Imam and «في» or a verb
    of asking the words are the report's own, unless someone is still handing it on further along.
    """
    def words(start, end):
        return [cm.bare(m.group()) for m in cm.WORD.finditer(chain[start:end])]
    gaps = [words(0, steps[0]["s"])] + [words(a["e"], b["s"]) for a, b in zip(steps, steps[1:])]
    asked = any(ASKED.match(w) for w in gaps[0])
    for at in range(1, len(steps)):
        gap, blessed = gaps[at], {"السلام", "صلي", "ع"} & set(gaps[at])
        imam = blessed or steps[at - 1].get("k") in ("imam", "honorific")
        if (imam and ("في" in gap or any(ASKED.match(w) for w in gap)) or blessed and asked and "عن" in gap):
            later = [w for g in gaps[at:] for w in g]
            return None if VERBS & {w.lstrip("و") for w in later} | TOGETHER & set(later) else at
    return None


def read(chain, people, book, evidence, hide_together=False):
    """The shape of one chain: its steps, and for each the steps he took from."""
    steps = steps_of(chain, people)
    question = asked_from(chain, steps) if steps else None
    text = steps[question:] if question else []
    steps = steps[:question] if question else steps
    known_as = [b for a, b in zip(steps, steps[1:]) if by_name(chain[a["e"]:b["s"]])]
    steps = [s for s in steps if s not in known_as]
    ties = joins(chain, steps)
    if hide_together:
        for tie in ties:
            tie["together"] = False
    total = len(steps)
    governed = bool(steps) and "عن" in [cm.bare(m.group()).lstrip("و")
                                       for m in cm.WORD.finditer(chain[:steps[0]["s"]])]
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
        if tie["said"] and any(one_man(steps[k], steps[at]) for k in range(at)):
            unclear.add(at)                  # «قال عتاب بن محمد: وحدثنا…»: an earlier man speaks again
            why[at] = "speaks again"
            closed |= open_ends
            open_ends = {at}
            continue
        if tie["rel"] == "from":
            joined = _meeting(at, open_ends, waiting, steps, ties, to, evidence, why, disputed)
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
            uppers, shares, reason = above[before], True, "or"
            if at + 1 < total and one_man(steps[before], steps[at + 1]):
                same[before] = at + 1        # «عن علي بن الحسن أو عن رجل عن علي بن الحسن بن فضال»
                for upper in sorted(uppers):
                    link(upper, at)
                why[at], open_ends = "or, through another", {at}
                continue
        else:
            uppers, shares, reason = _attach(
                at, steps, ties, above, book, evidence, governed,
                bool(_printed_again({before}, at, steps, ties)))
        why[at] = reason
        if uppers is None:
            unclear.add(at)
        for upper in sorted(uppers or ()):
            link(upper, at)
        if shares:
            open_ends.add(at)
            continue
        # «… عن ابن أبي عمير ومحمد بن يحيى عن أحمد جميعا عن ابن أبي عمير»: one man printed
        # twice. Where he stands again is where his route joins, whatever a later word joins.
        again = _printed_again(open_ends, at, steps, ties)
        if again:
            same.update(again)
            why.update(dict.fromkeys(again, "same man"))
        elif reason == "restart":
            closed |= open_ends              # «ورويته عن…»: the route before it is complete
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
              "text": [[s["s"], s["e"]] for s in text],      # words of the question, not men
              "aka": [[s["s"], s["e"]] for s in known_as],   # another name of the man before
              "closed": sorted(closed), "why": {str(k): v for k, v in sorted(why.items())}}
    split = any(tie["rel"] != "from" for tie in ties[1:])
    result["form"] = "unclear" if unclear else "branched" if split else "single"
    return result


def _printed_again(ends, at, steps, ties):
    """{his place: his later place} where the last man of a route is named again further on."""
    if len(ends) != 1:
        return {}
    end, lower = min(ends), _next_tie(ties, at)
    if lower is not None and lower == at + 1 and ties[lower]["together"]:
        return {}                            # «سعد والحميري جميعا عن…»: a pair, wherever else he stands
    for later in range(at + 1, len(steps)):
        if ties[later]["rel"] == "second chain" or ties[later]["again"]:
            return {}                        # the next route has its own men
        if one_man(steps[end], steps[later]):
            return {end: later}
    return {}


def one_man(first, second):
    """Whether two steps name one man: the same person, or one name the opening of the other."""
    if first.get("p") and second.get("p"):
        return first["p"] == second["p"]
    if first.get("k") not in ("name", "imam") or second.get("k") not in ("name", "imam"):
        return False                         # «أبيه» twice is two fathers
    short, long = sorted(([cm.bare(w) for w in step["t"].split()] for step in (first, second)),
                         key=len)
    # «سلام بن عبد الله» and «سلام بن عبد الله الهاشمي» are one man; «أحمد بن محمد» and «أحمد بن
    # محمد بن أبي نصر» need not be.
    more = long[len(short):]
    return len(short) > 1 and long[:len(short)] == short and not (more and more[0] in cm.LINK)


def _next_tie(ties, at):
    """The next step a «عن» or a verb introduces after `at`, stopping at another «و»."""
    for place in range(at + 1, len(ties)):
        if ties[place]["rel"] == "from":
            return place
    return None


def _route_above(place, above):
    """Everyone the report passed through on its way to this step, nearest first."""
    found, level = [], sorted(above[place])
    while level:
        found += [u for u in level if u not in found]
        level = sorted({u for low in level for u in above[low]})
    return found


def _attach(at, steps, ties, above, book, evidence, governed, again):
    """Where the man after «و» belongs: (the men who took from him, whether the man before him
    goes on to the same source, the reason). The first is None where nothing settles it.

    He can stand beside the man before him, or beside anyone further up, or open a route from the
    compiler. «محمد بن يعقوب عن عدة عن سهل وعلي عن أبيه» puts ʿAlī in the genitive for al-Kulaynī's
    sake, not for Sahl's, so a genitive rules out the compiler and nothing more — and not even
    him where the chain itself opens on «عن» (`governed`). `again` says the man before him is
    printed again further on, which is a route of his own and not a pair.
    """
    before = at - 1
    if ties[at]["again"]:
        return set(), False, "restart"
    near = set(above[before])
    words = {cm.bare(w) for w in steps[at]["t"].split()}
    if words & {"غيره", "غيرهما", "غير"}:
        return near, True, "others"
    if {"ابنا", "ابني"} & words:
        return near, True, "brothers"        # «الحسن ومحمد ابنا علي بن يوسف»
    lower = _next_tie(ties, at)
    if lower is None:
        return near, True, "end pair"        # nobody after them: the chain ends on men side by side
    if ties[at]["verb"]:
        if ties[at]["told"]:
            return {0}, False, "told me"     # «وأخبرني عن فلان»: the same shaykh speaks again
        return set(), False, "new report"    # «وحدثنا فلان»
    if near and steps[at].get("k") == "relative" and cm.bare(steps[at]["t"]) in MY_KIN:
        return None, False, "whose kin?"     # «وعمي»: his who is speaking, and several are
    kin = cm.bare(steps[lower]["t"].split()[0])
    if kin in THEIR_KIN:
        return near, True, "their father"
    his = kin in HIS_KIN and lower == at + 1
    mark = next((k for k in range(at + 1, len(ties)) if ties[k]["together"]
                 and not any(t["rel"] != "from" for t in ties[at + 1:k + 1])), None)
    # The text joins him further on than this, or the next man is the other's own father.
    waits = his or mark is not None and mark > lower
    onward = any(evidence.rather(steps[before], steps[lower], steps[k])
                 for k in range(lower + 1, len(steps)))
    if not near:                             # both are the compiler's own sources
        if onward and not waits and mark is None:
            return None, False, "join?"
        return near, not waits, "pair"
    route = _route_above(before, above)
    mine = case(steps[at]["t"])
    known = [u for u in route if evidence.took(steps[u], steps[at])]
    # Al-Ṭūsī opens chains with men of every age; only the compiler's own sources, or a man under
    # the same opening «عن», can start a route.
    heads = evidence.opens(book, steps[at]) and (governed or book not in ("Tahdhīb al-Aḥkām", "Al-Istibṣār"))
    if mine == "N" and not ties[before]["verb"]:
        if known and not heads:
            return None, False, "start?"
        return set(), False, "case"
    can_open = mine != "G" or governed
    spots = []                               # the places the evidence allows
    if set(known) & near and not again:
        spots.append(near)
    spots += [{u} for u in known if u not in near]
    if can_open and heads:
        spots.append(set())
    shared = not onward and not his and evidence.took(steps[before], steps[lower])
    reason = "attested"
    if not spots and not can_open and set(route) == near:
        spots, reason = [near], "case"       # the genitive leaves one place only
    elif not spots and again and can_open:
        spots, reason = [set()], "same man"
    elif not spots and not again and mark is not None and mark == lower:
        spots, reason = [near], "marked pair"    # «صفوان وفضالة جميعا عن…»
    elif not spots and not again and shared and not waits:
        spots, reason = [near], "shared"     # the man before him is known to take from the next
    if len(spots) > 1 and near in spots and shared and evidence.took(steps[at], steps[lower]):
        spots = [near]                       # both men are known to take from the next
    if len(spots) != 1:
        return None, False, "start?"
    if not spots[0]:
        return set(), False, "heads"
    if spots[0] != near:
        return spots[0], False, reason
    if shared or mark is not None and mark == lower:
        return near, not waits, reason
    if waits or onward or again:
        return near, False, reason
    return near, True, reason + ", alone"    # nothing says he goes anywhere but with his neighbour


def _meeting(at, open_ends, waiting, steps, ties, to, evidence, why, disputed):
    """The ends of earlier routes that come together at this step; they leave `waiting`."""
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
    kin = min(open_ends)
    if (len(open_ends) == 1 and kin == end + 2 and cm.bare(steps[kin]["t"].split()[0]) in HIS_KIN):
        return "past his father"             # «سهل وعلي عن أبيه عن ابن محبوب»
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
