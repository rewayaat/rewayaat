# Branching chains: the data repair

Run in order, in the work folder that holds `prod.jsonl` (a copy of the live chains) and `ledger12.jsonl` (the readings):

1. `merge.py` puts the readings and the live links together.
2. `extend.py` carries on chains that stop before the text does (found by `tails.py`).
3. `unstick.py` cuts boxes that hold two people, and corrects the few misread chains by hand.
4. `repair.py` takes out words that are nobody (`nobody.json`) and names who can be named; every change goes to `changes.jsonl` with its reason.
5. `load.py` writes a preview index. It is not for the live one.

Checks: `gone.py` (live links lost), `residue.py` (boxes still holding two), `joints.py` (arrows against the words between the names), `every.py` (opens every changed page).
