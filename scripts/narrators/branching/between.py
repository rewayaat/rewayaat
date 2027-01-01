"""men printed between two steps («A عن X عن B») that no step holds. cut(gap) gives [(start,end,words)] in the unvowelled gap."""
import re
T_=r"(?:و?عن(?:أبيه)?|و?حدثني|و?حدثنا|و?حدثه|و?أخبرني|و?أخبرنا|و?اخبرني|و?اخبرنا|أنبأنا|أنبأني|و?روى|و?سمعت|سمع|و?ذكر|ثنا|نا)"
TOK=re.compile(r"(?<!\S)"+T_+r"(?!\S)")
HON=re.compile(r"\((?:ع|ص|عليه|عليهم|عليهما|صلى|صلوات|رحمه|رضي|عليها)[^)]*\)|(?:رضي|رضى) الله (?:تعالى )?عن(?:ه|هما|هم|ها)|رحم(?:ه|هما|هم|ة) الله(?: عليه)?|علي(?:ه|هم|هما|ها) ?السلام|صلوات الله علي(?:ه|هم|هما)|صلى الله عليه و ?[آا]له(?: وسلم)?|أيده الله تعالى|قدس سره|أيده الله|(?<!\S)ع(?!\S)")
STOP=re.compile(r"(?<!\S)(?:قالا|قالوا|قال:?|من كتابه|سنة|في (?!الحديث)|ببغداد|بالكوفة|بالبصرة|وكان|وهو|و هو|و كان|أنه|أن|جميعا|كلاهما|قراءة|إملاء|إجازة|مناولة|لفظا|كتابة|بمدينة|بقم|بالري|بنيسابور|فقال|يقول|وقال|أراه|أيضا|حدثهم|أملى|يرفعه|رفعه|رفعوه|بإسناده|بإسناد|باسناد|باسناده|عمن|رفعا|كتابا|صاحب|نزيل)(?!\S)")
def cut(g):
    """g: unvowelled gap, its letters one for one with places; pieces standing after one word of transmission and before another"""
    h=HON.sub(lambda m:" "*len(m.group()),g); M=list(TOK.finditer(h)); R=[]
    for a,z in zip(M,M[1:]):
        s,e=a.end(),z.start(); t=h[s:e]; m=STOP.search(t)
        if m: t=t[:m.start()]; 
        k=re.match(r"[\s:،,.\-–؛\"«»]*(.*?)[\s:،,.\-–؛\"«»(\[]*$",t,re.S)
        w=k.group(1)
        if w and re.search("[ء-ي]{2}",w): R.append((s+k.start(1),s+k.end(1)," ".join(w.split())))
    return R
