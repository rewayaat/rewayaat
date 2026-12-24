#!/usr/bin/env python3
"""Move or remove chain links found wrong by reading, from a reviewed list.

    correct_links.py scripts/data/istibsar/link_corrections.json --index INDEX [--apply]

Each item names the man linked, the man meant (null: nobody can be named) and the narrations.
"at" gives the place of the link in the Arabic, by narration, where he is named more than once.
Run it after chain_links_load.py and chain_links_en.py, which would write the links again.
"""
import argparse
import json
import urllib.request

FIELDS = ("chain_links", "chain_people", "chain_links_en")


def corrected(source, old, new, slug, at=None):
    """The three link fields with `old` moved to `new`, or unlinked when there is no `new`.

    A chain can name one man twice. `at` is then the start of the Arabic link that is wrong, and
    the English link moved is the one in the same place among his links. When the two texts name
    him a different number of times, no English link is safely the same one, so all are dropped.
    """
    places = [link["s"] for link in source.get("chain_links") or [] if link.get("p") == old]
    out = {}
    for field in FIELDS:
        links = [dict(link) for link in source.get(field) or []]
        his = [link for link in links if link.get("p") == old]
        to = new
        if at is not None:
            if field != "chain_links_en":
                his = [link for link in his if link["s"] == at]
            elif len(his) == len(places):
                his = [his[places.index(at)]]
            else:
                to = None
        for link in his:
            link.update(p=to or "", g=slug if to else "")
            if not to and "o" in link:
                link["o"] = "none"
            if to and to[0] == "i" and "k" in link:
                link["k"] = "imam"
        out[field] = links if field == "chain_people" else [link for link in links if link["p"]]
    return out


def apply_all(items, sources):
    """Make every correction in `sources`, in order, and return the narrations changed.

    Two corrections can fall in one narration, so each has to start from what the last one left.
    """
    changed = []
    for item in items:
        for doc_id in item["ids"]:
            source = sources[doc_id]
            at = item["at"][doc_id] if "at" in item else None
            count = sum(link.get("p") == item["from"] and at in (None, link["s"])
                        for link in source.get("chain_links") or [])
            if count > 1:
                raise SystemExit(f"{doc_id}: {item['from']} is linked {count} times; say which with \"at\"")
            print(doc_id, item["from"], "->", item["to"], "" if count else "(already done)")
            if count:
                source.update(corrected(source, item["from"], item["to"], item.get("slug"), at))
                if doc_id not in changed:
                    changed.append(doc_id)
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corrections")
    parser.add_argument("--index", required=True)
    parser.add_argument("--es-host", default="http://localhost:9202")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    def ask(path, body, kind="application/json"):
        request = urllib.request.Request(f"{args.es_host}/{args.index}/{path}", data=body.encode(),
                                         headers={"Content-Type": kind})
        return json.load(urllib.request.urlopen(request, timeout=120))

    items = json.load(open(args.corrections))
    ids = sorted({doc_id for item in items for doc_id in item["ids"]})
    sources = {doc["_id"]: doc["_source"] for doc in ask("_mget", json.dumps({"ids": ids}))["docs"]}
    changed = apply_all(items, sources)
    if args.apply and changed:
        lines = [json.dumps(line, ensure_ascii=False) for doc_id in changed for line in (
            {"update": {"_id": doc_id}}, {"doc": {field: sources[doc_id][field] for field in FIELDS}})]
        print("errors", ask("_bulk?refresh=true", "\n".join(lines) + "\n", "application/x-ndjson")["errors"])


if __name__ == "__main__":
    main()
