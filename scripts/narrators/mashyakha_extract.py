#!/usr/bin/env python3
"""Extract al-Ṣadūq's mashyakha (the routes at the end of Man Lā Yaḥḍuruh al-Faqīh).

Al-Ṣadūq dropped the chain from nearly every narration, starting it at the man whose
book he took it from ("Zurāra narrated ..."), and gave his own route to each such man
once, at the end of the book:

    وما كان فيه عن زرارة بن أعين فقد رويته عن أبي رضي الله عنه عن عبد الله بن جعفر
    الحميري، عن محمد بن عيسى بن عبيد، والحسن بن ظريف ... كلهم عن حماد بن عيسى ...

Each entry becomes {source, routes:[{steps:[[man, ...], ...], text}], text}. A step holds
more than one man where the route runs through several in parallel («أبي ومحمد بن
الحسن ... جميعاً عن»). Routes are the man's routes in order; «ورويته أيضاً» starts
another. «بهذا الإسناد» ("by this same chain") copies the previous entry's routes.
The original wording stays on every entry and route, so a reader can check the parse.

These routes are shown in the Rijal tab as supplied steps, never in the narration text.

    python3 scripts/narrators/mashyakha_extract.py --text <man-la-yahduruh.txt> --out <json>
"""
import argparse
import json
import re

START = "### | المشيخة"
MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
NOISE = re.compile(r"PageV\d+P\d+|\bms\d+\b|^#+ ?|~~|\(\s*\d+\s*\)", re.M)
HONOUR = re.compile(r"\s*-?\s*(رضي الله عنه(?:ما|م)?|رحمه(?:ما|م)? الله(?: تعالى)?|رحمة الله عليه(?:ما|م)?|"
                    r"قدس الله روحه|عليه(?:ما|م)? السلام|\(عليه(?:ما|م)? السلام\)|صلوات الله عليه(?:ما|م)?)\s*-?\s*")
# an entry opens with "what is in it from X" (with or without كل / و / وكذلك)
ENTRY = re.compile(r"(?:^|\s)(?:و\s*)?(?:كذلك\s+)?(?:و\s*)?(?:كل\s+)?(?:و\s*)?ما\s+كان\s+(?:فيه|في\s+هذا\s+الكتاب)\s+(?:(?:عن|من)\s+)?")
ROUTE_SPLIT = re.compile(r"[،,]?\s*(?:و(?:قد\s+)?رويته\s+(?:أيضا|أيضاً)?\s*عن|ورويته\s+عن)\s+")
SAME = re.compile(r"فقد\s+رويته\s+(?:أيضا\s+)?(?:بهذا|بهذه|بذلك)\s+(?:الاسناد|الإسناد|الأسانيد|الاسانيد)")
STEP = re.compile(r"\s*[،,]?\s*\bعن\s+")
TOGETHER = re.compile(r"\s*\b(?:جميعا|جميعاً|كلهم|كلاهما)\b\s*")


TAIL = re.compile(r"\s*(?::|؛|\.\s|\bتمت أسانيد|\bيقال\b|\bويقال\b|\bكان\s|\bوكان\s|\bلقبه\b|\bو?كنيته\b|\bويكنى\b|\bوهو\s|\bوهي\s|\bوكذلك\s+جميع)")


def clean(text):
    text = NOISE.sub(" ", text)
    text = re.sub(r"\bبن\s*[،,]\s*", "بن ", text)          # OCR: «النضر بن، سويد»
    text = re.sub(r"\bومكان\s+فيه\b", "وما كان فيه", text)   # OCR: «ومكان فيه» (ʿAlī b. Ḥassān's entry)
    text = MARKS.sub("", text).replace("؛", "،")             # the site's edition: «عن أبي؛ و محمد»
    text = re.sub(r"(?:(?<=\s)|^)و\s+(?=[\u0621-\u064a])", "و", text)   # «و محمد» → «ومحمد»
    text = re.sub(r"فقد\s+حدثني\s+به\s+", "فقد رويته عن ", text)
    # «قال: حدثنا فلان» is a step like «عن فلان»
    text = re.sub(r"\s*(?:قالوا|قالا|قال)\s*:?\s*(?:حدثنا|حدثني|أخبرنا|أخبرني|أنبأنا)\s+", " عن ", text)
    text = re.sub(r"\s*(?:حدثنا|حدثني|أخبرنا|أخبرني)\s+", " عن ", text)
    text = re.sub(r"\s+إجازة\b", "", text)
    return re.sub(r"\s+", " ", text).strip()


