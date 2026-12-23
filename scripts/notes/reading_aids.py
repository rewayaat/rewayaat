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


# Each man's page. «محمد بن الحسن» (from Sahl) has none: scholars differ on who he is, and the
# site's own chains leave him undecided. Same list as KulayniGroups.java.
PAGES = {
    "Muḥammad b. Yaḥyā": ("محمد بن يحيى", "n034836/muhammad-ibn-yahya-al-attar"),
    "ʿAlī b. Mūsā al-Kumandānī": ("علي بن موسى الكمنداني", "n002882/ali-ibn-musa-al-kamandani"),
    "Dāwūd b. Kūra": ("داود بن كورة", "n000442/dawud-ibn-kawra"),
    "Aḥmad b. Idrīs": ("أحمد بن إدريس", "n000250/ahmad-ibn-idris-ibn-ahmad"),
    "ʿAlī b. Ibrāhīm b. Hāshim": ("علي بن إبراهيم بن هاشم", "n000706/ali-ibn-ibrahim-ibn-hashim"),
    "ʿAlī b. Ibrāhīm": ("علي بن إبراهيم", "n000706/ali-ibn-ibrahim-ibn-hashim"),
    "ʿAlī b. Muḥammad b. ʿAbd Allāh b. Udhayna": ("علي بن محمد بن عبد الله ابن أذينة", "n000709/ali-ibn-abi-al-qasim-abd-allah"),
    "Aḥmad b. ʿAbd Allāh b. Umayya": ("أحمد بن عبد الله بن أمية", "n017847/ahmad-ibn-abd-allah-ibn-ahmad"),
    "ʿAlī b. al-Ḥasan": ("علي بن الحسن", "n057432/ali-ibn-al-husayn-al-sadabadi"),
    "ʿAlī b. Muḥammad b. ʿAllān": ("علي بن محمد بن علان", "n000708/ali-ibn-muhammad-ibn-ibrahim"),
    "Muḥammad b. Abī ʿAbd Allāh": ("محمد بن أبي عبد الله", "n034480/muhammad-ibn-jafar-ibn-muhammad-ibn-awn"),
    "Muḥammad b. al-Ḥasan": ("محمد بن الحسن", None),
    "Muḥammad b. ʿAqīl al-Kulaynī": ("محمد بن عقيل الكليني", "n003129/muhammad-b-aqil-al-kulayni"),
    "Aḥmad b. Muḥammad b. ʿĪsā": ("أحمد بن محمد بن عيسى", "n000220/ahmad-ibn-muhammad-ibn-isa-al-ashari"),
    "Aḥmad b. Muḥammad b. Khālid al-Barqī": ("أحمد بن محمد بن خالد البرقي", "n000205/ahmad-ibn-muhammad-ibn-khalid-al-barqi"),
    "Sahl b. Ziyād": ("سهل بن زياد", "n000515/sahl-ibn-ziyad"),
    "al-Kulaynī": ("الكليني", "n001052/muhammad-ibn-yaqub-ibn-ishaq"),
    "al-Ṣadūq": ("الصدوق", "n001075/muhammad-ibn-ali-ibn-al-husayn-ibn-babawayh"),
}
GROUP_EN = re.compile(r"\b(?:a (?:number|group)|several|some)(?: of persons)? (?:of|from) our (?:people|companions)", re.I)


def man(en):
    ar, page = PAGES[en]
    if not page:
        return en, ar
    return f'<a href="/narrator/{page}">{en}</a>', f'<a href="/ar/narrator/{page}">{ar}</a>'


def idda_note(keys, english):
    lists = [IDDA[k] for k in keys if k in IDDA]
    if not lists:
        return None
    en, ar = [], []
    for d in lists:
        men = [man(x) for x in d["en"]]
        frm = man(d["from_en"])
        en.append(f"narrating from {frm[0]}, they are {', '.join(m[0] for m in men[:-1])} and {men[-1][0]}")
        ar.append(f"عن {frm[1]} هم {' و'.join(m[1] for m in men)}")
    who = man("al-Kulaynī")
    m = GROUP_EN.search(re.sub(r"\s+", " ", english or ""))
    words = f"“{m.group(0)[0].upper() + m.group(0)[1:]}” (<i>ʿidda min aṣḥābinā</i>)" if m else "<i>ʿIdda min aṣḥābinā</i>, “a group of our companions”"
    return (f"<b>{words}</b>: {'; '.join(en)} ({who[0]}, reported in al-Ḥillī’s <i>Khulāṣat al-aqwāl</i>).",
            f"<b>«عدة من أصحابنا»</b> {'، '.join(ar)} ({who[1]}، نقله العلامة الحلي في خلاصة الأقوال).")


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


