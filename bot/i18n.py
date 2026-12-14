NEARBY_LABEL = {"tr": "YAKIN ÇEVRE", "en": "NEARBY", "de": "UMGEBUNG", "ru": "РЯДОМ", "ar": "بالقرب من"}

CAT = {
    "WATER":      {"tr": "İçme suyu", "en": "Drinking water", "de": "Trinkwasser", "ru": "Питьевая вода", "ar": "مياه الشرب"},
    "TOILET":     {"tr": "Tuvalet/WC", "en": "Toilet", "de": "WC", "ru": "Туалет", "ar": "دورة مياه"},
    "WORSHIP":    {"tr": "İbadethane", "en": "Place of worship", "de": "Gebetsstätte", "ru": "Место богослужения", "ar": "دار عبادة"},
    "MARKET":     {"tr": "Market", "en": "Shop", "de": "Einkaufen", "ru": "Магазин", "ar": "متجر"},
    "FUEL":       {"tr": "Akaryakıt", "en": "Fuel", "de": "Tankstelle", "ru": "АЗС", "ar": "وقود"},
    "PHARMACY":   {"tr": "Eczane", "en": "Pharmacy", "de": "Apotheke", "ru": "Аптека", "ar": "صيدلية"},
    "HOSPITAL":   {"tr": "Hastane", "en": "Hospital", "de": "Krankenhaus", "ru": "Больница", "ar": "مستشفى"},
    "CLINIC":     {"tr": "Klinik", "en": "Clinic", "de": "Klinik", "ru": "Клиника", "ar": "عيادة"},
    "POLICE":     {"tr": "Polis/Jandarma", "en": "Police", "de": "Polizei", "ru": "Полиция", "ar": "شرطة"},
    "SETTLEMENT": {"tr": "Yerleşim", "en": "Settlement", "de": "Ort", "ru": "Населённый пункт", "ar": "منطقة سكنية"},
    "CENTER":     {"tr": "Kasaba/Şehir", "en": "Town/City", "de": "Stadt", "ru": "Город", "ar": "مدينة"},
    "PEAK":       {"tr": "Zirve/Tepe", "en": "Peak/Hill", "de": "Gipfel/Hügel", "ru": "Вершина", "ar": "قمة"},
    "SIGHT":      {"tr": "Görülecek yer", "en": "Sights", "de": "Sehenswürdigkeiten", "ru": "Достопримечательности", "ar": "معالم"},
    "BEACH":      {"tr": "Plaj", "en": "Beach", "de": "Strand", "ru": "Пляж", "ar": "شاطئ"},
}
CAT_ORDER = ["WATER", "TOILET", "WORSHIP", "MARKET", "FUEL", "PHARMACY", "HOSPITAL", "CLINIC",
             "POLICE", "SETTLEMENT", "CENTER", "BEACH", "PEAK", "SIGHT"]

SUB = {
    "mosque":    {"tr": "Cami", "en": "Mosque", "de": "Moschee", "ru": "Мечеть", "ar": "مسجد"},
    "church":    {"tr": "Kilise", "en": "Church", "de": "Kirche", "ru": "Церковь", "ar": "كنيسة"},
    "synagogue": {"tr": "Sinagog", "en": "Synagogue", "de": "Synagoge", "ru": "Синагога", "ar": "كنيس"},
    "temple":    {"tr": "Tapınak", "en": "Temple", "de": "Tempel", "ru": "Храм", "ar": "معبد"},
    "worship":   CAT["WORSHIP"],
    "fuel_wc":   {"tr": "Akaryakıt WC", "en": "Fuel station toilet", "de": "Tankstellen-WC", "ru": "Туалет АЗС", "ar": "دورة مياه محطة الوقود"},
    "spring":    {"tr": "Kaynak", "en": "Spring", "de": "Quelle", "ru": "Родник", "ar": "ينبوع"},
    "tap":       {"tr": "Su musluğu", "en": "Water tap", "de": "Wasserhahn", "ru": "Водопроводный кран", "ar": "صنبور"},
}

