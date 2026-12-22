#!/usr/bin/env python3
"""Footnotes that explain a book's own shorthand, by rule, each one citing where it comes from.

The compilers explained their shorthand once, at the end of a book or in the narration before,
and then used it thousands of times. These notes put the explanation where it is used. They
never change the narration's text. Each note is its own <p class="aid" data-aid="RULE">, so a
re-run replaces its own notes and leaves the editorial notes (al-Ṭūsī's remarks, the
translator's) as they are.

Rules:
  idda    «عدة من أصحابنا» in al-Kāfī (and in al-Kulaynī's chains quoted elsewhere): who the
          group is, by al-Kulaynī's own lists as al-ʿAllāma al-Ḥillī reports them.
  mithl   a narration whose text is only «مثله» / «نحوه» / «مثل ذلك»: a link to the narration whose
          wording it borrows, the nearest one before it that is not itself only «مثله».
  voice   the compiler stepping out of the narration to comment («قال مصنف هذا الكتاب»، «قال
          محمد بن يعقوب»): where his own words start. The text is left as printed.

    python3 scripts/notes/reading_aids.py build --out DIR [--es-host --index]
"""
import argparse
import collections
import html
import json
import os
import re
import urllib.request

MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
KHULASA = ("al-ʿAllāma al-Ḥillī, <i>Khulāṣat al-aqwāl</i>, al-fāʾida al-thālitha",
           "العلامة الحلي، خلاصة الأقوال، الفائدة الثالثة")

# Al-Kulaynī's lists, keyed on the man the group narrates from (Khulāṣat al-aqwāl, al-fāʾida al-thālitha).
IDDA = {
    "ibn_isa": {
        "from_en": "Aḥmad b. Muḥammad b. ʿĪsā", "from_ar": "أحمد بن محمد بن عيسى",
        "en": ["Muḥammad b. Yaḥyā", "ʿAlī b. Mūsā al-Kumandānī", "Dāwūd b. Kūra", "Aḥmad b. Idrīs",
               "ʿAlī b. Ibrāhīm b. Hāshim"],
        "ar": "محمد بن يحيى وعلي بن موسى الكمنداني وداود بن كورة وأحمد بن إدريس وعلي بن إبراهيم بن هاشم",
    },
    "barqi": {
        "from_en": "Aḥmad b. Muḥammad b. Khālid al-Barqī", "from_ar": "أحمد بن محمد بن خالد البرقي",
        "en": ["ʿAlī b. Ibrāhīm", "ʿAlī b. Muḥammad b. ʿAbd Allāh b. Udhayna", "Aḥmad b. ʿAbd Allāh b. Umayya",
               "ʿAlī b. al-Ḥasan"],
        "ar": "علي بن إبراهيم وعلي بن محمد بن عبد الله ابن أذينة وأحمد بن عبد الله بن أمية وعلي بن الحسن",
    },
    "sahl": {
        "from_en": "Sahl b. Ziyād", "from_ar": "سهل بن زياد",
        "en": ["ʿAlī b. Muḥammad b. ʿAllān", "Muḥammad b. Abī ʿAbd Allāh", "Muḥammad b. al-Ḥasan",
               "Muḥammad b. ʿAqīl al-Kulaynī"],
        "ar": "علي بن محمد بن علان ومحمد بن أبي عبد الله ومحمد بن الحسن ومحمد بن عقيل الكليني",
    },
}


def plain(text):
    text = MARKS.sub("", text or "")
    text = re.sub("[إأآٱ]", "ا", text).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", text)


def idda_from(arabic):
    """Who «عدة من أصحابنا» narrate from here: list keys in the order named, or 'bare' for a lone «أحمد بن محمد»."""
    t = plain(arabic)
    m = re.search(r"عده من اصحابنا[،,]?\s*(?:منهم\s+[^،]+?\s+)?عن\s+(.{0,90})", t)
    if not m:
        return None
    after = m.group(1)
    found = []
    for piece in re.split(r"\s+و(?=سهل|احمد)|،\s*و?", after.split(" عن ")[0] if " جميعا" not in after else after.split(" جميعا")[0]):
        p = piece.strip()
        if p.startswith("سهل بن زياد"):
            found.append("sahl")
        elif re.match(r"احمد بن محمد بن عيسي|احمد بن محمد الاشعري", p):
            found.append("ibn_isa")
        elif re.match(r"احمد بن محمد بن خالد|احمد بن ابي عبد الله|احمد بن محمد البرقي", p):
            found.append("barqi")
        elif re.match(r"احمد بن محمد\b", p):
            found.append("bare")
    return list(dict.fromkeys(found)) or None