CHAIN_VERB = re.compile(r"(?:قالوا|قالا|قال)?\s*:?\s*(?:و)?(?:حدثنا|حدثني|أخبرنا|أخبرني|أنبأنا)")
SPEECH = re.compile(r"(?:^|[\s:،.])(?:و|ف)?(?:قال|قالت|قلت|قالوا|سألت|سألته|سئل|سأل|يقول|تقول|كتبت|كتب|دخلت|سمعت|سمعته|كان|رأيت|كنت|ذكر)(?=[\s:،.])")


def has_own_text(arabic):
    """True when the narration gives its wording and then a second chain ending «مثله»: the
    wording meant is the one above it, in the same narration, and not an earlier narration's."""
    t = re.sub(r"[\s.:\"»«)]+$", "", MARKS.sub("", arabic or ""))
    t = MITHL.sub("", t)
    return bool(SPEECH.search(CHAIN_VERB.sub(" ", t)))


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


# «قال مصنف هذا الكتاب: حدثنا أبي …» opens another chain; it is not a comment
NEXT_CHAIN = re.compile(r"^[^:]{0,60}:?\s*(?:و)?(?:حدثنا|حدثني|أخبرنا|أخبرني|روى|روي)")
VOICE_EN = re.compile(r"(?:the\s+)?(?:author|compiler|writer|composer)\s+of\s+(?:this|the)\s+book(?:\s*[,(\-–][^).:“\"]{0,60}[),\-–]?)?"
                      r"\s*(?:says|said|adds|states|stated|comments|:)", re.I)


def voice(book, _id, arabic, english):
    t = MARKS.sub("", arabic or "")
    m = next((m for m in VOICE.finditer(t) if m.start() >= 15 and not NEXT_CHAIN.match(t[m.end():])), None)
    if not m:
        return None
    who = COMPILER.get(book, SADUQ)
    if who is None:
        who = ("al-Ṭūsī", "الطوسي") if "Tusi" in _id else ("al-Nuʿmānī", "النعماني")
    said = [x for x in VOICE_EN.finditer(english or "") if x.start() >= 15]
    phrase = re.sub(r"\s+", " ", said[0].group(0)).strip(" :") if len(said) == 1 else None
    return who, m.group(0), phrase


def voice_note(who, opening, phrase):
    linked = man(who[0]) if who[0] in PAGES else who
    who = linked
    en = (f"from “{html.escape(phrase)}” on, {who[0]} is commenting. That part is his, not the narration."
          if phrase else f"part of this text is {who[0]}’s own comment, not the narration.")
    return (f"<b>The compiler’s own words</b>: {en}",
            f"<b>كلام المصنف</b>: من قوله «{opening}» يبدأ تعليق {who[1]}، وليس من الحديث.")


def wrap(rule, text):
    return f'<p class="aid" data-aid="{rule}">{text}</p>'


