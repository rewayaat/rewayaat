#!/usr/bin/env python3
"""Move or remove chain links found wrong by reading, from a reviewed list.

    correct_links.py scripts/data/istibsar/link_corrections.json --index INDEX [--apply]

Each item names the man linked, the man meant (null: nobody can be named) and the narrations.
Run it after chain_links_load.py and chain_links_en.py, which would write the links again.
"""
import argparse
import json
import urllib.request

FIELDS = ("chain_links", "chain_people", "chain_links_en")


def corrected(source, old, new, slug):
    """The three link fields with `old` moved to `new`, or unlinked when there is no `new`."""
    out = {}
    for field in FIELDS:
        links = [dict(link) for link in source.get(field) or []]
        for link in links:
            if link.get("p") == old:
                link.update(p=new or "", g=slug or "")
                if not new and "o" in link:
                    link["o"] = "none"
        out[field] = links if field == "chain_people" else [link for link in links if link["p"]]
    return out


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

    lines = []
    for item in json.load(open(args.corrections)):
        for doc in ask("_mget", json.dumps({"ids": item["ids"]}))["docs"]:
            source = doc["_source"]
            count = sum(link.get("p") == item["from"] for link in source.get("chain_links") or [])
            if count > 1:
                raise SystemExit(f"{doc['_id']}: {item['from']} is linked {count} times")
            print(doc["_id"], item["from"], "->", item["to"], "" if count else "(already done)")
            if count:
                lines += [json.dumps({"update": {"_id": doc["_id"]}}), json.dumps(
                    {"doc": corrected(source, item["from"], item["to"], item.get("slug"))}, ensure_ascii=False)]
    if args.apply and lines:
        print("errors", ask("_bulk?refresh=true", "\n".join(lines) + "\n", "application/x-ndjson")["errors"])


if __name__ == "__main__":
    main()
