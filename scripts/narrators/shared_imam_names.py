#!/usr/bin/env python3
"""«أبي جعفر» and «أبي الحسن» alone: which Imam, where a scholar says, and nobody where none does.

imams_said keeps such a kunya off the strip, but the row in «Narrated from the Imams» was still
linked to al-Bāqir or al-Kāẓim on the kunya alone. The reviewed table (shared_imam_names.json)
holds, for each man, the Imam a published scholar names and that scholar's words. Run on the
finished documents, so it changes what these pages show and nothing about who is matched to whom:

  an Imam named    he is marked on the strip, the row is his, the scholar is quoted
  nobody says      the row reads as the book does, «Abū Jaʿfar», with no link
  not an Imam      the row says who the book says he is
  named_too        an Imam the same entry also names in full keeps his own row and his mark:
                   al-Khoei has Muḥammad al-Ṭabarī from «أبي الحسن» and from «علي بن موسى»
"""

import json
import re
from collections import Counter
from pathlib import Path

TABLE = Path(__file__).resolve().parents[1] / "data" / "narrators" / "shared_imam_names.json"
TABLE_TWO = TABLE.with_name("shared_imam_names_two.json")
KUNYA = {5: ("Abū Jaʿfar", "أبو جعفر"), 9: ("Abū Jaʿfar", "أبو جعفر"),
         7: ("Abū al-Ḥasan", "أبو الحسن"), 8: ("Abū al-Ḥasan", "أبو الحسن"),
         10: ("Abū al-Ḥasan", "أبو الحسن")}
_BARE = re.compile(r"^(?:أبو|أبي|أبا) (الحسن|جعفر)(?: ?\(?عليه السلام\)?)?$")


def _flat(text):
    return " ".join((text or "").split())


def _ordinal(row):
    """The Imam a row was read as, or the kunya it is still written with."""
    if row.get("imam_id"):
        return int(row["imam_id"][1:])
    bare = _BARE.match(_flat(row.get("name_ar") or row.get("name")))
    return {"جعفر": "أبو جعفر", "الحسن": "أبو الحسن"}[bare.group(1)] if bare else None


def _join(into, row):
    for field in ("books", "books_ar"):
        into[field] = list(dict.fromkeys([*(into.get(field) or []), *(row.get(field) or [])]))
    into["stated"] = bool(into.get("stated") or row.get("stated"))


def rows(held, item, roster):
    """«Narrated from the Imams» with the rows that stood on the shared kunya put right."""
    kunyas = {KUNYA[k][1] for k in item["shared"]}
    out = []
    for row in held:
        read_as = _ordinal(row)
        if row.get("_by_his_words") or (read_as not in item["shared"] and read_as not in kunyas):
            out.append(dict(row))       # the entry names him: «أبي الحسن موسى» is not the kunya alone
            continue
        kunya = KUNYA[read_as] if read_as in KUNYA else next(v for v in KUNYA.values() if v[1] == read_as)
        named = [k for k in item["imams"] if KUNYA.get(k) == kunya]
        new = {"kind": "imam", "unsaid": bool(row.get("unsaid")), "stated": False}
        if item.get("not_an_imam"):
            new.update(item["not_an_imam"], kind="person")
        elif len(named) == 1:
            imam = roster[f"i{named[0]:02d}"]
            new.update(name=imam["display_en"], name_ar=imam["display_ar"],
                       imam_id=imam["person_id"], slug=imam.get("slug"))
        else:
            new.update(name=kunya[0], name_ar=kunya[1], which_unsaid=True)
            new.update(item.get("written") or {})
        _join(new, row)
        out.append(new)
    # where his entry says which Imam the kunya is, the kunya alone is not a further one
    # (unless the entry lists the two apart: named_too)
    told = {KUNYA[_ordinal(r)] for r in out if r.get("_by_his_words") and _ordinal(r) in KUNYA
            and _ordinal(r) not in (item.get("named_too") or [])}
    out = [r for r in out if not (r.get("which_unsaid") and (r["name"], r["name_ar"]) in told)]
    merged = {}
    for row in out:
        key = row.get("imam_id") or _flat(row.get("name_ar") or row.get("name"))
        if key in merged:
            _join(merged[key], row)
        else:
            merged[key] = row
    return list(merged.values())