# Görülecek yer / tepe / plaj alt türleri: adı yoksa İngilizce tür adı yerine bunlar yazılır
SUB.update({
    "peak":     {"tr": "Zirve", "en": "Peak", "de": "Gipfel", "ru": "Вершина", "ar": "قمة"},
    "hill":     {"tr": "Tepe", "en": "Hill", "de": "Hügel", "ru": "Холм", "ar": "تل"},
    "beach":    {"tr": "Plaj", "en": "Beach", "de": "Strand", "ru": "Пляж", "ar": "شاطئ"},
    "viewpoint": {"tr": "Manzara noktası", "en": "Viewpoint", "de": "Aussichtspunkt", "ru": "Смотровая площадка", "ar": "نقطة مشاهدة"},
    "attraction": {"tr": "Turistik yer", "en": "Attraction", "de": "Sehenswürdigkeit", "ru": "Достопримечательность", "ar": "معلم سياحي"},
    "museum":   {"tr": "Müze", "en": "Museum", "de": "Museum", "ru": "Музей", "ar": "متحف"},
    "ruins":    {"tr": "Harabe", "en": "Ruins", "de": "Ruine", "ru": "Руины", "ar": "أطلال"},
    "castle":   {"tr": "Kale", "en": "Castle", "de": "Burg", "ru": "Замок", "ar": "قلعة"},
    "archaeological_site": {"tr": "Ören yeri", "en": "Archaeological site", "de": "Ausgrabungsstätte", "ru": "Археологический памятник", "ar": "موقع أثري"},
    "monument": {"tr": "Anıt", "en": "Monument", "de": "Denkmal", "ru": "Памятник", "ar": "نصب تذكاري"},
    "fort":     {"tr": "Hisar", "en": "Fort", "de": "Fort", "ru": "Форт", "ar": "حصن"},
    "tomb":     {"tr": "Mezar/Türbe", "en": "Tomb", "de": "Grabmal", "ru": "Гробница", "ar": "ضريح"},
    "monastery": {"tr": "Manastır", "en": "Monastery", "de": "Kloster", "ru": "Монастырь", "ar": "دير"},
    "citywalls": {"tr": "Şehir surları", "en": "City walls", "de": "Stadtmauer", "ru": "Городские стены", "ar": "أسوار المدينة"},
    "city_gate": {"tr": "Şehir kapısı", "en": "City gate", "de": "Stadttor", "ru": "Городские ворота", "ar": "بوابة المدينة"},
    "aqueduct": {"tr": "Su kemeri", "en": "Aqueduct", "de": "Aquädukt", "ru": "Акведук", "ar": "قناة مائية"},
    "ship":     {"tr": "Tarihi gemi", "en": "Historic ship", "de": "Historisches Schiff", "ru": "Исторический корабль", "ar": "سفينة تاريخية"},
})

# Ad yerine yazılmış tür sözcükleri (İngilizce vb.). Ad bunlardan biriyse yok sayılır, Türkçe etiket kullanılır.
EXTRA_GENERIC = {
    "workshop", "workshops", "toilet", "toilets", "public toilet", "public toilets", "wc", "restroom",
    "sight", "sights", "settlement", "settlements", "peak", "hill", "beach", "village", "hamlet", "town", "city",
    "water", "drinking water", "tap", "spring", "fountain", "shop", "store", "market", "fuel", "gas station",
    "pharmacy", "hospital", "clinic", "police", "mosque", "church", "temple", "viewpoint", "attraction",
    "museum", "ruins", "castle", "monument", "cami/mescit", "cami wc", "camii wc", "mosque toilet", "mosque_wc", "worship", "unnamed", "no name", "noname", "none", "null", "n/a",
}

DIRS = {
    "tr": ["Kuzey", "Kuzeydoğu", "Doğu", "Güneydoğu", "Güney", "Güneybatı", "Batı", "Kuzeybatı"],
    "en": ["North", "Northeast", "East", "Southeast", "South", "Southwest", "West", "Northwest"],
    "de": ["Nord", "Nordost", "Ost", "Südost", "Süd", "Südwest", "West", "Nordwest"],
    "ru": ["Север", "Северо-восток", "Восток", "Юго-восток", "Юг", "Юго-запад", "Запад", "Северо-запад"],
    "ar": ["شمال", "شمال شرق", "شرق", "جنوب شرق", "جنوب", "جنوب غرب", "غرب", "شمال غرب"],
}
WRAP = {"tr": "{} Kamp Alanı", "en": "{} Camping Area", "de": "Campingplatz {}",
        "ru": "Кемпинг {}", "ar": "منطقة تخييم {}"}

