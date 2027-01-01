"""al-Tusi's mashyakha, as quoted in the two editions of Wasa'il: where their words differ"""
import re,difflib
from relatives import f
D="/mnt/share/rewayaat-backup/mashyakha/"
def text(n,a,b):
    t=open(D+n).read(); t=re.sub(r"---\s*\n+# ?\(1\).*?(?=--- PageV|PageV)","",t,flags=re.S) if n=="tusi_albayt.txt" else t
    i=re.search(a,t).start(); j=t.index(b,i); return t[i:j]
if __name__=="__main__":
    A=text("tusi_albayt.txt",r"فما ذكرناه في هذا الكتاب","ثم قال الشيخ"); 
    t=open(D+"tusi_rabbani.txt").read(); print(t[:200].replace("\n"," ")); m=re.search(r"ف?ما ذكرناه? في هذا الكتاب|فما ذكرن?",t); B=t[m.start():]
    clean=lambda s:[w for w in re.sub(r"[^\w ]"," ",f(re.sub(r"PageV\d+P\d+|\[ \d+ \]|\(\d+\)|#|---","",s))).split() if not w.isdigit()]
    a,b=clean(A),clean(B); s=difflib.SequenceMatcher(None,a,b,autojunk=False); print(len(a),len(b),round(s.ratio(),3))
    for o,i,j,k,l in s.get_opcodes():
        if o!="equal": print(o,"|"," ".join(a[max(0,i-3):i]),"[",  " ".join(a[i:j])[:160],"] -> [", " ".join(b[k:l])[:160],"]")
