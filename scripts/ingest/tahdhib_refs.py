"""Bab Ul Qaim's cross-reference lines ("Al-Kafi, Vol.4 p.267"), parsed and named in Arabic.

The printed spellings vary ("Wasa’il Al-Shi’ah", "Wasail Al- Shia, V.1"), so a title is
reduced to bare lowercase letters before it is looked up.
"""
import re

AR = {
    "tahdibalahkam": "تهذيب الأحكام", "tahdhibalahkam": "تهذيب الأحكام",
    "alwafi": "الوافي", "wasailalshiah": "وسائل الشيعة", "wasailalshia": "وسائل الشيعة",
    "alistibsar": "الاستبصار", "alibtisar": "الاستبصار", "alkafi": "الكافي",
    "biharalanwar": "بحار الأنوار", "manlayahduruhualfaqih": "من لا يحضره الفقيه",
    "manlayahduruhalfaqih": "من لا يحضره الفقيه", "tafsiralburhan": "تفسير البرهان",
    "tafsirnuralthaqalayn": "تفسير نور الثقلين", "awalialaali": "عوالي اللآلي",
    "tafsirkanzaldaqaiq": "تفسير كنز الدقائق", "kanzaldaqaiq": "تفسير كنز الدقائق", "awaliallaali": "عوالي اللآلي",
    "nuzhatalnazir": "نزهة الناظر", "almanaqib": "المناقب", "fiqhalquran": "فقه القرآن",
    "fadailalashhuralthalathah": "فضائل الأشهر الثلاثة", "albaladalamin": "البلد الأمين", "jamialakhbar": "جامع الأخبار", "mustadrakalwasail": "مستدرك الوسائل",
    "alfusulalmuhimmah": "الفصول المهمة", "awalimaluloom": "عوالم العلوم", "awalimalulum": "عوالم العلوم",
    "ilalalsharai": "علل الشرائع", "almuqniah": "المقنعة", "masailaliibnjafar": "مسائل علي بن جعفر",
    "thawabalamalwaiqabalamal": "ثواب الأعمال وعقاب الأعمال", "iqbalalamal": "إقبال الأعمال",
    "qurbalisnad": "قرب الإسناد", "tafsiralsafi": "تفسير الصافي", "makarimalakhlaq": "مكارم الأخلاق",
    "almuhasin": "المحاسن", "almahasin": "المحاسن", "misbahalmutahajid": "مصباح المتهجد",
    "misbahalmutahajjid": "مصباح المتهجد", "rawdatalwaizin": "روضة الواعظين", "alsarair": "السرائر",
    "tafsiralayyashi": "تفسير العياشي", "sulwatalhazin": "سلوة الحزين", "miftahalfalah": "مفتاح الفلاح",
    "alkhisal": "الخصال", "alamalililsaduq": "الأمالي للصدوق", "falahalsail": "فلاح السائل",
    "jamalalusbu": "جمال الأسبوع", "maanialakhbar": "معاني الأخبار", "jawabatahlalmawsil": "جوابات أهل الموصل",
    "almisbahlilkafami": "المصباح للكفعمي", "daaimalislam": "دعائم الإسلام", "alashathiyat": "الأشعثيات",
    "aljafariyat": "الجعفريات", "uyunakhbaralrida": "عيون أخبار الرضا", "kamilalziyarat": "كامل الزيارات",
    "alamalililtusi": "الأمالي للطوسي", "alamalililmufid": "الأمالي للمفيد", "fiqhalrida": "فقه الرضا",
    "almuqnialilsaduq": "المقنع للصدوق", "alhidayah": "الهداية", "dawatalrawandi": "دعوات الراوندي",
    "mishkatalanwar": "مشكاة الأنوار", "tuhafaluqul": "تحف العقول", "almahasinlilbarqi": "المحاسن",
}


def key(title):
    return re.sub(r"[^a-z]", "", title.lower())


def parse(ref):
    """(title, volume, page) from "Al-Kafi, Vol.4 p.267" / "Wasail Al-Shia, V.1 p.2"."""
    # The PDF splits some numbers ("Vol.8 5" is volume 85); a lone digit after a volume digit joins it.
    ref = re.sub(r"([Vv](?:ol)?\.?\s*\d)\s(\d)\b", r"\1\2", ref)
    m = re.match(r"^\s*(.+?)(?:,?\s*[Vv](?:ol)?\.?\s*(\d+))?(?:,?\s*p\.?\s*([\d\-–]+))?\s*$", ref)
    if not m:
        return ref.strip(), None, None
    return m.group(1).strip(" ,"), m.group(2), m.group(3)


INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def arabic(ref):
    title, vol, page = parse(ref)
    name = AR.get(key(title))
    if not name:
        return None
    out = name + (f"، ج{vol}" if vol else "") + (f"، ص{page}" if page else "")
    return out.translate(INDIC)


def is_tahdhib(ref):
    return AR.get(key(parse(ref)[0])) == "تهذيب الأحكام"
