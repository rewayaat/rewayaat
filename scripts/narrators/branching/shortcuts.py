"""a man who took from two, one of whom took from the other: real only where the text says it both ways"""
import json,urllib.request as u
ES="http://localhost:9202/"
def post(p,b): return json.loads(u.urlopen(u.Request(ES+p,json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=60).read())
def each(src,q):
    r=post("rewayaat_hadith_branching_preview/_search?scroll=2m",{"size":2000,"_source":src,"query":q})
    while r["hits"]["hits"]:
        for h in r["hits"]["hits"]: yield h["_id"],h["_source"]
        r=post("_search/scroll",{"scroll":"2m","scroll_id":r["_scroll_id"]})
n=0; half=0; ids=set()
for i,d in each(["chain_people","chain_shape","chain_more","arabic"],{"exists":{"field":"chain_people"}}):
    for P,sh,tag in [(d["chain_people"],d.get("chain_shape"),"")]+[(m["people"],m.get("shape"),"more") for m in d.get("chain_more") or []]:
        if not sh or sh.get("unclear"): continue
        to=sh["to"]
        for g in sh.get("same") or []:
            if any(P[x].get("p") for x in g) and not all(P[x].get("p") for x in g): half+=1; print("HALF",i,[(P[x]["t"],P[x].get("p")) for x in g])
        def reach(x,seen):
            for y in to[x]:
                if y not in seen: seen.add(y); reach(y,seen)
            return seen
        for x,z in enumerate(to):
            bad=[(a,b) for a in z for b in z if a!=b and b in reach(a,set())]
            if bad: n+=1; ids.add(i); print("CUT",i,tag,x,P[x]["t"],"->",[(P[a]["t"],P[b]["t"]) for a,b in bad],"alt" if sh.get("alt") else "","\n     ",d["arabic"][:330].replace("\n"," "))
print("shortcuts",n,"in",len(ids),"| same man, linked once and not the other time",half)
