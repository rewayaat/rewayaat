cd /mnt/share/rewayaat-backup/tmp/branching_chains_20261231
bash all.sh > all.log 2>&1 || { tail -5 all.log; exit 1; }
grep "gone\|==\|kept" all.log
bash ship_local.sh
