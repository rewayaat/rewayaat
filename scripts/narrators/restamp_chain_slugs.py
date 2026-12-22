"""Bring the slugs stored in the chains up to date with the narrator index.

A chain span carries the man's id and his slug, and the page builds the href out of the
pair rather than looking the slug up per name — 105,174 spans, so the lookup belongs in the
build. The cost is that renaming a man leaves the stored slug stale: the link still reaches
him, because the controller redirects a non-canonical slug to the canonical one, but every
name in every isnād he stands in then costs a redirect, and the two indexes disagree about
what he is called. Rebuilding the whole chain load to fix a name is an hour's work for a
field that is one string; this walks the chains and restamps the slugs alone.

It also carries a link over to the man a record has moved to. A page folded into another man —
al-Khoei's «= X» variants, a second record of the same man merged into the first — keeps its id
so old links redirect, but a chain still naming it would count its narrations against the old
record and send every reader through the redirect. Only moves to another narrator are
followed: the fourteen keep their narrator ids in the chains, as they always have.
"""
import argparse
import json
import sys
import urllib.request

HADITH = "rewayaat_hadith"
NARRATORS = "rewayaat_narrators"
# chain_people too: it is what the Rijāl panel draws, and what the connector filters a man's
# narrations by (chain_people.p), and it was left out — 1,854 of its entries still named a record
# merged into another man (2026-12-12), so his narrations were not found under him.
LINK_FIELDS = ("chain_links", "chain_links_en", "chain_people")
PAGE = 500


