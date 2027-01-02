import json,urllib.request as u
ask=lambda url,b,k="application/json":json.load(u.urlopen(u.Request(url,b.encode(),{"Content-Type":k}),timeout=60))
P="http://localhost:9202/"; L="http://localhost:9301/"
def load(wf,live,prev):
    W={json.loads(l)["id"]:json.loads(l) for l in open(wf)}; ids=sorted(W); n=0
    for a in range(0,len(ids),200):
        D=ask((P+prev if wf=="glue_want.jsonl" else L+live)+"/_mget",json.dumps({"ids":ids[a:a+200]}))["docs"]; b=""
        for d in D:
            s=d["_source"]; s.update({k:v for k,v in W[d["_id"]].items() if k!="id" and v is not None}); b+=json.dumps({"index":{"_id":d["_id"]}})+"\n"+json.dumps(s,ensure_ascii=False)+"\n"; n+=1
        x=ask(P+prev+"/_bulk",b,"application/x-ndjson"); assert not x["errors"],[i for i in x["items"] if i["index"].get("error")][:1]
    u.urlopen(u.Request(P+prev+"/_refresh",method="POST")); print(prev,n)
load("imam_want.jsonl","rewayaat_hadith","rewayaat_hadith_branching_preview"); load("glue_want.jsonl","rewayaat_hadith","rewayaat_hadith_branching_preview"); load("glue_q_want.jsonl","rewayaat_quranic_insights","rewayaat_quranic_insights_demo")
