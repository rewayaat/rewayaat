#!/usr/bin/env python3
"""Collect the Sonnet review outputs into the report page's data file.

    python3 build_report.py --root /mnt/share/rewayaat-backup/bab-ul-qaim/tahdhib

Reads ROOT/review/inputs + outputs, writes ROOT/review/report/findings.json and copies
report_page.html beside it as index.html. Every quoted span is checked against the
input; a finding whose quote is not verbatim is kept but marked unverified.
"""
import argparse, json, shutil
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--root", type=Path, required=True)
a = ap.parse_args()
rev = a.root / "review"
out_dir = rev / "report"
out_dir.mkdir(exist_ok=True)
thaq_url = {}
for v in range(1, 6):
    for x in json.load(open(a.root / "thaqalayn" / f"v{v}.json")):
        thaq_url[f"tahdhib-v{v}-{x['id']}"] = x.get("URL")

findings, texts, reviewed, batches, by_vol = [], {}, 0, [], {}
for inp_path in sorted((rev / "inputs").glob("batch_*.jsonl")):
    b = inp_path.stem.split("_")[1]
    out_path = rev / "outputs" / f"batch_{b}.json"
    if not out_path.exists():
        continue
    inp = {r["uid"]: r for r in map(json.loads, open(inp_path))}
    out = json.load(open(out_path))
    covered = {o["uid"] for o in out} & set(inp)
    reviewed += len(covered)
    for u in covered:
        by_vol[inp[u]["volume"]] = by_vol.get(inp[u]["volume"], 0) + 1
    batches.append(b)
    for o in out:
        src = inp.get(o["uid"])
        if not src:
            continue
        for e in o.get("errors", []):
            en, ar = e.get("english", ""), e.get("arabic", "")
            ok = (not en or en in src["english"] or en in src["source_line"]) and (not ar or ar in src["arabic"])
            findings.append({
                "uid": o["uid"], "v": src["volume"], "n": src["number"], "ch": src["chapter"],
                "sev": e.get("severity"), "type": e.get("type"), "ar": ar, "en": en,
                "fix": e.get("suggested", ""), "why": e.get("why", ""), "ok": ok,
            })
            texts[o["uid"]] = {"ar": src["arabic"], "en": src["english"], "src": src["source_line"], "url": thaq_url.get(o["uid"])}

total = sum(1 for _ in (a.root / "extracted").glob("*.jsonl") for _ in open(_))
data = {"reviewed": reviewed, "reviewedByVol": by_vol, "total": total, "batches": batches, "findings": findings, "texts": texts}
json.dump(data, open(out_dir / "findings.json", "w"), ensure_ascii=False, separators=(",", ":"))
shutil.copy(Path(__file__).with_name("report_page.html"), out_dir / "index.html")
by = {}
for f in findings:
    by[f["sev"]] = by.get(f["sev"], 0) + 1
print(f"{reviewed}/{total} reviewed in {len(batches)} batches; {by}; unverified quotes {sum(not f['ok'] for f in findings)}")