def men(step):
    """One step of a route: one man, or several in parallel ("X، وY")."""
    step = TOGETHER.sub(" ", HONOUR.sub(" ", step)).strip(" ،,.-")
    parts = re.split(r"\s*[،,]\s*و(?=\S)|\s+و(?=(?:محمد|أحمد|علي|الحسن|الحسين|سعد|عبد|إبراهيم|أيوب|صفوان|يعقوب|الفضل|"
                     r"محمد|جعفر|موسى|حماد|فضالة|ابن|أبي|أبو|عثمان|القاسم|يونس|هارون|عمرو|عمر|سهل|السندي)\b)", step)
    return [p.strip(" ،,.-") for p in parts if p.strip(" ،,.-")]


def route(text, source=None):
    body = re.sub(r"^\s*(?:فقد\s+)?رويته\s+(?:أيضا\s+)?عن\s+", "", text.strip())
    cut = TAIL.search(body)
    if cut:
        body = body[:cut.start()]                 # an aside about the last man, or the colophon
    if re.fullmatch(r"\s*(?:فقد\s+)?رويته\s+عنه\s*\.?", body) and source:
        return {"text": text.strip(), "steps": [[source]], "direct": True}
    steps = [men(s) for s in STEP.split(body) if s.strip(" ،,.-")]
    return {"text": text.strip(), "steps": [s for s in steps if s]}


# Entries the printed text garbles, read by hand. Keyed by the entry's opening words.
FIXES = {
    # «فقد رويته» dropped: the route starts at «أبي»
    "جعفر بن القاسم عن أبي": ("جعفر بن القاسم", "أبي، ومحمد بن الحسن رضي الله عنهما عن سعد بن عبد الله، ومحمد بن يحيى، "
                             "وأحمد بن إدريس جميعا عن أحمد بن أبي عبد الله، عن أبيه، عن جعفر بن القاسم"),
    # «عن عنه»: the source's name fell out; the route ends at him
    "عنه عن سعد بن عبد الله، عن محمد بن عيسى": ("علي بن ميسرة", "أبي رضي الله عنه عن سعد بن عبد الله، عن محمد بن عيسى، "
                                               "عن الحسن بن علي الوشاء، عن علي بن ميسرة"),
    # «فقد رويته عن» dropped before «أبي»
    "يوسف الطاطري أبي": ("يوسف الطاطري", "أبي رضي الله عنه عن سعد بن عبد الله، عن إبراهيم بن هاشم، عن محمد بن سنان، "
                         "عن يوسف بن إبراهيم الطاطري"),
}
NO_ROUTE = {"سلمة بن تمام"}       # the edition gives no route: the next entry follows at once