def check(table, documents):
    """A quotation from a book the site holds must stand in it, and a man must still be the man."""
    wanted = {q["source_key"] for item in table.values() for q in item.get("quotes") or []
              if q.get("source_key")}
    texts = {e["source_key"]: _flat(e.get("text_ar")) for d in documents
             for e in d.get("entries") or [] if e.get("source_key") in wanted}
    for pid, item in table.items():
        for quote in item.get("quotes") or []:
            key = quote.get("source_key")
            if key and _flat(quote["quote_ar"]) not in texts.get(key, ""):
                raise SystemExit(f"shared_imam_names: {pid}: the quoted words are not in {key}")


def _mark(doc, ordinals, imam_names, imam_names_ar):
    doc["imam_ordinals"] = sorted({*(doc.get("imam_ordinals") or []), *ordinals})
    life = doc.setdefault("life", {})
    life["imams"] = [imam_names[n] for n in doc["imam_ordinals"]]
    life["imams_ar"] = [imam_names_ar[n] for n in doc["imam_ordinals"]]


def bare_rows(held, item, roster):
    """Rows no reading was made of: only the line that is the kunya and nothing more is touched."""
    out = {}
    for row in held:
        row = dict(row)
        to = (item.get("relink") or {}).get(row.get("imam_id"))
        bare = None if row.get("imam_id") or row.get("which_unsaid") else _ordinal(row)
        says = item["lines"].get(bare) if bare else None
        if says == "remove":
            continue
        if says == "shared":
            row["name_shared"] = True
        elif isinstance(says, int):
            to = f"i{says:02d}"
        if to:
            imam = roster[to]
            row.update(name=imam["display_en"], name_ar=imam["display_ar"], imam_id=to,
                       slug=imam.get("slug"))
        key = row.get("imam_id") or _flat(row.get("name_ar") or row.get("name"))
        if key in out:
            _join(out[key], row)
        else:
            out[key] = row
    return list(out.values())


def apply_two(documents, imam_names, imam_names_ar, table=None):
    """The second table: pages that had the kunya unlinked and unexplained (approved 2026-12-31)."""
    table = table if table is not None else json.loads(TABLE_TWO.read_text(encoding="utf-8"))["people"]
    by_id = {d["person_id"]: d for d in documents if d.get("person_id")}
    counts = Counter()
    for pid, item in table.items():
        doc = by_id.get(pid)
        if doc and doc.get("moved_to"):
            doc = by_id.get(doc["moved_to"])
        if not {e.get("source_key") for e in (doc or {}).get("entries") or []} & set(item["source_keys"]):
            counts["men of the second shared-kunya table not found, LOOK"] += 1
            continue
        doc["imams_from"] = bare_rows(doc.get("imams_from") or [], item, by_id)
        named = [n for n in item["lines"].values() if isinstance(n, int)]
        if named or item.get("also_marked"):
            _mark(doc, [*named, *(item.get("also_marked") or [])], imam_names, imam_names_ar)
        if item.get("quotes"):
            doc["imam_quotes"] = [*(doc.get("imam_quotes") or []),
                                  *(q for q in item["quotes"] if q not in (doc.get("imam_quotes") or []))]
        for entry in doc["entries"]:
            if entry["source_key"] in (item.get("not_placed") or []):
                entry.update(under_imams=[], under_imams_ar=[], generation=None)
        for says in item["lines"].values():
            counts["kunya lines: " + ("a scholar names the Imam" if isinstance(says, int) else says)] += 1
    return counts


def apply(documents, imam_names, imam_names_ar, table=None):
    two = table is None
    table = table if table is not None else json.loads(TABLE.read_text(encoding="utf-8"))["people"]
    check(table, documents)
    by_id = {d["person_id"]: d for d in documents if d.get("person_id")}
    counts = Counter()
    for pid, item in table.items():
        doc = by_id.get(pid)
        if doc and doc.get("moved_to"):
            doc = by_id.get(doc["moved_to"])
        held = {e.get("source_key") for e in (doc or {}).get("entries") or []}
        if not held & set(item["source_keys"]):
            counts["men of the shared-kunya table not found, LOOK"] += 1
            continue
        doc["imams_from"] = rows(doc.get("imams_from") or [], item, by_id)
        marked = [*item["imams"], *(item.get("named_too") or [])]
        if marked:
            _mark(doc, marked, imam_names, imam_names_ar)
        if item["imams"]:
            counts["men a scholar names the Imam for, quoted"] += 1
        else:
            counts["men whose books leave the Imam unnamed, kept in their words"] += 1
        if item.get("quotes"):
            doc["imam_quotes"] = item["quotes"]
    for doc in documents:
        for row in doc.get("imams_from") or []:
            row.pop("_by_his_words", None)
    if two:
        counts.update(apply_two(documents, imam_names, imam_names_ar))
    return counts
