#!/usr/bin/env python3
"""Find the places a narration points at the Qur'an without quoting four words of it.

quoted_verses.py finds the long quotes and the English citations. This finds the rest,
as candidates for the span pass to confirm (none of them is shown to a reader unchecked):

* ``lead_in``     — a short quote straight after «في قول الله عز وجل», «قوله تعالى», «تلا هذه
                    الآية» and the like: «في قول الله عز وجل «إن الحسنات يذهبن السيئات»».
* ``surah``       — a surah by name or nickname, in either language: «سورة الأحقاف»,
                    «قل هو الله أحد», «المعوذتين», "Surah Feel", "the Opening Chapter".
* ``named_verse`` — «آية الكرسي», "the verse of the Throne", «آية التطهير».
* ``spelled_ref`` — "verse 255 of Chapter two".
* ``chapter``     — a chapter title that quotes or names a verse or surah.
* ``echo``        — a two-word Qur'anic phrase found in a single verse, or one the
                    narration shares with a verse it is already linked to («ثلاثة قروء»).

Every hit keeps the exact text it matched and the field it came from.

    python3 scripts/quranic-insights/verse_mentions.py --root tmp/qlight-v2
        # writes tmp/qlight-v2/verse_mentions.jsonl
"""

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict

from quoted_verses import tokens

