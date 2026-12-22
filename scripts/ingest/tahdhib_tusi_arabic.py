#!/usr/bin/env python3
"""Find the Arabic of al-Ṭūsī's own remarks, for the narrations whose English carries one.

Bab Ul Qaim prints al-Ṭūsī's comments ([AL TUSI]) before the narration they introduce; the
extractor keeps them as that narration's tusi_preface_en. The Arabic is in OpenITI's printed
text, between the narrations: whatever stands after the previous narration's own words and
before this one is al-Ṭūsī's (or, at a chapter's head, the Muqniʿa passage he is commenting on).

So for narration N: find N in the printing by its text, take the stretch from the previous
narration's line up to N, and cut off the previous narration's words by locating where its
Thaqalayn Arabic ends. What remains is the remark. Nothing is guessed: a narration is left
without Arabic when either text cannot be found.

    python3 scripts/ingest/tahdhib_tusi_arabic.py --root /mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib \
        --openiti <file> --out <json>
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "i18n"))
from match_tahdhib_chapters import squash  # noqa: E402
from match_chapters_by_matn import flatten  # noqa: E402

NOISE = re.compile(r"PageV\d+P\d+|\bms\d+\b|#+|~~|\(\d+\)\s*\*?\s*\d*\s*-?")


def clean(text):
    return re.sub(r"\s+", " ", NOISE.sub(" ", text)).strip()


def units(path):
    """Each narration line of the printing with everything printed after it up to the next one."""
    out, cur = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("### $") or line.startswith("### |"):
            if cur is not None:
                out.append(cur)
            cur = {"kind": "n" if line.startswith("### $") else "h", "lines": [re.sub(r"^### [$|]+\s*", "", line)]}
        elif cur is not None and (line.startswith("# ") or line.startswith("~~")):
            cur["lines"].append(line)
    if cur is not None:
        out.append(cur)
    for u in out:
        u["raw"] = clean(" ".join(u["lines"]))
        u["sq"] = squash(u["raw"])
    return out


def squash_map(raw):
    """squash() of raw, with each kept character's position in raw."""
    keep, pos = [], []
    for i, ch in enumerate(raw):
        s = squash(ch)
        if s:
            keep.append(s)
            pos.append(i)
    return "".join(keep), pos


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--openiti", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    U = units(a.openiti)
    rows = [json.loads(l) for v in range(1, 6) for l in open(a.root / "extracted" / f"tahdhib_v{v}.jsonl")]
    found, results = 0, {}
    for i, r in enumerate(rows):
        if not r.get("tusi_preface_en"):
            continue
        key = f"{r['volume']}:{r['number']}"
        t = squash(r["arabic"])
        # Several windows: the chain at the front is spelled differently between editions
        # more often than the matn, so the first characters alone miss a fifth of them.
        probes = [t[int(len(t) * f): int(len(t) * f) + 35] for f in (0.0, 0.3, 0.55, 0.8)]
        probes = [p for p in probes if len(p) >= 25] or ([t] if t else [])
        hits = [j for j, u in enumerate(U) if u["kind"] == "n" and sum(p in u["sq"] for p in probes) >= min(2, len(probes))]
        if not hits:
            results[key] = {"status": "narration not found in the printing"}
            continue
        prev = rows[i - 1] if i and rows[i - 1]["volume"] == r["volume"] else None
        best = None
        for j in hits:
            before = U[j - 1] if j else None
            if before is None:
                continue
            raw = before["raw"]
            sq, pos = squash_map(raw)
            if before["kind"] == "h":
                cut = 0                      # chapter head: all that follows the title line
                start_raw = len(before["lines"][0]) and len(clean(before["lines"][0]))
            else:
                if not prev:
                    continue
                ptext = squash(prev["arabic"])
                at, tail = -1, ""
                for back in (0, 12, 30, 60):       # the last words may be spelled differently
                    tail = ptext[max(0, len(ptext) - back - 30): len(ptext) - back]
                    if len(tail) >= 20:
                        at = sq.rfind(tail)
                        if at >= 0:
                            break
                if at < 0:
                    continue
                cut = at + len(tail)
                if back:                            # skip the previous narration's last words too
                    rest = sq[cut:]
                    lost = ptext[len(ptext) - back:]
                    k = rest.find(lost[-8:]) if len(lost) >= 8 else -1
                    if 0 <= k <= back + 20:
                        cut += k + 8
                start_raw = pos[cut - 1] + 1
            remark = raw[start_raw:].strip(" .:،")
            if len(squash(remark)) >= 15:
                best = remark
                break
        if best:
            found += 1
            results[key] = {"status": "ok", "ar": best, "en": r["tusi_preface_en"]}
        else:
            results[key] = {"status": "remark not located", "en": r["tusi_preface_en"]}
    a.out.write_text(json.dumps(results, ensure_ascii=False, indent=1))
    print(f"{len(results)} narrations with an English remark; Arabic found for {found}")


if __name__ == "__main__":
    main()