def parse(raw, entries=None, doc=None):
    """Entries of one stretch of text, appended to `entries` (the ones before it, for «بهذا الإسناد»)."""
    entries = [] if entries is None else entries
    start_at = len(entries)
    body = clean(raw[raw.index(START) + len(START):] if START in raw else raw)
    body = MARKS.sub("", body)
    end = body.find("تمت أسانيد")
    if end > 0:
        body = body[:end]                         # the colophon
    starts = [m for m in ENTRY.finditer(body)]
    for i, m in enumerate(starts):
        chunk = body[m.end(): starts[i + 1].start() if i + 1 < len(starts) else len(body)]
        head = body[m.start():m.end()].strip()
        same = SAME.search(chunk)
        fix = next((v for k, v in FIXES.items() if chunk.startswith(k)), None)
        if fix:
            entries.append({"n": len(entries) + 1, "source": fix[0], "routes": [route(fix[1], fix[0])],
                            "text": (head + " " + chunk).strip(), "read_by_hand": True})
            continue
        if any(chunk.startswith(x) for x in NO_ROUTE):
            entries.append({"n": len(entries) + 1, "source": HONOUR.sub(" ", chunk).strip(" ،,.-"), "routes": [],
                            "text": (head + " " + chunk).strip(), "no_route": True})
            continue
        chunk = re.sub(r"فقد\s+حدثني\s+به", "فقد رويته", chunk)
        cut = re.search(r"\s*فقد\s+رويته", chunk)
        if not cut and re.match(r"و?\s*كذلك", head.lstrip()) and entries:
            # «وكذلك ما كان فيه عن حماد»: by the same route as the line before, ending at him
            source = HONOUR.sub(" ", chunk).strip(" ،,.-")
            first = source.split()[0] if source else ""
            routes = []
            for r in entries[-1]["routes"]:
                at = next((i for i, st in enumerate(r["steps"]) if any(m.startswith(first) for m in st)), None)
                if at is not None:
                    routes.append({"text": r["text"], "steps": r["steps"][:at] + [[source]], "inherited": True})
            entries.append({"n": len(entries) + 1, "source": source, "routes": routes,
                            "text": (head + " " + chunk).strip()})
            continue
        if not cut:
            # wording without "فقد رويته" (rare): keep it whole, unparsed
            entries.append({"n": len(entries) + 1, "source": None, "routes": [], "text": head + " " + chunk,
                            "unparsed": True})
            continue
        source = HONOUR.sub(" ", chunk[:cut.start()]).strip(" ،,.-")
        rest = chunk[cut.start():]
        if same and rest.lstrip().startswith(same.group(0)):
            routes = []
            first = source.split()[0] if source else ""
            for r in (entries[-1]["routes"] if entries else []):
                # the same route, ending at this entry's own man (Ḥarīz sits inside Zurāra's route)
                at = next((i for i, st in enumerate(r["steps"]) if any(m.startswith(first) for m in st)), None)
                if at is not None:
                    routes.append({"text": r["text"], "steps": r["steps"][:at] + [[source]], "inherited": True})
        else:
            pieces = ROUTE_SPLIT.split(rest)
            routes = [r for r in (route(p, source) for p in pieces if p.strip()) if r["steps"]]
        entries.append({"n": len(entries) + 1, "source": source, "routes": routes,
                        "text": (head + " " + chunk).strip()})
    for e in entries[start_at:]:
        if doc:
            e["doc"] = doc
    return entries


def from_index(host, index):
    """The site's own volume 5, page by page: each entry keeps the page it is printed on."""
    import urllib.request
    body = {"size": 1000, "_source": ["arabic", "number"], "query": {"bool": {"filter": [
        {"term": {"book": "Man Lā Yaḥḍuruh al-Faqīh"}}, {"term": {"volume": "5"}}]}}}
    r = urllib.request.Request(f"{host}/{index}/_search", data=json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    hits = json.load(urllib.request.urlopen(r, timeout=300))["hits"]["hits"]
    hits.sort(key=lambda h: int(h["_id"].rpartition(":")[2]))
    entries = []
    for h in hits:
        parse(h["_source"]["arabic"], entries, doc=h["_id"])
    for i, e in enumerate(entries, 1):
        e["n"] = i
    return entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", help="OpenITI text of the book")
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", help="read the site's own volume 5 instead of --text")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    entries = from_index(a.es_host, a.index) if a.index else parse(open(a.text, encoding="utf-8").read())
    json.dump(entries, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    routes = sum(len(e["routes"]) for e in entries)
    print(f"{len(entries)} entries, {routes} routes, "
          f"{sum(1 for e in entries if e.get('unparsed'))} unparsed, "
          f"{sum(1 for e in entries for r in e['routes'] if r.get('inherited'))} inherited routes")


if __name__ == "__main__":
    main()