# --- Arabic normalisation for marker search (not for verse matching) -------------------
DIA = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ‌-‏]")
FOLD = str.maketrans({"ی": "ي", "ک": "ك", "ٱ": "ا", "أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})


def plain(s):
    """Arabic without diacritics and with letter variants folded, keeping offsets: every
    character of the input maps to at most one character of the output."""
    out, idx = [], []
    for i, ch in enumerate(s or ""):
        if DIA.match(ch):
            continue
        out.append(ch.translate(FOLD))
        idx.append(i)
    return "".join(out), idx


def span_of(text, idx, a, b):
    return idx[a], idx[b - 1] + 1, text[idx[a]:idx[b - 1] + 1]


# --- lead-ins ------------------------------------------------------------------------
# Light-form token sequences (quoted_verses.light) that introduce a verse.
LEAD_INS = [("قوله",), ("قول", "لله"), ("تل", "هذه", "ليه"), ("قر", "هذه", "ليه"),
            ("نزلت", "هذه", "ليه"), ("هذه", "ليه"), ("لله", "يقول"), ("كمه", "قل", "لله"),
            ("وهو", "قول", "لله"), ("ذلك", "قول", "لله"), ("لن", "لله", "يقول")]
# Honorifics and fillers between the lead-in and the quote.
FILLER = {"عز", "وجل", "جل", "و", "تعلي", "تبرك", "وتعلي", "سبحنه", "جلله", "ثنوه", "في",
          "كتبه", "لنبيه", "عزوجل", "ذكره", "تقدست", "سموه", "سمه", "وعز", "محكم"}
# Words too common to anchor an echo, in light form.
COMMON = {"لله", "عليه", "عليهم", "رسول", "يوم", "لقيمه", "بسم", "لكن", "ولكن", "فيه", "فيهم",
          "كنت", "كن", "معهم", "لنس", "لذين", "لذي", "ذلك", "هذ", "قل", "قلو", "من", "لم", "علي",
          "لي", "ن", "ل", "كل", "شي", "لرحمن", "لرحيم", "ربك", "ربه", "يكون", "تكون", "لسموت", "ولرض", "لرض"}
STOP = {"قل", "فقل", "يعني", "يقول", "قلت", "فقلت", "ي"}

# --- surahs ----------------------------------------------------------------------------
NICK_AR = {"فاتحه الكتاب": 1, "ام الكتاب": 1, "ام القران": 1, "السبع المثاني": 1,
           "قل هو الله احد": 112, "قل يا ايها الكافرون": 109, "انا انزلناه": 97,
           "اذا زلزلت": 99, "اذا جاء نصر الله": 110, "الهاكم التكاثر": 102,
           "سبح اسم ربك الاعلي": 87, "هل اتي علي الانسان": 76, "المعوذتين": "113-114",
           "المعوذتان": "113-114", "الحواميم": "40-46", "المسبحات": "57,59,61,62,64"}
# A nickname that is also an everyday word counts only after «سورة», a preposition of
# reciting, or a verb of reciting.
NICK_AFTER_RECITE = {"الحمد": 1, "التوحيد": 112, "الاخلاص": 112, "القدر": 97, "يس": 36,
                     "الجحد": 109, "الدهر": 76, "الملك": 67, "الواقعه": 56}
RECITE = r"(?:سوره|بسوره|يقرا|قرا|اقرا|قرات|تقرا|يقرء|ب)\s*"
NAMED_AR = {"ايه الكرسي": "2:255", "ايه النور": "24:35", "ايه التطهير": "33:33",
            "ايه المباهله": "3:61", "ايه السخره": "7:54", "ايه الدين": "2:282",
            "ايه الموده": "42:23", "ايه الحجاب": "33:53", "ايه النجوي": "58:12",
            "ايه الولايه": "5:55", "ايه التبليغ": "5:67", "ايه الاكمال": "5:3",
            "خواتيم البقره": "2:285-286", "خاتمه سوره البقره": "2:285-286",
            "اخر سوره البقره": "2:285-286", "ايه الخمس": "8:41"}
NAMED_EN = [
    (r"\bay[aā]t[\s\-]*(?:u?l|al)?[\s\-]*kurs[iyīe]+\b|\bverse of (?:the )?throne\b|\bthrone verse\b", "2:255"),
    (r"\bverse of (?:purification|purity|tat-?h[iī]r)\b|\bay[aā]t al-?tath[iī]r\b", "33:33"),
    (r"\bverse of (?:mub[aā]hala|imprecation|malediction)\b", "3:61"),
    (r"\bverse of light\b|\bay[aā]t al-?n[uū]r\b", "24:35"),
    (r"\bverse of (?:sukhra|subjugation)\b", "7:54"),
    (r"\bverse of (?:mawadd?a|affection)\b", "42:23"),
    (r"\bverse of (?:wil[aā]ya|guardianship)\b", "5:55"),
    (r"\btwo protective (?:chapters|surahs?)\b|\bmu['’]?a?wwi[dz]h?at[ay]?n\b", "113-114"),
    (r"\bumm al-?(?:kit[aā]b|qur['’]?[aā]n)\b|\bopening chapter\b|\bf[aā]tihat? al-?kit[aā]b\b", "1"),
    (r"\bqul huwa all[aā]hu? ahad\b", "112"),
    (r"\binn[aā] anzaln[aā]hu\b", "97"),
    (r"\bh[aā][\s\-]?m[iī]m\b|\bhaw[aā]m[iī]m\b", "40-46"),
]
NAMED_EN = [(re.compile(p, re.I), t) for p, t in NAMED_EN]
EN_SURAH = re.compile(r"\b(?:[Ss][uū]ra[ht]?s?|[Cc]hapter)\s+(?:of\s+)?(?:the\s+)?"
                      r"((?:[Aa][lnstdrz]h?[\-\s’'])?[A-Z][\w'’\-]+)")

NUM_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
NUM_WORDS.update({"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
                  "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100})
NUM = r"(?:\d{1,3}|(?:one hundred(?: and)? )?(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[\s\-](?:one|two|three|four|five|six|seven|eight|nine))?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|one hundred))"
SPELLED = re.compile(rf"\bverses?\s+(?:no\.?\s*)?({NUM})(?:\s*(?:-|–|to|and)\s*({NUM}))?\s+(?:of|in)\s+(?:the\s+)?(?:s[uū]ra[ht]?|chapter)\s+(?:no\.?\s*)?({NUM})\b", re.I)


def number(s):
    s = s.lower().replace("-", " ").replace(" and ", " ")
    if s.isdigit():
        return int(s)
    total = 0
    for w in s.split():
        if w == "hundred":
            total = max(total, 1) * 100
        else:
            total += NUM_WORDS.get(w, 0)
    return total


def translit_key(name):
    """'Al-Fil', 'Feel', 'Fil' → 'fl'; 'Aa’la', "A'la" → 'al'."""
    s = unicodedata.normalize("NFKD", name.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"^(?:al|an|ash|at|ad|ar|as|az|adh|aal|ul)[\s\-'’]+", "", s)
    s = re.sub(r"[^a-z]", "", s)
    if not s:
        return ""
    s = s[0] + re.sub(r"[aeiouyw]", "", s[1:])
    return re.sub(r"(.)\1+", r"\1", s).rstrip("h") or s


def load_quran(path):
    verses, surah_en, surah_ar, ayahs = {}, {}, {}, Counter()
    for line in open(path):
        v = json.loads(line)
        verses[v["_id"]] = v
        n = v["surah_number"]
        ayahs[n] += 1
        for nm in (v.get("surah_name_english"), v.get("surah_name_english_transliteration")):
            if nm:
                surah_en.setdefault(translit_key(nm), n)
        a = plain(v.get("surah_name_arabic") or "")[0].replace("سوره", "").strip()
        surah_ar.setdefault(a, n)
        surah_ar.setdefault(re.sub(r"^ال", "", a), n)
    # Keys too short to tell surahs apart from words ('n' for Nun) need «Surah» before them,
    # which the regex requires anyway; drop the ones that collide.
    return verses, surah_en, surah_ar, ayahs


class Finder:
    def __init__(self, quran_path):
        self.verses, self.surah_en, self.surah_ar, self.ayahs = load_quran(quran_path)
        self.vt = {}
        self.grams = defaultdict(set)
        self.pair_verses = defaultdict(set)
        self.word_freq = Counter()
        self.corpus_pairs = Counter()   # filled by main(): narrations containing each pair
        for k, v in self.verses.items():
            t = [x[3] for x in tokens(v.get("text_arabic") or "")]
            self.vt[k] = t
            self.word_freq.update(t)
            for n in (2, 3):
                for i in range(len(t) - n + 1):
                    self.grams[tuple(t[i:i + n])].add(k)
            for a, b in zip(t, t[1:]):
                if len(a) >= 3 and len(b) >= 3:
                    self.pair_verses[(a, b)].add(k)

    def contains(self, k, seq):
        t, n = self.vt[k], len(seq)
        return any(t[m:m + n] == seq for m in range(len(t) - n + 1))

    def lead_ins(self, ar, quoted_ranges):
        tk = tokens(ar)
        lt = [x[3] for x in tk]
        out, i = [], 0
        while i < len(lt):
            hit = next((p for p in LEAD_INS if tuple(lt[i:i + len(p)]) == p), None)
            if not hit:
                i += 1
                continue
            j = i + len(hit)
            while j < len(lt) and lt[j] in FILLER:
                j += 1
            if j >= len(tk) or any(s <= tk[j][1] < e for s, e in quoted_ranges):
                i = j
                continue
            for n in range(min(8, len(lt) - j), 1, -1):
                seq = lt[j:j + n]
                if any(w in STOP for w in seq[1:]):
                    continue
                ks = {k for k in self.grams.get(tuple(seq[:2]), ()) if self.contains(k, seq)}
                if ks and (n >= 3 or len(ks) <= 3):
                    s, e = tk[j][1], tk[j + n - 1][2]
                    out.append({"source": "lead_in", "field": "arabic", "start": s, "end": e,
                                "text": ar[s:e], "targets": sorted(ks)[:6], "ambiguous": len(ks) > 1,
                                "lead_in": ar[tk[i][1]:tk[j - 1][2]] if j > i else ""})
                    break
            i = j + 1
        return out

    def surahs_ar(self, ar):
        p, idx = plain(ar)
        out = []
        for m in re.finditer(r"(?:^|(?<=\s))(?:ب|و|ف|ل)?(?:ال)?سوره\s+((?:ال)?[ء-ي]+(?:\s[ء-ي]+)?)", p):
            words = m.group(1).split()
            n = next((self.surah_ar[w] for w in (" ".join(words), words[0], re.sub("^ال", "", words[0]))
                      if w in self.surah_ar), None)
            if n:
                end = m.start(1) + len(words[0]) if words[0] in self.surah_ar or re.sub("^ال", "", words[0]) in self.surah_ar else m.end(1)
                s, e, t = span_of(ar, idx, m.start(), end)
                out.append({"source": "surah", "field": "arabic", "start": s, "end": e, "text": t, "targets": [f"surah:{n}"]})
        for name, n in NICK_AR.items():
            for m in re.finditer(r"(?:^|(?<=[\s«\"(]))(?:ب|و|ف|ل)?" + name + r"(?![ء-ي])", p):
                s, e, t = span_of(ar, idx, m.start(), m.end())
                out.append({"source": "surah", "field": "arabic", "start": s, "end": e, "text": t, "targets": [f"surah:{n}"]})
        for name, n in NICK_AFTER_RECITE.items():
            for m in re.finditer(RECITE + "(" + name + r")(?![ء-ي])", p):
                s, e, t = span_of(ar, idx, m.start(1), m.end(1))
                out.append({"source": "surah", "field": "arabic", "start": s, "end": e, "text": t, "targets": [f"surah:{n}"]})
        for name, vk in NAMED_AR.items():
            for m in re.finditer(r"(?:ال)?" + name.replace("ايه ", "ايه\\s+"), p):
                s, e, t = span_of(ar, idx, m.start(), m.end())
                out.append({"source": "named_verse", "field": "arabic", "start": s, "end": e, "text": t, "targets": [vk]})
        return out

    def surahs_en(self, text, field="english"):
        out = []
        for rx, target in NAMED_EN:
            for m in rx.finditer(text):
                tg = target if ":" in target else f"surah:{target}"
                out.append({"source": "named_verse" if ":" in target else "surah", "field": field,
                            "start": m.start(), "end": m.end(), "text": m.group(0), "targets": [tg]})
        for m in EN_SURAH.finditer(text):
            key = translit_key(m.group(1))
            if len(key) >= 2 and key in self.surah_en:
                out.append({"source": "surah", "field": field, "start": m.start(), "end": m.end(),
                            "text": m.group(0), "targets": [f"surah:{self.surah_en[key]}"]})
        for m in SPELLED.finditer(text):
            a, b, s = number(m.group(1)), number(m.group(2)) if m.group(2) else None, number(m.group(3))
            if 1 <= s <= 114 and 1 <= a <= self.ayahs[s]:
                tg = f"{s}:{a}" + (f"-{b}" if b and a < b <= self.ayahs[s] else "")
                out.append({"source": "spelled_ref", "field": field, "start": m.start(), "end": m.end(),
                            "text": m.group(0), "targets": [tg]})
        return out

    def echoes(self, ar, linked):
        """Two-word Qur'anic phrases found in one verse only, and words or phrases the
        narration shares with a verse it is already linked to."""
        tk = tokens(ar)
        lt = [x[3] for x in tk]
        out = []
        for i in range(len(lt) - 1):
            a, b = lt[i], lt[i + 1]
            ks = self.pair_verses.get((a, b))
            if not ks:
                continue
            if a in COMMON or b in COMMON or len(a) < 3 or len(b) < 3:
                continue
            rare = min(self.word_freq[a], self.word_freq[b])
            # Shared with a verse the narration is linked to: a phrase the Qur'an uses
            # sparingly («ثلاثة قروء», «الصفا والمروة»), not «يوم القيامة».
            hit = [k for k in ks if k in linked] if rare <= 40 and len(ks) <= 6 else []
            # Unlinked, the phrase must belong to one verse, be rare in the hadith, and
            # carry a word the Qur'an itself rarely uses («قصد السبيل», not «كيف يكون»).
            if not hit and len(ks) == 1 and self.corpus_pairs[(a, b)] <= 15 and rare <= 8:
                hit = list(ks)
            if hit:
                s, e = tk[i][1], tk[i + 1][2]
                out.append({"source": "echo", "field": "arabic", "start": s, "end": e, "text": ar[s:e],
                            "targets": sorted(hit)[:3], "linked": any(k in linked for k in hit)})
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="tmp/qlight-v2")
    args = ap.parse_args()
    root = args.root
    f = Finder(f"{root}/sources/quran.jsonl")
    quoted = {}
    for line in open(f"{root}/quoted_verses.jsonl"):
        d = json.loads(line)
        quoted[d["hadith_id"]] = [(q["start"], q["end"]) for q in d["quotes"] if q["field"] == "arabic"]
    linked = {}
    for line in open(f"{root}/insights_v2.jsonl"):
        d = json.loads(line)
        linked[d["hadith_id"]] = set(d["top_verse_keys"])
    for line in open(f"{root}/sources/hadith.jsonl"):
        lt = [x[3] for x in tokens(json.loads(line).get("arabic") or "")]
        f.corpus_pairs.update(set(zip(lt, lt[1:])))
    stats = Counter()
    with open(f"{root}/verse_mentions.jsonl", "w") as out:
        for line in open(f"{root}/sources/hadith.jsonl"):
            h = json.loads(line)
            hid, ar, en, ch = h["_id"], h.get("arabic") or "", h.get("english") or "", h.get("chapter") or ""
            ms = f.lead_ins(ar, quoted.get(hid, []))
            ms += f.surahs_ar(ar)
            ms += f.surahs_en(en)
            ms += f.surahs_en(ch, "chapter")
            ms += [m for m in f.echoes(ar, linked.get(hid, set()))
                   if not any(s <= m["start"] < e for s, e in quoted.get(hid, []))]
            if re.search(r"\b\d{1,3}\s*:\s*\d{1,3}\b|words? of allah|saying of allah", ch, re.I):
                ms.append({"source": "chapter", "field": "chapter", "start": 0, "end": len(ch), "text": ch, "targets": []})
            if ms:
                for m in ms:
                    stats[m["source"]] += 1
                stats["narrations"] += 1
                out.write(json.dumps({"hadith_id": hid, "book": h.get("book"), "mentions": ms}, ensure_ascii=False) + "\n")
    for k in sorted(stats):
        print(f"{k}: {stats[k]}")


if __name__ == "__main__":
    main()
