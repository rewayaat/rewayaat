#!/usr/bin/env python3
"""Build a staging narration index from a production dump plus a new book's documents.

    python3 -I scripts/twins/load_staging.py --es-host http://localhost:9202 --index NAME \
        --prod PROD_DIR --docs ROOT/build/docs.jsonl [--only-docs]

PROD_DIR holds index.json (the GET /index answer) and hadith.jsonl. The index gets production's
own mapping and analysis plus `ai_generated`. --only-docs writes the new book into an index that is there.
"""
import argparse
import json
import urllib.request


def call(url, body=None, method=None, kind="application/json"):
    data = body.encode() if isinstance(body, str) else json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"), headers={"Content-Type": kind})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--es-host", default="http://localhost:9202")
    ap.add_argument("--index", required=True)
    ap.add_argument("--prod")
    ap.add_argument("--docs", required=True)
    ap.add_argument("--only-docs", action="store_true")
    a = ap.parse_args()
    if a.es_host.rstrip("/").endswith((":9200", ":9201")):
        raise SystemExit("staging only: refusing a host that may be production or the shared local index")
    files = [a.docs]
    if not a.only_docs:
        spec = next(iter(json.load(open(f"{a.prod}/index.json")).values()))
        s = spec["settings"]["index"]
        spec["mappings"]["properties"]["ai_generated"] = {"type": "boolean"}
        keep = {k: s[k] for k in ("analysis", "similarity", "mapping", "max_ngram_diff") if k in s}
        call(f"{a.es_host}/{a.index}", {"mappings": spec["mappings"], "settings": {
            "index": {**keep, "number_of_shards": 1, "number_of_replicas": 0, "refresh_interval": "-1"}}}, "PUT")
        files.insert(0, f"{a.prod}/hadith.jsonl")
    n, buf = 0, []

    def flush():
        nonlocal n
        if buf:
            got = call(f"{a.es_host}/{a.index}/_bulk", "\n".join(buf) + "\n", "POST", "application/x-ndjson")
            if got["errors"]:
                raise SystemExit(next(i for i in got["items"] if "error" in next(iter(i.values()))))
            n += len(buf) // 2
            buf.clear()

    for f in files:
        for line in open(f):
            d = json.loads(line)
            buf += [json.dumps({"index": {"_id": d.pop("_id")}}), json.dumps(d, ensure_ascii=False)]
            if len(buf) >= 1000:
                flush()
        flush()
    call(f"{a.es_host}/{a.index}/_settings", {"index": {"refresh_interval": "1s"}}, "PUT")
    call(f"{a.es_host}/{a.index}/_refresh", method="POST")
    print(n, "written;", call(f"{a.es_host}/{a.index}/_count")["count"], "in", a.index)


if __name__ == "__main__":
    main()
