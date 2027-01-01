set -e
cd /mnt/share/rewayaat-backup/tmp/branching_chains_20261231
python3 merge.py; python3 extend.py; python3 unstick.py > un.log; grep "^Counter\|^ABD" un.log; python3 repair.py > rep.log; tail -n +2 rep.log
python3 gone.py; python3 residue.py > res.log; grep "==" res.log
