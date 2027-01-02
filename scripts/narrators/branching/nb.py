import sys,pickle; sys.path.insert(0,"/mnt/share/git/rewayaat-branching/scripts/narrators")
import isnad_neighbours as n
o,s=n.build("http://localhost:9301","rewayaat_hadith"); pickle.dump(o,open("nb_live.pkl","wb")); print(len(o),s)