def idda_note(keys):
    lists = [IDDA[k] for k in keys if k in IDDA]
    if not lists:
        return None
    en = " ".join(f"When the group narrates from {d['from_en']}, it is {', '.join(d['en'][:-1])} and {d['en'][-1]}."
                  for d in lists)
    ar = " ".join(f"وإذا روت العدة عن {d['from_ar']} فهم {d['ar']}." for d in lists)
    return (f"<b>“A group of our companions”</b> (<i>ʿidda min aṣḥābinā</i>): al-Kulaynī said whom he meant. "
            f"{en} ({KHULASA[0]})",
            f"<b>«عدة من أصحابنا»</b>: بيّن الكليني من أراد بهم. {ar} ({KHULASA[1]})")


INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
MITHL = re.compile(r"(?:ب?مثله|نحوه|مثل ذلك|بنحوه)\s*[.:،]?\s*$")


def only_mithl(arabic):
    """'mithl' / 'nahw' when the narration gives its chain and then only «مثله» or «نحوه»."""
    t = re.sub(r"[\s.:\"»«)]+$", "", MARKS.sub("", arabic or "")).strip()
    m = MITHL.search(t)
    if not m or " عن " not in t:
        return None
    last = t[:m.start()].rsplit(" عن ", 1)[-1]          # the last man named, up to the marker
    if len(last) > 70 or re.search(r"\bقال|\bقلت|\bسألت|\bسالت|\bيقول", last):
        return None                                      # someone speaks: the text is more than «مثله»
    return "nahw" if "نحوه" in m.group(0) else "mithl"


def split_id(_id):
    head, _, num = _id.rpartition(":")
    return head, int(num) if num.isdigit() else None


def mithl_note(kind, ref, label_en, label_ar):
    word_en = ("“Something like it” (<i>naḥwahu</i>)", "close to that of") if kind == "nahw" else \
              ("“The like of it” (<i>mithlahu</i>)", "that of")
    word_ar = "«نحوه»" if kind == "nahw" else "«مثله»"
    close_ar = "قريب من متن" if kind == "nahw" else "متن"
    return (f"<b>{word_en[0]}</b>: only the chain is given here. The wording is {word_en[1]} "
            f'<a href="/hadith/{ref}">{label_en}</a>.',
            f'<b>{word_ar}</b>: ذكر المصنف السند وحده هنا، والمتن {close_ar} <a href="/ar/hadith/{ref}">{label_ar}</a>.')


COMPILER = {  # book → (English, Arabic) name of the man whose comment it is
    "Al-Kāfi": ("al-Kulaynī", "الكليني"), "Tahdhīb al-Aḥkām": ("al-Ṭūsī", "الطوسي"),
    "Kitāb al-Ghayba": None,               # two books of this name (al-Nuʿmānī's and al-Ṭūsī's): decided by id
}
SADUQ = ("al-Ṣadūq", "الصدوق")
VOICE = re.compile(r"(?:قال|يقول)\s+(?:مصنف|مؤلف)\s+هذا\s+الكتاب|قال\s+محمد\s+بن\s+يعقوب|قال\s+محمد\s+بن\s+علي\s+(?:بن\s+الحسين\s+)?مؤلف")


def voice(book, _id, arabic):
    t = MARKS.sub("", arabic or "")
    m = VOICE.search(t)
    if not m or m.start() < 15:
        return None                                       # at the very start it introduces the book, not a comment
    who = COMPILER.get(book, SADUQ)
    if who is None:
        who = ("al-Ṭūsī", "الطوسي") if "Tusi" in _id else ("al-Nuʿmānī", "النعماني")
    opening = " ".join(t[m.start():].split()[:5])
    return who, opening


def voice_note(who, opening):
    said = ("“Muḥammad b. Yaʿqūb says”" if "يعقوب" in opening else
            "“Muḥammad b. ʿAlī, the author, says”" if "محمد بن علي" in opening else "“The author of this book says”")
    return (f"<b>The compiler’s own words</b>: from {said} on, {who[0]} is commenting; that part is his, "
            f"not the narration.",
            f"<b>كلام المصنف</b>: من قوله «{opening}…» فما بعده كلام {who[1]}، وليس من الحديث.")


def wrap(rule, text):
    return f'<p class="aid" data-aid="{rule}">{text}</p>'


