"""Takes back al-Tusi's route where the chain opens by pointing to an earlier one («وعنه عن», «وبهذا الإسناد عن»), or is
only said to be narrated from the man: release5c.jsonl -> release5d.jsonl."""
import json,re,sys,urllib.request as u,urllib.parse as q
from state_now import T
ES="http://localhost:9202/rewayaat_hadith_branching_preview/"
nz=lambda t:re.sub(r"\s+"," ",re.sub(r"[\d\-–()\[\]:.«»/*،,ـ]+"," ",re.sub("[ً-ْٰـ]","",t))).replace("ى","ي").replace("أ","ا").replace("إ","ا").strip()
def before(d): return nz(T[d["id"]]["arabic"][:d["chain_people"][0]["s"]])
def points_back(pre): return bool(re.search(r"(^| )عن$|عنه|الاسناد|باسناده|يعقوب",pre))
if __name__=="__main__":
    L=[json.loads(l) for l in open("release5c.jsonl")]; n=0; left=0; odd=[]
    for d in L:
        R=d["chain_supplied"] or []
        if not R or not R[0].get("list"): continue
        pre=before(d)
        if points_back(pre):
            d["chain_supplied"]=None; n+=1
            if "--load" in sys.argv: u.urlopen(u.Request(ES+"_update/"+q.quote(d["id"],safe=""),json.dumps({"script":{"source":"ctx._source.remove('chain_supplied')"}}).encode(),{"Content-Type":"application/json"}))
        else:
            left+=1
            if len(pre)>24: odd.append((d["id"],pre[-60:],d["chain_people"][0]["t"]))
    # Two of al-Saduq's open with a man who is no recorded step («خبر حريز عن», «في كتاب محمد بن أحمد ... عن»).
    by={d["id"]:d for d in L}; F=[k for k in L[0] if k!="id"]
    for i in ("Man-La-Yahduruh-al-Faqih-Volume-1-Saduq:1280","Man-La-Yahduruh-al-Faqih-Volume-1-Saduq:1543"):
        if i not in by:
            s=json.loads(u.urlopen(ES+"_doc/"+q.quote(i,safe="")).read())["_source"]; by[i]={"id":i,**{k:s.get(k) for k in F}}; L.append(by[i])
        by[i]["chain_supplied"]=None
        if "--load" in sys.argv: u.urlopen(u.Request(ES+"_update/"+q.quote(i,safe=""),json.dumps({"script":{"source":"ctx._source.remove('chain_supplied')"}}).encode(),{"Content-Type":"application/json"}))
    open("release5d.jsonl","w").writelines(json.dumps(d,ensure_ascii=False)+"\n" for d in L)
    print("withdrawn",n,"| still with a route",left,"| several routes",sum(1 for d in L if len([r for r in d["chain_supplied"] or [] if r.get("list") and r["at"]==0])>1))
    for o in odd: print("  ",o)
    from collections import Counter
    c=Counter(); ex={}
    for l in open("supplied.jsonl"):
        d=json.loads(l)
        if not d.get("chain_supplied"): continue
        r=T[d["id"]]; p=(d.get("chain_people") or r.get("chain_people") or [None])[0]
        if p is None: c["?"]+=1; continue
        k=nz(r["arabic"][:p["s"]]); k=k[-30:]; c[k]+=1; ex.setdefault(k,d["id"])
    print("al-Faqih:",[(v,k,ex[k]) for k,v in c.most_common() if re.search("عنه|الاسناد|باسناده",k)][:20]); print(c.most_common(14)); print("rest",[(k,ex[k]) for k,v in c.items() if v==1][:45])
