#!/usr/bin/env python3
"""
Compare the passages an Elasticsearch alias serves with the file they were loaded from, whole: every
passage, every field, and for each of the Qur'an's verses which passages come back when it is asked for.
A sample is not enough: 16 passages a verse out went live in December 2026 past a check of 43 verses.

    ELASTICSEARCH_URL=... compare_tafsir_passages.py --file passages.jsonl
"""
import argparse, collections, json, sys

from build_tafsir_passages import ALIAS, everything


def by_verse(docs):
    out = collections.defaultdict(collections.Counter)
    for d in docs:
        for key in d["verse_keys"]:
            out[key][json.dumps(d, sort_keys=True, ensure_ascii=False)] += 1
    return out


def differing(file_docs, live_docs):
    """The verses for which the two do not hold exactly the same passages."""
    a, b = by_verse(file_docs), by_verse(live_docs)
    return sorted((k for k in a.keys() | b.keys() if a.get(k) != b.get(k)), key=lambda k: tuple(map(int, k.split(":"))))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--file", required=True)
    a = p.parse_args()
    ours = [json.loads(line) for line in open(a.file, encoding="utf-8")]
    live = [h["_source"] for h in everything(ALIAS)]
    verses = {h["_id"] for h in everything("rewayaat_quran")}
    wrong = differing(ours, live)
    print(f"file {len(ours)} passages, live {len(live)}; {len(verses)} verses compared, {len(wrong)} differ", wrong[:20])
    stray = sorted({k for d in live for k in d["verse_keys"]} - verses)
    print("passages on verses that do not exist:", stray[:10] or "none")
    held = collections.defaultdict(set)
    for d in live:
        held[d["tafsir_slug"]].update(d["verse_keys"])
    for slug, keys in sorted(held.items()):
        print(f"  {slug}: {len(keys & verses)} of {len(verses)} verses")
    sys.exit(bool(wrong or stray or len(ours) != len(live)))
