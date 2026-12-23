#!/usr/bin/env python3
"""Check a span-pass output batch against its input. Exits non-zero on any error.

    python3 scripts/quranic-insights/validate_spans.py <input.jsonl> <output.jsonl>
    python3 scripts/quranic-insights/validate_spans.py --all <inputs dir> <outputs dir>
    python3 scripts/quranic-insights/validate_spans.py --pending <inputs dir> <outputs dir>
        # prints a JSON list of batch names with no output or a failing one: the
        # span-pass workflow's args, so a rerun picks up exactly what is left

What a wrong answer could break is checked, not trusted: every span must be an exact
substring of its field; an Arabic quote must share most of its consonant skeleton with
the verse it names; a verse the agent added must prove itself (check_ar, or an Arabic quote
that passes); a high-confidence span on a verse nobody reviewed must come with a reason.
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quoted_verses import tokens  # noqa: E402

QURAN = os.environ.get("QURAN_JSONL", "tmp/qlight-v2/sources/quran.jsonl")
FIELDS = {"arabic", "english", "chapter"}
KINDS = {"quote", "partial_quote", "variant", "paraphrase", "number", "surah_name",
         "named_verse", "echo", "story"}
LINK_KINDS = {"quoted", "explains", "ruling", "theme", "none"}
ARABIC = re.compile(r"[؀-ۿ]")
MAX_EN_WORDS = 40
# Share of a span's Arabic words that must occur in the verse it names.
MIN_OVERLAP = {"quote": 0.75, "partial_quote": 0.6, "variant": 0.4}

_verses = None


def verses():
    global _verses
    if _verses is None:
        _verses = {}
        for line in open(QURAN):
            v = json.loads(line)
            _verses[v["_id"]] = [t[0] for t in tokens(v["text_arabic"])]
    return _verses


def expand(target):
    if target.startswith("surah:"):
        n = target[6:]
        return None if not n.isdigit() or not 1 <= int(n) <= 114 else []
    m = re.fullmatch(r"(\d+):(\d+)(?:-(\d+))?", target)
    if not m:
        return None
    a, b = int(m[2]), int(m[3] or m[2])
    keys = [f"{m[1]}:{i}" for i in range(a, b + 1)]
    if b < a or b - a > 60 or any(k not in verses() for k in keys):
        return None
    return keys


def squeeze(word):
    """Doubled letters collapse: the Uthmani ٱلَّيۡل has one lam where the books write الليل."""
    return re.sub(r"(.)\1+", r"\1", word)


def overlap(text, keys):
    words = [squeeze(t[0]) for t in tokens(text)]
    if not words:
        return 0.0
    pool = set()
    for k in keys:
        pool.update(squeeze(w) for w in verses()[k])
    return sum(w in pool for w in words) / len(words)


def check_ar_matches(verse_key, check_ar):
    words = [t[0] for t in tokens(check_ar or "")]
    vw = verses().get(verse_key)
    if not vw or len(words) < 2:
        return False
    n = len(words)
    return any(vw[i:i + n] == words for i in range(len(vw) - n + 1))


def validate(inp_path, out_path):
    errors = []
    inputs = [json.loads(l) for l in open(inp_path) if l.strip()]
    try:
        outputs = [json.loads(l) for l in open(out_path) if l.strip()]
    except (OSError, json.JSONDecodeError) as e:
        return [f"cannot read output: {e}"]
    by_id = {}
    for o in outputs:
        if o.get("hadith_id") in by_id:
            errors.append(f"{o.get('hadith_id')}: appears twice")
        by_id[o.get("hadith_id")] = o
    for item in inputs:
        hid = item["hadith_id"]
        o = by_id.pop(hid, None)
        if o is None:
            errors.append(f"{hid}: missing from output")
            continue
        if o.get("text_hash") != item["text_hash"]:
            errors.append(f"{hid}: text_hash does not match the input")
        for key in ("spans", "verses", "surahs", "new_links"):
            if not isinstance(o.get(key), list):
                errors.append(f"{hid}: {key} must be a list")
        if any(not isinstance(o.get(k), list) for k in ("spans", "verses", "surahs", "new_links")):
            continue
        given = {c["verse_key"]: c for c in item.get("verses", [])}
        given_surahs = {s["surah"] for s in item.get("surahs", [])}
        links = {}
        for ln in o["new_links"]:
            vk = ln.get("verse_key")
            where = f"{hid} new_link {vk}"
            if vk in links:
                errors.append(f"{where}: listed twice")
            links[vk] = ln
            if vk not in verses():
                errors.append(f"{where}: not a verse key")
                continue
            if ln.get("kind") not in LINK_KINDS:
                errors.append(f"{where}: kind must be one of {sorted(LINK_KINDS)}")
            en, ar = (ln.get("reason_en") or "").strip(), (ln.get("reason_ar") or "").strip()
            if ln.get("kind") == "none":
                if ln.get("check_ar") and not check_ar_matches(vk, ln["check_ar"]):
                    errors.append(f"{where}: check_ar does not match the verse text")
                continue
            if not en or len(en.split()) > MAX_EN_WORDS or ARABIC.search(en):
                errors.append(f"{where}: reason_en missing, over {MAX_EN_WORDS} words, or contains Arabic")
            if not ar or not ARABIC.search(ar):
                errors.append(f"{where}: reason_ar missing or not Arabic")
            if ln.get("check_ar") and not check_ar_matches(vk, ln["check_ar"]):
                errors.append(f"{where}: check_ar does not match the verse text")

        targeted, proven, high = set(), set(), set()
        for i, sp in enumerate(o["spans"]):
            where = f"{hid} span {i + 1}"
            field, text, target = sp.get("field"), sp.get("text") or "", sp.get("target") or ""
            if field not in FIELDS:
                errors.append(f"{where}: field must be one of {sorted(FIELDS)}")
                continue
            source = item.get(field) or ""
            count = source.count(text) if text else 0
            if not text or count == 0:
                errors.append(f"{where}: text is not an exact substring of {field}: «{text[:60]}»")
                continue
            occ = sp.get("occurrence")
            if occ is not None and (not isinstance(occ, int) or not 1 <= occ <= count):
                errors.append(f"{where}: occurrence {occ} but the text occurs {count} time(s)")
            if count > 1 and occ is None:
                errors.append(f"{where}: the text occurs {count} times in {field}; say which with occurrence")
            if sp.get("kind") not in KINDS:
                errors.append(f"{where}: kind must be one of {sorted(KINDS)}")
            if sp.get("confidence") not in ("high", "medium"):
                errors.append(f"{where}: confidence must be high or medium")
            keys = expand(target)
            if keys is None:
                errors.append(f"{where}: target {target!r} is not a verse, a range or surah:N")
                continue
            for a in sp.get("also") or []:
                if expand(a) is None:
                    errors.append(f"{where}: also {a!r} is not a verse")
            if target.startswith("surah:"):
                if sp.get("kind") not in ("surah_name", "number"):
                    errors.append(f"{where}: a surah target needs kind surah_name or number")
                continue
            if field == "arabic" and sp.get("kind") in MIN_OVERLAP:
                share = overlap(text, keys + [k for a in sp.get("also") or [] for k in (expand(a) or [])])
                if share < MIN_OVERLAP[sp["kind"]]:
                    errors.append(f"{where}: only {share:.0%} of «{text[:50]}» is in {target}; "
                                  f"wrong verse, or not a {sp['kind']}")
                else:
                    proven.update(keys)
            if sp.get("check_ar"):
                if len(keys) == 1 and check_ar_matches(keys[0], sp["check_ar"]):
                    proven.update(keys)
                else:
                    errors.append(f"{where}: check_ar does not match {target}")
            targeted.update(keys)
            if sp.get("confidence") == "high" and len(keys) == 1:
                high.add(keys[0])

        decided = {}
        for d in o["verses"]:
            vk = d.get("verse_key")
            if vk in decided:
                errors.append(f"{hid} verse {vk}: decided twice")
            decided[vk] = d.get("in_text")
            if not isinstance(d.get("in_text"), bool):
                errors.append(f"{hid} verse {vk}: in_text must be true or false")
            elif d["in_text"] and vk not in targeted:
                errors.append(f"{hid} verse {vk}: in_text is true but no span targets it")
            elif not d["in_text"] and vk in targeted:
                errors.append(f"{hid} verse {vk}: a span targets it but in_text is false")
        for vk in given:
            if vk not in decided:
                errors.append(f"{hid} verse {vk}: not decided")
        for d in o["surahs"]:
            if not isinstance(d.get("in_text"), bool):
                errors.append(f"{hid} surah {d.get('surah')}: in_text must be true or false")
        missing_s = given_surahs - {d.get("surah") for d in o["surahs"]}
        if missing_s:
            errors.append(f"{hid}: surahs not decided: {sorted(missing_s)}")

        for vk in targeted - set(given):
            if vk not in proven and not check_ar_matches(vk, (links.get(vk) or {}).get("check_ar")):
                errors.append(f"{hid} {vk}: a verse you added needs an Arabic quote that matches it, "
                              f"or check_ar on its span (or on its new_link)")
        for vk in high:
            if not (given.get(vk) or {}).get("reviewed") and vk not in links:
                errors.append(f"{hid} {vk}: high-confidence span on an unreviewed verse needs a new_link")
    for hid in by_id:
        errors.append(f"{hid}: in output but not in input")
    return errors


def main():
    if sys.argv[1] == "--pending":
        inp_dir, out_dir = sys.argv[2], sys.argv[3]
        names = sorted(f for f in os.listdir(inp_dir) if f.endswith(".jsonl"))
        pending = [f[:-len(".jsonl")] for f in names
                   if not os.path.exists(os.path.join(out_dir, f))
                   or validate(os.path.join(inp_dir, f), os.path.join(out_dir, f))]
        print(json.dumps(pending))
        print(f"{len(pending)} of {len(names)} batches pending", file=sys.stderr)
        return
    if sys.argv[1] == "--all":
        inp_dir, out_dir = sys.argv[2], sys.argv[3]
        bad = 0
        names = sorted(f for f in os.listdir(inp_dir) if f.endswith(".jsonl"))
        done = [f for f in names if os.path.exists(os.path.join(out_dir, f))]
        for f in done:
            errs = validate(os.path.join(inp_dir, f), os.path.join(out_dir, f))
            if errs:
                bad += 1
                print(f"{f}: {len(errs)} error(s), first: {errs[0]}")
        print(f"{len(done)}/{len(names)} batches have output; {bad} with errors")
        sys.exit(1 if bad else 0)
    errs = validate(sys.argv[1], sys.argv[2])
    for e in errs[:60]:
        print(e)
    print("OK" if not errs else f"{len(errs)} error(s)")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
