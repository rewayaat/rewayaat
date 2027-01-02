"""how far each route button moves on screen when it is tapped"""
import asyncio,sys
from playwright.async_api import async_playwright
H=sys.argv[1]; I=["Al-Istibsar-Volume-4-Tusi:980","Al-Istibsar-Volume-4-Tusi:1024","Al-Istibsar-Volume-4-Tusi:135","Tahdhib-al-Ahkam-Volume-1-Tusi:1130"]
FR="""()=>{const f=[...document.querySelectorAll('.rijal-supplied')].filter(e=>e.offsetWidth).map(e=>[e,e.getBoundingClientRect()]);let n=0;for(let i=0;i<f.length;i++)for(let j=i+1;j<f.length;j++){const [a,p]=f[i],[b,q]=f[j];if(!a.contains(b)&&!b.contains(a)&&p.left<q.right-2&&q.left<p.right-2&&p.top<q.bottom-2&&q.top<p.bottom-2)n++}
const b=[...document.querySelectorAll('.rijal-tree .rijal-node')].filter(e=>e.offsetWidth).map(e=>e.getBoundingClientRect());for(let i=0;i<b.length;i++)for(let j=i+1;j<b.length;j++){const p=b[i],q=b[j];if(p.left<q.right-2&&q.left<p.right-2&&p.top<q.bottom-2&&q.top<p.bottom-2)n++}return n}"""
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        async def one(i,w,pre):
            c=await b.new_context(viewport={"width":w,"height":850},has_touch=w<700,is_mobile=w<700); g=await c.new_page(); laps=[]; errs=[]; g.on("pageerror",lambda e:errs.append(str(e)))
            await g.goto(H+pre+"/hadith/"+i,wait_until="domcontentloaded",timeout=40000); await g.locator('[data-hub-panel="rijal"]').first.click(); await g.wait_for_timeout(2500)
            n=await g.locator("[data-route-pick]").count(); out=[]
            for k in list(range(n))[:8]:
                e=g.locator("[data-route-pick]").nth(k)
                if not await e.is_visible(): continue
                await e.evaluate("x=>x.scrollIntoView({block:\"center\",inline:\"center\"})"); await g.wait_for_timeout(250); x=await e.bounding_box(); await e.evaluate("x=>x.click()"); await g.wait_for_timeout(600); y=await e.bounding_box(); laps.append(await g.evaluate(FR)); out.append((round(y["x"]-x["x"]),round(y["y"]-x["y"])))
            print(i[-22:],w,pre or "/en","moved (sideways, down):",[o for o in out if any(o)] or 'none',"overlaps",sum(laps),errs); await c.close()
        await asyncio.gather(*[one(i,w,pre) for i in I for w,pre in((390,""),(1300,""))],one(I[0],390,"/ar")); await b.close()
asyncio.run(main())
