#!/usr/bin/env python3
"""Write the tagging agents' inputs: 250-narration JSON-lines batches and the slug list.

docs/pipelines/topic-tagging.md explains why the batches are this size and shape (agents
handed 500-narration arrays scripted keyword matches instead of reading).

    python3 scripts/tagging/make_tag_batches.py --es-url http://localhost:9202 \
        --index tahdhib_staging_20261217 --work-dir <work> [--books 'A|B'] [--untagged-only]

Writes <work>/input250/batch_NNNN.jsonl (id, chapter, english <= 700 chars, arabic <= 450)
and <work>/taggable_slugs.tsv (slug, English, Arabic, parent). Outputs go to <work>/output250/.
"""
import argparse
import json
import urllib.request
from pathlib import Path

TAXONOMY = Path(__file__).resolve().parents[2] / "src/main/resources/static/taxonomy.json"


def post(url, body):
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--es-url", default="http://localhost:9200")
    parser.add_argument("--index", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--books", help="|-separated book names (default: all)")
    parser.add_argument("--untagged-only", action="store_true", help="only narrations without topic_tags")
    parser.add_argument("--batch-size", type=int, default=250)
    args = parser.parse_args()
    work = Path(args.work_dir)
    (work / "input250").mkdir(parents=True, exist_ok=True)
    (work / "output250").mkdir(parents=True, exist_ok=True)

    taxonomy = json.loads(TAXONOMY.read_text(encoding="utf-8"))
    with open(work / "taggable_slugs.tsv", "w", encoding="utf-8") as handle:
        for t in taxonomy:
            if t.get("taggable", True) is not False:
                handle.write("\t".join((t["slug"], t.get("en", ""), t.get("ar", ""), t.get("category", ""))) + "\n")

    filters = []
    if args.books:
        filters.append({"terms": {"book": args.books.split("|")}})
    must_not = [{"exists": {"field": "topic_tags"}}] if args.untagged_only else []
    body = {"size": 1000, "sort": ["_doc"], "_source": ["chapter", "english", "arabic", "volume", "number"],
            "query": {"bool": {"filter": filters, "must_not": must_not}}}
    base = args.es_url.rstrip("/")
    page = post(f"{base}/{args.index}/_search?scroll=5m", body)
    rows = []
    while page["hits"]["hits"]:
        for hit in page["hits"]["hits"]:
            s = hit["_source"]
            rows.append({"id": hit["_id"], "chapter": s.get("chapter") or "",
                         "english": (s.get("english") or "")[:700], "arabic": (s.get("arabic") or "")[:450],
                         "_order": (int(s.get("volume") or 0), int(s.get("number") or 0))})
        page = post(f"{base}/_search/scroll", {"scroll": "5m", "scroll_id": page["_scroll_id"]})
    rows.sort(key=lambda r: r["_order"])
    for i in range(0, len(rows), args.batch_size):
        with open(work / "input250" / f"batch_{i // args.batch_size + 1:04d}.jsonl", "w", encoding="utf-8") as handle:
            for r in rows[i:i + args.batch_size]:
                r = {k: v for k, v in r.items() if k != "_order"}
                handle.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} narrations in {-(-len(rows) // args.batch_size)} batches -> {work / 'input250'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
