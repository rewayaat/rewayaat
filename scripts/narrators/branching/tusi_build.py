"""src/main/resources/data/mashyakha-tusi.json: al-Tusi's list, each entry with its route and his own words"""
import json,sys
from tusi2 import ROUTES,PAGE,graph,words,step
w=words(); out={}
for n,who,e,c in ROUTES:
    o,to=graph(e); out[str(n)]={"covers":c,"page":PAGE[n],"words":w[n],"people":[step(k) for k in o],"to":to}
json.dump(out,open(sys.argv[1],"w"),ensure_ascii=False,indent=1); print(len(out))
