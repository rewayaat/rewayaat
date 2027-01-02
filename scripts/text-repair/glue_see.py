import asyncio,json,random
from playwright.async_api import async_playwright
W=[json.loads(l) for l in open("glue_want.jsonl")]; O={json.loads(l)["id"]:json.loads(l)["arabic"] for l in open("glue_was.jsonl")}; qs=[json.loads(l)["id"] for l in open("glue_q_want.jsonl")]
random.seed(6); X=[w["id"] for w in W if w["arabic"]!=O[w["id"]]]; S=qs[:5]+random.sample([i for i in X if "Uyun" in i],5)+random.sample([i for i in X if "Khisal" in i],4)+random.sample([i for i in X if "Uyun" not in i and "Khisal" not in i],5)
JS="()=>{const q=s=>[...document.querySelectorAll(s)].map(e=>e.textContent.replace(/\\s+/g,''));return {n:q('.chain-name').sort().join('|'),v:q('.verse-ref').sort().join('|'),c:q('.chain-name').length+'/'+q('.verse-ref').length}}"
bad=[];tot=[]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome"); sem=asyncio.Semaphore(3)
        async def one(i):
            async with sem:
                r=[]
                for h in("https://rewayaat.info","http://localhost:8092"):
                    g=await b.new_page(viewport={"width":1100,"height":900}); await g.goto(h+"/hadith/"+i,wait_until="domcontentloaded",timeout=20000); await g.wait_for_timeout(1800); r.append(await g.evaluate(JS))
                    if h[4]==":" and i==S[6]: await g.screenshot(path="shots/glue.png")
                    await g.close()
                tot.append(r[1]["c"]); 
                if r[0]["n"]!=r[1]["n"] or r[0]["v"]!=r[1]["v"]: bad.append((i,r[0]["c"],r[1]["c"]))
        await asyncio.gather(*[one(i) for i in S]); await b.close()
asyncio.run(main()); print(len(S),"pages, names/verses",tot,"| differ",bad)