def scan(host, index, books):
    body = {"size": 1000, "_source": ["arabic", "english", "book"],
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


def own_text_note(kind):
    word_en, word_ar = ("“Something like it” (<i>naḥwahu</i>)", "«نحوه»") if kind == "nahw" else \
                       ("“The like of it” (<i>mithlahu</i>)", "«مثله»")
    like_en, like_ar = ("much the same wording", "بمتن قريب مما تقدم") if kind == "nahw" else \
                       ("the same wording", "بالمتن المتقدم نفسه")
    return (f"<b>{word_en}</b>: the last chain here is a second route for the narration above, with {like_en}.",
            f"<b>{word_ar}</b>: السند الأخير طريق آخر للحديث المذكور أعلاه، {like_ar}.")


def mithl_rule(a, out, counts):
    books = ["Al-Kāfi", "Tahdhīb al-Aḥkām", "Kāmil al-Ziyārāt", "Man Lā Yaḥḍuruh al-Faqīh", "Al-Amālī", "Al-Khiṣāl",
             "Al-Tawḥīd", "ʿUyūn akhbār al-Riḍā", "Maʿānī al-ʾAkhbār", "Thawāb al-Aʿmāl wa ʿiqāb al-Aʿmāl",
             "Kitāb al-Ghayba"]
    found, own = [], set()
    for h in scan(a.es_host, a.index, books):
        found.append((h["_id"], only_mithl(h["_source"]["arabic"])))
        if found[-1][1] and has_own_text(h["_source"]["arabic"]):
            own.add(h["_id"])
    found = [(i, k) for i, k in found if k]
    for _id, kind in found:
        if _id in own:
            counts[f"mithl:{kind}, own text above"] += 1
            en, ar = own_text_note(kind)
            out.write(json.dumps({"id": _id, "rule": "mithl", "en": wrap("mithl", en), "ar": wrap("mithl", ar)},
                                 ensure_ascii=False) + "\n")
            continue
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
            note = idda_note(keys, src.get("english"))
            if note:
                out.write(json.dumps({"id": h["_id"], "rule": "idda", "en": wrap("idda", note[0]),
                                      "ar": wrap("idda", note[1])}, ensure_ascii=False) + "\n")
        mithl_rule(a, out, counts)
        for h in scan(a.es_host, a.index, VOICE_BOOKS):
            v = voice(h["_source"]["book"], h["_id"], h["_source"]["arabic"], h["_source"].get("english"))
            if v:
                counts["voice, English phrase quoted" if v[2] else "voice, no phrase to quote"] += 1
                if not v[2]:
                    continue            # held back: the translation may leave the comment out
                en, ar = voice_note(*v)
                out.write(json.dumps({"id": h["_id"], "rule": "voice", "en": wrap("voice", en),
                                      "ar": wrap("voice", ar)}, ensure_ascii=False) + "\n")
    for k, v in counts.most_common():
        print(f"{v:6} {k}")


AID = re.compile(r'<p class="aid" data-aid="[a-z]+">.*?</p>', re.S)


def load(a):
    """Append the notes after each narration's editorial notes, replacing any earlier run's."""
    aids = collections.defaultdict(list)
    for line in open(f"{a.out}/aids.jsonl", encoding="utf-8"):
        r = json.loads(line)
        aids[r["id"]].append(r)
    ids, done = list(aids), 0
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        q = {"size": 500, "_source": ["notes", "notes_ar"], "query": {"ids": {"values": part}}}
        r = urllib.request.Request(f"{a.es_host}/{a.index}/_search", data=json.dumps(q).encode(),
                                   headers={"Content-Type": "application/json"})
        lines = []
        for h in json.load(urllib.request.urlopen(r, timeout=60))["hits"]["hits"]:
            doc = {f: AID.sub("", h["_source"].get(f) or "") + "".join(x[k] for x in aids[h["_id"]])
                   for f, k in (("notes", "en"), ("notes_ar", "ar"))}
            lines += [json.dumps({"update": {"_id": h["_id"]}}), json.dumps({"doc": doc}, ensure_ascii=False)]
        if a.apply and lines:
            r = urllib.request.Request(f"{a.es_host}/{a.index}/_bulk", data=("\n".join(lines) + "\n").encode(),
                                       headers={"Content-Type": "application/x-ndjson"})
            answer = json.load(urllib.request.urlopen(r, timeout=120))
            if answer["errors"]:
                raise SystemExit([x for x in answer["items"] if x["update"].get("error")][:3])
        done += len(lines) // 2
    print(f"{done} of {len(ids)} narrations", "written" if a.apply else "found (dry run)")
    if not a.apply:
        return
    # An index can have refreshing switched off: search then goes on serving the old notes.
    urllib.request.urlopen(urllib.request.Request(f"{a.es_host}/{a.index}/_refresh", data=b"", method="POST"), timeout=120)
    wrong = []
    for i in range(0, len(ids), 500):
        q = {"size": 500, "_source": ["notes", "notes_ar"], "query": {"ids": {"values": ids[i:i + 500]}}}
        r = urllib.request.Request(f"{a.es_host}/{a.index}/_search", data=json.dumps(q).encode(),
                                   headers={"Content-Type": "application/json"})
        for h in json.load(urllib.request.urlopen(r, timeout=60))["hits"]["hits"]:
            if any(x["en"] not in (h["_source"].get("notes") or "") or x["ar"] not in (h["_source"].get("notes_ar") or "")
                   for x in aids[h["_id"]]):
                wrong.append(h["_id"])
    print("checked:", "every note is served as built" if not wrong else f"{len(wrong)} differ, e.g. {wrong[:5]}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", required=True)
    b.add_argument("--es-host", default="http://localhost:9202")
    b.add_argument("--index", default="rewayaat_hadith_tahdhib_20261217")
    w = sub.add_parser("load")
    w.add_argument("--out", required=True)
    w.add_argument("--es-host", default="http://localhost:9202")
    w.add_argument("--index", required=True)
    w.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    {"build": build, "load": load}[a.cmd](a)


if __name__ == "__main__":
    main()
