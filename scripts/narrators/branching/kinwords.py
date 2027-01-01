"""what the books say of a man and his relatives: kin.py pid…   |   -n "name" finds pages by the start of the line"""
import sys,json,re,urllib.request as u
from relatives import P,f,line,short
def g(i):
    h=json.load(u.urlopen(u.Request("http://localhost:9202/rewayaat_narrators_20261230b/_search",json.dumps({"size":1,"query":{"term":{"person_id":i}}}).encode(),{"Content-Type":"application/json"})))["hits"]["hits"]; return h[0]["_source"]
S=re.compile("[\u064b-\u0655\u0670\u0640]")
K=re.compile(r"(?<!\S)[ول]?(?:أبيه|أبوه|ابنه|جده|عمه|أخيه|أخوه|والد|ابنيه|أخويه|خاله|أخو|ابنا)(?!\S)")
def say(i,n=5,w=75):
    s=g(i); print("\n==",i,s.get("display_ar"),"chains",s.get("chain_count"),s.get("span_from"),s.get("span_to")); k=0
    for e in s.get("entries") or []:
        t=S.sub("",str(e.get("text_ar") or "")).replace("\n"," "); last=-200
        for m in K.finditer(t):
            if m.start()-last<w*1.5: continue
            last=m.start(); print("   ",e["book"],"…"+t[max(0,m.start()-w):m.end()+w]+"…"); k+=1
            if k>=n: return
if __name__=="__main__":
    a=sys.argv[1:]
    if a[0]=="-n":
        for n in a[1:]:
            q=[short(x) for x in line(n)]; words=f(n).split()
            o=[i for i,d in P.items() if (lambda b:len(b)>=len(q) and b[:len(q)]==q)([short(x) for x in line(d.get("display_ar"))]) or any(f(z)==f(n) for z in d.get("names_ar") or [])]
            print("##",n,len(o)," ; ".join(f"{i} {P[i]['display_ar'][:45]} ({P[i].get('chain_count')},{P[i].get('span_from')}-{P[i].get('span_to')})" for i in sorted(o,key=lambda i:-(P[i].get("chain_count") or 0))[:7]))
    else:
        for i in a: say(i)
