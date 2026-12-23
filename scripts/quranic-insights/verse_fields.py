#!/usr/bin/env python3
"""
Writes the verses each narration is linked to onto the narration itself, so the search can
filter and count by verse the way it does by topic, book and narrator.

    verse_keys    keyword  every verse a shown link points at, "2:255"
    verse_surahs  keyword  every surah those verses sit in, plus a surah the text names, "2"

The source is verse_links_v3.jsonl (build_insights_index.py --spans): one record per verse
or surah a narration is linked to. Only records with shown: true count, the same rule the
page follows. Ranges are already expanded there, one record per verse.

Run order on an index:
    1. the mapping gets the two fields (adding fields to a live index is allowed);
    2. every narration that has them is cleared, so a narration that lost its links loses
       them here too;
    3. the new values are written as partial updates.
Between 2 and 3 the filter briefly finds nothing; it takes seconds.

    python3 scripts/quranic-insights/verse_fields.py --es-host http://localhost:9202 \
        --index rewayaat_hadith_tahdhib_20261217 --links tmp/qlight-v2-tahdhib/verse_links_v3.jsonl
    ... --dry-run     counts only
    ... --clear-only  takes the fields away again (the rollback)

Every rebuild of the narration index must run this again, as it does chain_links: the
fields live only on the narration documents.
"""
import argparse
import collections
import json
import sys
import urllib.error
import urllib.request


def call(method, url, body=None, ndjson=False):
    data = None
    if body is not None:
        data = (body if ndjson else json.dumps(body)).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/x-ndjson" if ndjson else "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {url} -> {e.code}: {e.read()[:500]!r}")


def fields_by_narration(path):
    keys = collections.defaultdict(set)
    surahs = collections.defaultdict(set)
    for line in open(path, encoding="utf-8"):
        rec = json.loads(line)
        if not rec.get("shown"):
            continue
        hid = rec["hadith_id"]
        target = rec["doc_id"].split("|", 1)[0]
        if target.startswith("surah:"):
            surahs[hid].add(target[len("surah:"):])
            continue
        keys[hid].add(target)
        surahs[hid].add(target.split(":", 1)[0])
    out = {}
    for hid in set(keys) | set(surahs):
        out[hid] = {
            "verse_keys": sorted(keys[hid], key=lambda k: tuple(int(x) for x in k.split(":"))),
            "verse_surahs": sorted(surahs[hid], key=int),
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es-host", required=True)
    ap.add_argument("--index", required=True, help="the concrete narration index, not an alias")
    ap.add_argument("--links", help="verse_links_v3.jsonl")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--clear-only", action="store_true")
    args = ap.parse_args()
    host, index = args.es_host.rstrip("/"), args.index

    if args.clear_only:
        data = {}
    else:
        if not args.links:
            sys.exit("--links is required unless --clear-only")
        data = fields_by_narration(args.links)
    verses = sum(len(v["verse_keys"]) for v in data.values())
    print(f"{len(data)} narrations, {verses} verse links, "
          f"{len({k for v in data.values() for k in v['verse_keys']})} distinct verses")
    if args.dry_run:
        return

    call("PUT", f"{host}/{index}/_mapping", {"properties": {
        "verse_keys": {"type": "keyword"},
        "verse_surahs": {"type": "keyword"}}})

    cleared = call("POST", f"{host}/{index}/_update_by_query?conflicts=proceed&refresh=true", {
        "query": {"bool": {"should": [{"exists": {"field": "verse_keys"}},
                                      {"exists": {"field": "verse_surahs"}}]}},
        "script": {"source": "ctx._source.remove('verse_keys'); ctx._source.remove('verse_surahs')"}})
    print(f"cleared {cleared.get('updated', 0)}")

    ids = list(data)
    written = missing = 0
    for i in range(0, len(ids), 500):
        lines = []
        for hid in ids[i:i + 500]:
            lines.append(json.dumps({"update": {"_index": index, "_id": hid}}))
            lines.append(json.dumps({"doc": data[hid]}, ensure_ascii=False))
        resp = call("POST", f"{host}/_bulk", "\n".join(lines) + "\n", ndjson=True)
        for item in resp.get("items", []):
            status = item["update"].get("status")
            if status == 404:
                missing += 1
            elif status in (200, 201):
                written += 1
            else:
                print("error:", item["update"].get("_id"), item["update"].get("error"))
    call("POST", f"{host}/{index}/_refresh")
    print(f"written {written}, not in the index {missing}")
    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
