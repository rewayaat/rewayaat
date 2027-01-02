"""ʿUyūn 2:4: the first man of its second route, whom the cutter missed. Adds him to live_all.pkl and writes uyun4_*.json"""
import json,pickle,re,urllib.request as u
I="Uyun-akhbar-al-Rida-Volume-2-Saduq:4"; N="chain_people,chain_links,chain_links_en,chain_shape,chain_more,chain_supplied,notes,notes_ar,arabic,english"
s=json.load(u.urlopen("http://localhost:9301/rewayaat_hadith/_doc/"+I+"?_source_includes="+N,timeout=60))["_source"]
assert len(s["chain_people"])==20
a=s["arabic"]; b=a.index("أَبُو مَنْصُورٍ أَحْمَدُ"); e=a.index("،",b); t=a[b:e]; E="Abu Mansoor Ahmad ibn Ibrahim ibn Bakr al-Khori"; eb=s["english"].index(E); G="ahmad-ibn-ibraheem-ibn-bakr"; print(t)
n=json.loads(json.dumps(s)); K=5; up=lambda x:x+(x>=K)
n["chain_people"].insert(K,{"p":"n004032","s":b,"t":t,"e":e,"g":G,"k":"name","o":"one"})
h=n["chain_shape"]; h["at"].insert(K,b); h["to"]=[[up(x) for x in z] for z in h["to"]]; h["to"].insert(K,[K+1]); h["same"]=[[up(x) for x in z] for z in h["same"]]
n["chain_links"]=sorted(n["chain_links"]+[{"p":"n004032","s":b,"t":t,"e":e,"g":G}],key=lambda x:x["s"])
n["chain_links_en"]=sorted((n.get("chain_links_en") or [])+[{"p":"n004032","s":eb,"t":E,"e":eb+len(E),"g":G}],key=lambda x:x["s"])
assert h["at"]==[q["s"] for q in n["chain_people"]] and len(h["to"])==21; print(h["to"],h["same"])
L=pickle.load(open("live_all.pkl","rb")); L[I]={**L[I],"chain_people":n["chain_people"],"chain_shape":h}; pickle.dump(L,open("live_all.pkl","wb"))
n.pop("arabic"); n.pop("english"); json.dump({"id":I,**s},open("uyun4_was.json","w"),ensure_ascii=False); json.dump({"id":I,**n},open("uyun4_want.json","w"),ensure_ascii=False)
