"""trees at phone width: boxes too narrow for their names, boxes over each other, the page itself wider than the screen"""
import asyncio,json,random,sys,urllib.request as u
from playwright.async_api import async_playwright
random.seed(3); I="http://localhost:9202/rewayaat_hadith_branching_preview/_search"
def q(b): return [h["_id"] for h in json.loads(u.urlopen(u.Request(I,json.dumps(b).encode(),{"Content-Type":"application/json"})).read())["hits"]["hits"]]
bef=[json.loads(l)["id"] for l in open("before.jsonl")]
rows=[json.loads(l) for l in open("release5d.jsonl")]; wide=lambda d:sum(len(t)>1 for t in (d.get("chain_shape") or {}).get("to",[]))+len(d.get("chain_supplied") or [])
tusi=sorted((d for d in rows if (d.get("chain_supplied") or [{}])[0].get("list")=="tusi"),key=wide,reverse=True); saduq=[d for d in rows if d["id"].startswith("Man-La") and d.get("chain_supplied")]
notes=[json.loads(l)["id"] for l in open("notes6.jsonl")]
S=["Al-Kafi-Volume-2-Kulayni:427","Al-Istibsar-Volume-1-Tusi:1241"]+random.sample(bef,22)+random.sample([i for i in notes if i not in set(bef)],14)+[d["id"] for d in tusi[:10]+random.sample(tusi,8)]+[d["id"] for d in random.sample(saduq,min(8,len(saduq)))]
JS="""()=>{const c=document.querySelector('.rijal'),t=c&&c.querySelector('.rijal-tree');if(!t)return null;
const n=[...t.querySelectorAll('.rijal-node')].filter(e=>e.offsetWidth);const r=n.map(e=>e.getBoundingClientRect());let over=0;
for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++)if(r[i].left<r[j].right-2&&r[j].left<r[i].right-2&&r[i].top<r[j].bottom-2&&r[j].top<r[i].bottom-2)over++;
const wrap=n.filter(e=>{const w=e.querySelector('.rijal-node__who');return w&&(w.scrollWidth>w.clientWidth+1||w.scrollHeight>w.clientHeight+2)}).length;
const out=n.filter(e=>{const f=e.closest('.rijal-supplied');if(!f)return 0;const a=e.getBoundingClientRect(),b=f.getBoundingClientRect();return a.left<b.left-1||a.right>b.right+1}).length;
return {out:out,page:document.documentElement.scrollWidth,n:n.length,min:Math.round(Math.min(...r.map(x=>x.width))),over,cut:wrap,scroll:t.scrollWidth-t.clientWidth}}"""
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome"); sem=asyncio.Semaphore(5); out=[]
        async def one(i,ar):
            async with sem:
                g=await b.new_page(viewport={"width":390,"height":844})
                try:
                    await g.goto("http://localhost:8092"+("/ar" if ar else "")+"/hadith/"+i,wait_until="domcontentloaded",timeout=15000); await g.locator('[data-hub-panel="rijal"]').first.click(timeout=4000); await g.wait_for_timeout(1100); out.append((i,ar,await g.evaluate(JS)))
                except Exception as e: out.append((i,ar,str(e)[:60]))
                await g.close()
        await asyncio.gather(*[one(i,k%4==3) for k,i in enumerate(S)]); await b.close()
        good=[o for o in out if isinstance(o[2],dict)]; print(len(S),"measured",len(good),"other",[o for o in out if not isinstance(o[2],dict)][:6])
        print("page wider",[o[0] for o in good if o[2]["page"]>391],"outside its frame",[(o[0],o[2]["out"]) for o in good if o[2]["out"]],"overlap",[o[0] for o in good if o[2]["over"]])
        for o in sorted(good,key=lambda o:(o[2]["min"],-o[2]["cut"]))[:20]: print(o)
asyncio.run(main())
