#!/usr/bin/env python3
"""Mark al-Faqīh's mashyakha (volume 5) as part of the book but not narrations.

Sets kind: "mashyakha" on every document of the volume, takes away the topic tags and
similar-narration links they were given as if they were narrations, and takes links to
them out of other narrations' llm_similar. The app (CorpusKinds) then labels them and
leaves them out of narration search, counts and lists. Their text, chains and pages stay.

    python3 scripts/narrators/mashyakha_mark.py --es-host URL --index NAME           # dry run
    python3 scripts/narrators/mashyakha_mark.py --es-host URL --index NAME --apply
"""
import argparse
import json
import urllib.request

BOOK = "Man Lā Yaḥḍuruh al-Faqīh"
VOLUME = {"bool": {"filter": [{"term": {"book": BOOK}}, {"term": {"volume": "5"}}]}}


def call(host, method, path, body=None):
    r = urllib.request.Request(host + path, method=method, headers={"Content-Type": "application/json"},
                               data=json.dumps(body).encode() if body is not None else None)
    return json.load(urllib.request.urlopen(r, timeout=600))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    hits = call(a.es_host, "POST", f"/{a.index}/_search",
                {"size": 1000, "_source": ["topic_tags", "llm_similar"], "query": VOLUME})["hits"]["hits"]
    ids = [h["_id"] for h in hits]
    tagged = sum(1 for h in hits if h["_source"].get("topic_tags"))
    linked = sum(1 for h in hits if h["_source"].get("llm_similar"))
    into = {"bool": {"must_not": [{"ids": {"values": ids}}],
                     "filter": [{"nested": {"path": "llm_similar", "query": {"terms": {"llm_similar.id": ids}}}}]}}
    pointing = call(a.es_host, "POST", f"/{a.index}/_count", {"query": into})["count"]
    print(f"{len(ids)} documents in volume 5; {tagged} with topic tags, {linked} with similar links; "
          f"{pointing} other narrations link to them")
    if len(ids) != 395:
        raise SystemExit(f"expected 395 documents in al-Faqih volume 5, found {len(ids)}: stop and look")
    if not a.apply:
        print("dry run: nothing written")
        return
    call(a.es_host, "PUT", f"/{a.index}/_mapping", {"properties": {"kind": {"type": "keyword"}}})
    r = call(a.es_host, "POST", f"/{a.index}/_update_by_query?refresh=true&conflicts=proceed", {
        "query": VOLUME,
        "script": {"source": "ctx._source.kind = 'mashyakha'; ctx._source.remove('topic_tags');"
                             " ctx._source.remove('llm_similar');"}})
    print("marked:", r["updated"], "conflicts:", r.get("version_conflicts"))
    r = call(a.es_host, "POST", f"/{a.index}/_update_by_query?refresh=true&conflicts=proceed", {
        "query": into,
        "script": {"source": "ctx._source.llm_similar.removeIf(l -> params.ids.contains(l.id));",
                   "params": {"ids": ids}}})
    print("links taken out of:", r["updated"], "conflicts:", r.get("version_conflicts"))


if __name__ == "__main__":
    main()