def post(host, path, body=None):
    request = urllib.request.Request(
        host + path, data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def bulk(host, lines):
    payload = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    request = urllib.request.Request(
        host + "/_bulk", data=payload.encode(),
        headers={"Content-Type": "application/x-ndjson"})
    with urllib.request.urlopen(request) as response:
        answer = json.load(response)
    if answer.get("errors"):
        first = next(item for item in answer["items"]
                     if list(item.values())[0].get("error"))
        sys.exit("bulk failed: " + json.dumps(first, ensure_ascii=False)[:400])


def slugs(host, moved=None, index=NARRATORS):
    """id → slug, straight from the index the pages are served from; «moved», when given,
    is filled with id → the narrator id it moved to."""
    out, after = {}, None
    while True:
        body = {"size": 2000, "sort": ["person_id"],
                "_source": ["person_id", "slug", "moved_to"]}
        if after:
            body["search_after"] = after
        page = post(host, "/%s/_search?filter_path=hits.hits._source,hits.hits.sort"
                    % index, body)
        hits = page.get("hits", {}).get("hits", [])
        if not hits:
            return out
        for hit in hits:
            source = hit["_source"]
            out[source["person_id"]] = source.get("slug") or ""
            target = source.get("moved_to")
            if moved is not None and target and str(target).startswith("n"):
                moved[source["person_id"]] = target
        after = hits[-1]["sort"]


def restamp(value, slug_of, counter, moved=None):
    """Walk the links in place; anything carrying an id and a slug gets the current one, and
    an id that has moved to another narrator becomes his."""
    if isinstance(value, list):
        for item in value:
            restamp(item, slug_of, counter, moved)
        return
    if not isinstance(value, dict):
        return
    person = value.get("p")
    if person and moved and person in moved:
        value["p"] = person = moved[person]
        if "g" in value:
            value["g"] = slug_of.get(person) or value["g"]
        counter[0] += 1
    elif person and "g" in value and value["g"]:
        # An unresolved mention stores an empty slug on purpose; leave it empty.
        current = slug_of.get(person)
        if current is not None and current != value["g"]:
            value["g"] = current
            counter[0] += 1
    for item in value.values():
        restamp(item, slug_of, counter, moved)


def settle_merged_candidates(source, slug_of):
    """An undecided step whose candidates a merge has made one man is decided: it is him.

    «محمد بن سليمان الديلمي» was undecided between n001013 and n067301 until the second was
    merged into the first; left alone, the page offered «one of 2 men» and both links opened
    the same page. The step takes his id and slug and joins the chain's links. Returns how
    many steps were settled; `source` is changed in place.
    """
    settled = 0
    people = source.get("chain_people") or []
    links = source.get("chain_links")
    for step in people:
        candidates = step.get("c")
        if not candidates or step.get("p"):
            continue
        unique = []
        for candidate in candidates:
            if candidate.get("p") and candidate["p"] not in {c["p"] for c in unique}:
                unique.append(candidate)
        if len(unique) == len(candidates):
            continue
        if len(unique) > 1:
            step["c"] = unique
            settled += 1
            continue
        man = unique[0]["p"] if unique else None
        if not man:
            continue
        step["p"], step["g"], step["o"] = man, slug_of.get(man, unique[0].get("g", "")), "merged"
        step.pop("c", None)
        step.pop("rf", None)
        if links is not None and not any(link.get("s") == step["s"] for link in links):
            links.append({"p": man, "s": step["s"], "t": step.get("t", ""), "e": step["e"],
                          "g": step["g"]})
            links.sort(key=lambda link: link["s"])
        settled += 1
    return settled


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--es-host", default="http://localhost:9200")
    parser.add_argument("--narrators-index", default=NARRATORS,
                        help="the narrator index to read slugs and moves from")
    parser.add_argument("--index", default=HADITH, help="the hadith index whose chains to restamp")
    parser.add_argument("--apply", action="store_true",
                        help="write the corrected links back; otherwise only count them")
    args = parser.parse_args()
    host = args.es_host.rstrip("/")

    moved = {}
    slug_of = slugs(host, moved, args.narrators_index)
    print("%d narrators, %d moved to another narrator" % (len(slug_of), len(moved)))

    body = {"size": 200, "sort": ["_doc"], "_source": list(LINK_FIELDS),
            "query": {"bool": {"should": [{"exists": {"field": f}} for f in LINK_FIELDS],
                               "minimum_should_match": 1}}}
    scroll = post(host, "/%s/_search?scroll=5m&filter_path=_scroll_id,hits.hits._id,"
                  "hits.hits._source" % args.index, body)
    scroll_id = scroll.get("_scroll_id")
    docs = spans = touched = 0
    pending = []
    try:
        while True:
            hits = scroll.get("hits", {}).get("hits", [])
            if not hits:
                break
            for hit in hits:
                docs += 1
                changed = {}
                for field in LINK_FIELDS:
                    links = hit["_source"].get(field)
                    if not links:
                        continue
                    counter = [0]
                    restamp(links, slug_of, counter, moved)
                    if counter[0]:
                        changed[field] = links
                        spans += counter[0]
                settled = settle_merged_candidates(hit["_source"], slug_of)
                if settled:
                    for field in ("chain_people", "chain_links"):
                        if hit["_source"].get(field) is not None:
                            changed[field] = hit["_source"][field]
                    spans += settled
                if changed:
                    touched += 1
                    pending += [{"update": {"_index": args.index, "_id": hit["_id"]}},
                                {"doc": changed}]
                    if args.apply and len(pending) >= PAGE * 2:
                        bulk(host, pending)
                        pending = []
                    elif not args.apply:
                        pending = []
            scroll = post(host, "/_search/scroll?filter_path=_scroll_id,hits.hits._id,"
                          "hits.hits._source", {"scroll": "5m", "scroll_id": scroll_id})
            scroll_id = scroll.get("_scroll_id") or scroll_id
        if args.apply and pending:
            bulk(host, pending)
    finally:
        if scroll_id:
            try:
                urllib.request.urlopen(urllib.request.Request(
                    host + "/_search/scroll", method="DELETE",
                    data=json.dumps({"scroll_id": [scroll_id]}).encode(),
                    headers={"Content-Type": "application/json"}))
            except Exception:
                pass
    print("%d narrations read, %d carry a stale slug, %d spans restamped%s"
          % (docs, touched, spans, "" if args.apply else " (dry run)"))


if __name__ == "__main__":
    main()
