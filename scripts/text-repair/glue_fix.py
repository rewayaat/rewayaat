"""Puts the space back between Arabic words printed together, and moves every chain link and verse mark with it.
Only spaces are added. Writes glue_want.jsonl / glue_was.jsonl (hadith) and glue_q_want.jsonl / glue_q_was.jsonl (verse marks)"""
import json,pickle,re,sys,urllib.request as u
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
A,B=pickle.load(open("glue.pkl","rb")); T,_,_=pickle.load(open("/mnt/share/rewayaat-backup/tmp/verse_misses/vc.pkl","rb"))
KEEP={("أبي","هما"),("أبا","هما"),("أبا","لله"),("أبو","ابا"),("أبو","هما"),("أبو","ابنا"),("أبو","ذرية"),("أبو","حجج"),("بن","صفين"),("بن","سيئة"),("بن","بينا"),("بن","واله"),("علي","كما"),
 ("عن","انها"),("من","قطعة"),("من","قلبي"),("من","حرفا"),("من","قلبه"),("من","فردا"),("من","قلبك"),("من","قولا"),("جاء","هما"),("سمعت","هما"),("بن","جبرئيل"),("الله","ثان"),("عن","يقال"),("من","يقال")}
W={w:[len(v[0])] for w,v in {**A,**B}.items() if tuple(v) not in KEEP}
W["الشاهالفقيه"]=[5]; W["صلىاللهعليهوآله"]=[3,7,11]; W["الرضاعليهماالسلام"]=[5,11]; W["محمدعليهماالسلام"]=[4,10]; W["جعفرعليهماالسلام"]=[4,10]
MK="\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640"; MR=re.compile("["+MK+"]"); TOK=re.compile("[ء-ي"+MK+"]+")
def cuts(s):
    out=[]
    for m in TOK.finditer(s):
        k=W.get(MR.sub("",m[0]))
        if not k: continue
        n=0
        for j,ch in enumerate(m[0]):
            if not MR.match(ch):
                if n in k: out.append(m.start()+j)
                n+=1
    return out
def fix(s):
    for c in reversed(cuts(s)): s=s[:c]+" "+s[c:]
    return s
def ask(p,b): return json.load(u.urlopen(u.Request("http://localhost:9301/"+p,json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=60))
def main():
    ids=[i for i,d in T.items() if cuts(d["arabic"])]
    sup=[json.loads(l)["id"] for l in open("release_isnad.jsonl")]; ids=sorted(set(ids)|set(sup)); c=Counter(); books=Counter(); bad=[]
    F=("arabic","english","semantic_matn_source","chain_people","chain_links","chain_links_en","chain_shape","chain_more","chain_supplied")
    get=lambda idx,ids,f:[d for r in ThreadPoolExecutor(4).map(lambda a:ask(idx+"/_mget"+f,{"ids":ids[a:a+200]})["docs"],range(0,len(ids),200)) for d in r if d.get("found")]
    docs={d["_id"]:d["_source"] for d in get("rewayaat_hadith",ids,"?_source_includes="+",".join(F))}
    import os
    if "--after-imams" in sys.argv:          # on top of imam_fix.py, until that is in production
        for l in open("imam_want.jsonl"):
            r=json.loads(l); i=r.pop("id")
            if i in docs: docs[i].update({f:v for f,v in r.items() if f in F})
    moved=[]
    w1=open("glue_want.jsonl","w"); w0=open("glue_was.jsonl","w")
    for i,s in docs.items():
        a=s["arabic"]; C=cuts(a); n=json.loads(json.dumps(s)); n["arabic"]=fix(a)
        assert n["arabic"].replace(" ","")==a.replace(" ","") and not cuts(n["arabic"]), i
        def span(q):
            # a link's numbers can sit a few characters off the text; find where it really stands
            t=q["t"]; off=next((o for o in (0,1,-1,2,-2,3,-3) if a[q["s"]+o:q["e"]+o]==t),None)
            if off is None: bad.append((i,q["s"],t)); off=0
            s0,e0=q["s"]+off,q["e"]+off
            q["s"]+=sum(x<=s0 for x in C); q["e"]+=sum(x<e0 for x in C); q["t"]=n["arabic"][q["s"]+off:q["e"]+off]
            if off is not None and q["t"].replace(" ","")!=t.replace(" ",""): bad.append((i,"text",t,q["t"]))
        if C:
            P=n.get("chain_people") or []; old=[q["s"] for q in P]
            for q in P+(n.get("chain_links") or []): span(q)
            mp=dict(zip(old,[q["s"] for q in P])); sh=n.get("chain_shape")
            if sh and sh.get("at"): sh["at"]=[mp.get(x,x) for x in sh["at"]]; c["shapes moved"]+=1
            for m in n.get("chain_more") or []:
                o=[q["s"] for q in m["people"]]
                for q in m["people"]: span(q)
                x=dict(zip(o,[q["s"] for q in m["people"]])); 
                if m.get("shape") and m["shape"].get("at"): m["shape"]["at"]=[x.get(y,y) for y in m["shape"]["at"]]
            if n.get("semantic_matn_source"): n["semantic_matn_source"]=fix(n["semantic_matn_source"])
            c["spaces"]+=len(C); c["texts"]+=1; books[re.sub(r"(-Volume.*)?:.*","",i)]+=1; moved.append(i)
        for r in n.get("chain_supplied") or []:
            for q in r.get("people") or []:
                if cuts(q["t"]): q["t"]=fix(q["t"]); c["names in borrowed steps"]+=1
        if n!=s: w0.write(json.dumps({"id":i,**s},ensure_ascii=False)+"\n"); w1.write(json.dumps({"id":i,**n},ensure_ascii=False)+"\n"); c["hadith written"]+=1
    w0.close(); w1.close()
    q1=open("glue_q_want.jsonl","w"); q0=open("glue_q_was.jsonl","w")
    for d in get("rewayaat_quranic_insights",moved,""):
        i=d["_id"]; s=d["_source"]; n=json.loads(json.dumps(s))
        # the page finds a verse by its words (verse-links.js), not by its numbers, which earlier text repairs left behind
        for q in n.get("quotes") or []:
            if q.get("field")=="arabic" and cuts(q.get("text") or ""): q["text"]=fix(q["text"]); c["verse marks reworded"]+=1
        if n!=s: q0.write(json.dumps({"id":i,**s},ensure_ascii=False)+"\n"); q1.write(json.dumps({"id":i,**n},ensure_ascii=False)+"\n"); c["mark records"]+=1
    print(dict(c)); print(books.most_common()); print("to look at",len(bad),bad[:8])
if __name__=="__main__": main()
