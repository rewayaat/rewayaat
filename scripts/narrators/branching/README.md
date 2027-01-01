# Branching chains: the data repair

Run in order, in the work folder that holds `prod.jsonl` (a copy of the live chains) and `ledger12.jsonl` (the readings):

1. `merge.py` puts the readings and the live links together.
2. `extend.py` carries on chains that stop before the text does (found by `tails.py`).
3. `unstick.py` cuts boxes that hold two people, and corrects the few misread chains by hand.
4. `repair.py` takes out words that are nobody (`nobody.json`) and names who can be named; every change goes to `changes.jsonl` with its reason.
5. `load.py` writes a preview index. It is not for the live one.

Checks: `gone.py` (live links lost), `residue.py` (boxes still holding two), `joints.py` (arrows against the words between the names), `every.py` (opens every changed page).

`full.sh` runs all of it, checks and preview load included. Always start again from `merge.py`: `unstick.py` writes over `merged.jsonl`. `spellings.py` must have run once (the names each narrator's page carries). `versus.py` sets every live link beside the repaired one, `same.py` sets the preview index beside the data, and `page.py` writes the review page.

## Putting it live

Code first: without `chain_shape` a chain is drawn as one line, as before. Then the data, in place:

1. `drift.py` against the served index (reads only). Where a narration has changed since `prod.jsonl`
   was taken: `moved.py`, `refresh.py`, `full.sh`, and `drift.py` again.
2. Take a snapshot.
3. `ship.py check`, `ship.py write --save FILE`, `ship.py verify`. It refuses to write anything if one
   narration has changed since, and FILE holds the old values.
4. Restart the site and the connector (narrator pages are held for six hours).
5. Open pages of each kind on the site, in search and through the connector.

Undo: `ship.py undo --save FILE`, then restart.

## The narrator pages afterwards

Teachers and students are read from the chains by `isnad_neighbours.py`, which follows `chain_shape`
where a chain has one. To bring the served pages up to date without losing what has been corrected on
them directly: build twice with the same code, on the chains before and after (`index_people.py
--hadith-index`), then `pages_patch.py LIVE OLD NEW pages.json` and `pages_ship.py check|write|verify`.
`pages_ship.py undo` puts the pages back. Restart the site after either.

## The Imams

`imams_rules.py` finds them where they are named or are plainly the father of the one before and have no
link; `imams_apply.py` adds what was read by hand. A place in a run of Imams outranks the name printed
there («محمد بن علي» is two of them). «عن أبيه عن جده» is the first man's own grandfather: al-Kafi 1:155
says so («وحديث أبي حديث جدي، وحديث جدي حديث الحسين»), and so does every bare chain that goes on past him.

## The mashyakha of al-Faqih

Al-Saduq opens a narration with the man he quotes, and gives his own route to that man once, at the end
of the book. `supplied_apply.py` (on `masha.py`, `masha2.py`, `supplied.py`, `supplied2.py`) finds the
entry for each opening and writes `chain_supplied`; `release4.py` lays it over the live chains as whole
records, which is what `ship.py --want` takes. It is never part of the printed chain: the page outlines
it and links to the entries, and the connector gives it apart, as `from_mashyakha`.

`drawn.py SHARD OF` reads every tree back out of a running site's pages and compares each line in it with
the stored chain. Run it after any change to `ChainShape`, `SuppliedRoutes` or the templates.

## The mashyakha of al-Tusi

His list is at the end of the Tahdhib and the Istibsar, in no volume we hold; it is taken from Wasa'il
30:129-142, which copies it whole (`tusi1.py` compares two printed editions). `tusi2.py` holds the 45
routes as written out by hand and checks that every man in them is named in the entry; `tusi_build.py`
writes `src/main/resources/data/mashyakha-tusi.json`, which the app reads. A narration only points into it:
`{list: "tusi", number, at}`. `tusi3.py` matches by the page of the man who opens the chain, `tusi4.py`
frees openings with a stray word in them («ذلك محمد بن يعقوب»), `release5.py` makes the file `ship.py` takes.

Al-Tusi says «ومن جملة ما ذكرته عن ...» of some routes, and does not say which narration came by which.
They are shown one at a time and none is called the narration's own.

`release5b.py`, `release5c.py` and `release5d.py` correct what the whole-route check found, in that order: lines the text
does not have; «رويته عن أبي» in al-Saduq's entries, which is always his own father; and routes hung on the wrong man where
a chain opens «وعنه عن» or «وبهذا الإسناد عن». What ships is `release5d.jsonl`. `drawn.py` compares every route
from top to bottom, not pairs of men: a pair can be right in a route the book never gave.

Every man has one box where that adds no such route (`core/Weave`); where it would, he keeps two.