# details.nearbyFacilities (dosyadaki mevcut etiketlerle aynı biçim)
FACILITY = {
    "MARKET":   {"tr": "Market", "en": "Market/Grocery", "de": "Markt/Lebensmittel", "ru": "Магазин", "ar": "سوق/بقالة"},
    "FUEL":     {"tr": "Akaryakıt İstasyonu", "en": "Gas Station", "de": "Tankstelle", "ru": "Заправочная станция", "ar": "محطة وقود"},
    "PHARMACY": {"tr": "Eczane", "en": "Pharmacy", "de": "Apotheke", "ru": "Аптека", "ar": "صيدلية"},
    "WATER":    {"tr": "İçme Suyu Kaynağı", "en": "Water Source", "de": "Wasserquelle", "ru": "Источник воды", "ar": "مصدر مياه"},
    "HOSPITAL": {"tr": "Hastane", "en": "Hospital", "de": "Krankenhaus", "ru": "Больница", "ar": "مستشفى"},
    "POLICE":   {"tr": "Karakol", "en": "Police Station", "de": "Polizeiwache", "ru": "Полицейский участок", "ar": "مخفر شرطة"},
    "TOILET":   {"tr": "Tuvalet/WC", "en": "Toilet", "de": "WC", "ru": "Туалет", "ar": "دورة مياه"},
    "WORSHIP":  {"tr": "İbadethane", "en": "Place of Worship", "de": "Gebetsstätte", "ru": "Место богослужения", "ar": "دار عبادة"},
}


def fmt_dist(m, lang):
    if m < 1000:
        return f"{int(round(m))} " + {"ru": "м", "ar": "م"}.get(lang, "m")
    s = f"{m / 1000:.1f}"
    if lang in ("tr", "de", "ru"):
        s = s.replace(".", ",")
    return s + " " + {"ru": "км", "ar": "كم"}.get(lang, "km")


def pick(names, lang):
    """names: {'n': yerel ad, 'en': ...} -> dile uygun ad"""
    return names.get(lang) or names.get("n") or names.get("en") or next(iter(names.values()), "")


def _norm(s):
    """Türkçe harfleri bozmadan küçült: İ->i, I->ı; _ ve fazla boşluk temizlenir."""
    return " ".join(str(s).replace("İ", "i").replace("I", "ı").replace("_", " ").lower().split())


def _generic_set():
    g = set(EXTRA_GENERIC)
    for d in list(CAT.values()) + list(SUB.values()) + list(FACILITY.values()):
        g |= {_norm(v) for v in d.values()}
    g |= {_norm(k) for k in list(CAT) + list(SUB)}
    return g


GENERIC_LABELS = _generic_set()


def is_generic_label(name):
    return not name or _norm(name) in GENERIC_LABELS


def item_label(it, lang):
    """Öğenin gösterilecek adı. OSM adı yoksa ya da 'peak/toilet/settlement/sight/workshop' gibi bir tür
    sözcüğüyse seçilen dilde tür etiketi yazılır (asla ham İngilizce tür adı değil)."""
    cat = it["type"]
    sub = it.get("sub") or it.get("_s")
    nm = it.get("_nm")
    name = (pick(nm, lang) if isinstance(nm, dict) and nm else it.get("_n", it.get("name"))) or ""
    key = (sub + "_wc") if (cat == "TOILET" and sub == "fuel") else (sub if sub in SUB else None)
    fallback = (SUB[key] if key else CAT[cat])[lang]
    if cat == "TOILET" and key == "fuel_wc":
        return f"{fallback} – {name}" if name and not is_generic_label(name) else fallback
    return fallback if is_generic_label(name) else name


def type_label(it, lang="tr"):
    """Öğenin tür etiketi (Cami, İbadethane, Yerleşim, Görülecek yer, Zirve...). Ham İngilizce tür adı asla dönmez."""
    cat, sub = it.get("type"), it.get("sub") or it.get("_s")
    if cat == "TOILET" and sub == "fuel":
        return SUB["fuel_wc"][lang]
    if sub in SUB and not (cat == "TOILET" and sub == "mosque"):
        return SUB[sub][lang]
    return CAT.get(cat, CAT["SIGHT"])[lang]


def nearby_line(nb, lang):
    """Yakın çevre satırı: tüm öğeler mesafeye (yakından uzağa) göre sıralı; art arda aynı kategori birleştirilir."""
    if not nb:
        return ""
    parts, cur, buf = [], None, []
    for it in sorted(nb, key=lambda i: (i["km"], CAT_ORDER.index(i["type"]) if i["type"] in CAT_ORDER else 99)):
        if it["type"] != cur:
            if buf:
                parts.append(f"{CAT[cur][lang]}: " + ", ".join(buf))
            cur, buf = it["type"], []
        buf.append(f"{item_label(it, lang)} ({fmt_dist(it['km'] * 1000, lang)})")
    if buf:
        parts.append(f"{CAT[cur][lang]}: " + ", ".join(buf))
    return f"{NEARBY_LABEL[lang]}: " + ". ".join(parts) + "."
