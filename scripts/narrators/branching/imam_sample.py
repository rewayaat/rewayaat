import pickle,re,random,urllib.request as u
from concurrent.futures import ThreadPoolExecutor
D=pickle.load(open("live_k.pkl","rb")); I=lambda p:re.match(r"i\d\d$",p.get("p") or "")
B=sorted(i for i,s in D.items() if any(I(p) and p.get("k")!="imam" for p in s.get("chain_people") or [])); random.seed(9); S=random.sample(B,250)
def one(i):
    h=u.urlopen("http://localhost:8092/hadith/"+i,timeout=40).read().decode().split("Similar narrations")[0]
    return i,len(re.findall(r'rijal-(?:node|link)--man[^>]*href="/narrator/i\d\d|href="/narrator/i\d\d[^>]*rijal-(?:node|link)--man',h)),len(re.findall(r'rijal-(?:node|link)--imam',h))
with ThreadPoolExecutor(6) as ex: R=list(ex.map(one,S))
print(len(B),"affected; checked",len(R),"| still drawn as a narrator",[r for r in R if r[1]][:5],"| no Imam box",[r for r in R if not r[2]][:5])