def scan(host, index, books):
    body = {"size": 1000, "_source": ["arabic", "book", "chain_people"],
            "query": {"terms": {"book": books}}, "sort": ["_doc"]}
    r = urllib.request.Request(f"{host}/{index}/_search?scroll=5m", data=json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    page = json.load(urllib.request.urlopen(r, timeout=300))
    while page["hits"]["hits"]:
        yield from page["hits"]["hits"]
        r = urllib.request.Request(f"{host}/_search/scroll", data=json.dumps(
            {"scroll": "5m", "scroll_id": page["_scroll_id"]}).encode(), headers={"Content-Type": "application/json"})
        page = json.load(urllib.request.urlopen(r, timeout=300))


VOICE_BOOKS = ["Al-Kāfi", "Man Lā Yaḥḍuruh al-Faqīh", "Al-Amālī", "Al-Khiṣāl", "Al-Tawḥīd", "ʿUyūn akhbār al-Riḍā",
               "Maʿānī al-ʾAkhbār", "Thawāb al-Aʿmāl wa ʿiqāb al-Aʿmāl", "Ṣifāt al-Shīʿa", "Faḍaʾil al-Shīʿa",
               "Tahdhīb al-Aḥkām"]


def fetch_ids(host, index, ids):
    body = {"size": len(ids), "_source": ["arabic", "number"], "query": {"ids": {"values": ids}}}
    r = urllib.request.Request(f"{host}/{index}/_search", data=json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    return {h["_id"]: h["_source"] for h in json.load(urllib.request.urlopen(r, timeout=300))["hits"]["hits"]}


def mithl_rule(a, out, counts):
    books = ["Al-Kāfi", "Tahdhīb al-Aḥkām", "Kāmil al-Ziyārāt", "Man Lā Yaḥḍuruh al-Faqīh", "Al-Amālī", "Al-Khiṣāl",
             "Al-Tawḥīd", "ʿUyūn akhbār al-Riḍā", "Maʿānī al-ʾAkhbār", "Thawāb al-Aʿmāl wa ʿiqāb al-Aʿmāl",
             "Kitāb al-Ghayba"]
    found = [(h["_id"], only_mithl(h["_source"]["arabic"])) for h in scan(a.es_host, a.index, books)]
    found = [(i, k) for i, k in found if k]
    for _id, kind in found:
        head, num = split_id(_id)
        if num is None:
            continue
        back = fetch_ids(a.es_host, a.index, [f"{head}:{n}" for n in range(num - 1, max(num - 8, 0), -1)])
        ref = next((f"{head}:{n}" for n in range(num - 1, max(num - 8, 0), -1)
                    if f"{head}:{n}" in back and not only_mithl(back[f"{head}:{n}"]["arabic"])), None)
        if not ref:
            counts["mithl:no earlier full narration"] += 1
            continue
        counts[f"mithl:{kind}"] += 1
        n = ref.rpartition(":")[2]
        en, ar = mithl_note(kind, ref, f"narration {n}", f"الحديث {n.translate(INDIC)}")
        out.write(json.dumps({"id": _id, "rule": "mithl", "en": wrap("mithl", en), "ar": wrap("mithl", ar),
                              "ref": ref}, ensure_ascii=False) + "\n")


def build(a):
    os.makedirs(a.out, exist_ok=True)
    counts = collections.Counter()
    with open(f"{a.out}/aids.jsonl", "w", encoding="utf-8") as out, \
            open(f"{a.out}/idda_bare.jsonl", "w", encoding="utf-8") as bare:
        for h in scan(a.es_host, a.index, ["Al-Kāfi", "Tahdhīb al-Aḥkām"]):
            src = h["_source"]
            text = src["arabic"]
            if src["book"] != "Al-Kāfi" and "محمد بن يعقوب" not in plain(text)[:200].replace("يعقوب", "يعقوب"):
                continue                                   # outside al-Kāfī, only al-Kulaynī's own chains
            keys = idda_from(text)
            if not keys:
                continue
            counts["idda:" + "+".join(keys)] += 1
            if "bare" in keys:
                bare.write(json.dumps({"id": h["_id"], "keys": keys}, ensure_ascii=False) + "\n")
            note = idda_note(keys)
            if note:
                out.write(json.dumps({"id": h["_id"], "rule": "idda", "en": wrap("idda", note[0]),
                                      "ar": wrap("idda", note[1])}, ensure_ascii=False) + "\n")
        mithl_rule(a, out, counts)
        for h in scan(a.es_host, a.index, VOICE_BOOKS):
            v = voice(h["_source"]["book"], h["_id"], h["_source"]["arabic"])
            if v:
                counts["voice"] += 1
                en, ar = voice_note(*v)
                out.write(json.dumps({"id": h["_id"], "rule": "voice", "en": wrap("voice", en),
                                      "ar": wrap("voice", ar)}, ensure_ascii=False) + "\n")
    for k, v in counts.most_common():
        print(f"{v:6} {k}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", required=True)
    b.add_argument("--es-host", default="http://localhost:9202")
    b.add_argument("--index", default="rewayaat_hadith_tahdhib_20261217")
    a = ap.parse_args()
    {"build": build}[a.cmd](a)


if __name__ == "__main__":
    main()
