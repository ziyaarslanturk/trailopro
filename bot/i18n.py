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
    "mosque":    {"tr": "Cami/Mescit", "en": "Mosque", "de": "Moschee", "ru": "Мечеть", "ar": "مسجد"},
    "church":    {"tr": "Kilise", "en": "Church", "de": "Kirche", "ru": "Церковь", "ar": "كنيسة"},
    "synagogue": {"tr": "Sinagog", "en": "Synagogue", "de": "Synagoge", "ru": "Синагога", "ar": "كنيس"},
    "temple":    {"tr": "Tapınak", "en": "Temple", "de": "Tempel", "ru": "Храм", "ar": "معبد"},
    "worship":   CAT["WORSHIP"],
    "mosque_wc": {"tr": "Cami WC", "en": "Mosque toilet", "de": "Moschee-WC", "ru": "Туалет мечети", "ar": "دورة مياه المسجد"},
    "fuel_wc":   {"tr": "Akaryakıt WC", "en": "Fuel station toilet", "de": "Tankstellen-WC", "ru": "Туалет АЗС", "ar": "دورة مياه محطة الوقود"},
    "spring":    {"tr": "Kaynak", "en": "Spring", "de": "Quelle", "ru": "Родник", "ar": "ينبوع"},
    "tap":       {"tr": "Su musluğu", "en": "Water tap", "de": "Wasserhahn", "ru": "Водопроводный кран", "ar": "صنبور"},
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


def item_label(it, lang):
    cat, sub, name = it["type"], it.get("sub"), it.get("_n", it.get("name")) or ""
    key = (sub + "_wc") if (cat == "TOILET" and sub in ("mosque", "fuel")) else (sub if sub in SUB else None)
    fallback = (SUB[key] if key else CAT[cat])[lang]
    if cat == "TOILET" and key in ("mosque_wc", "fuel_wc"):
        return f"{fallback} – {name}" if name else fallback
    generic = {v.lower() for v in CAT[cat].values()} | {v.lower() for k in SUB for v in SUB[k].values()}
    return name if name and name.lower() not in generic else fallback


def nearby_line(nb, lang):
    if not nb:
        return ""
    by = {}
    for it in nb:
        by.setdefault(it["type"], []).append(it)
    parts = []
    for c in CAT_ORDER:
        if c in by:
            body = ", ".join(f"{item_label(i, lang)} ({fmt_dist(i['km'] * 1000, lang)})" for i in by[c])
            parts.append(f"{CAT[c][lang]}: {body}")
    return f"{NEARBY_LABEL[lang]}: " + ". ".join(parts) + "."
