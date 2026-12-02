import glob
import json
import math
import os
import urllib.request
from datetime import datetime
import osmium
from scipy.spatial import cKDTree

DATA_DIR = "data"
ILERLEME_FILE = os.path.join(DATA_DIR, "nearby_ilerleme.json")

TYPES_MAP = {
    'WATER': 'İçme Suyu',
    'MARKET': 'Market',
    'PHARMACY': 'Eczane',
    'CLINIC': 'Sağlık Ocağı/Klinik',
    'HOSPITAL': 'Hastane',
    'POLICE': 'Polis/Jandarma',
    'FUEL': 'Akaryakıt',
    'ROAD': 'Anayol',
    'CENTER': 'İlçe/Şehir Merkezi',
    'TOILET': 'Tuvalet/Duş Tesisi',
}

RADII = {
    'WATER': 10,
    'MARKET': 10,
    'PHARMACY': 10,
    'CLINIC': 10,
    'FUEL': 10,
    'TOILET': 10,
    'HOSPITAL': 30,
    'POLICE': 30,
    'CENTER': 30,
    'ROAD': 15,
}

GEOFABRIK_URLS = {
    'AD': 'https://download.geofabrik.de/europe/andorra-latest.osm.pbf',
    'AE': 'https://download.geofabrik.de/asia/gcc-states-latest.osm.pbf',
    'AF': 'https://download.geofabrik.de/asia/afghanistan-latest.osm.pbf',
    'AL': 'https://download.geofabrik.de/europe/albania-latest.osm.pbf',
    'AM': 'https://download.geofabrik.de/asia/armenia-latest.osm.pbf',
    'AR': 'https://download.geofabrik.de/south-america/argentina-latest.osm.pbf',
    'AT': 'https://download.geofabrik.de/europe/austria-latest.osm.pbf',
    'AU': (
        'https://download.geofabrik.de/australia-oceania/australia-latest.osm.pbf'
    ),
    'AZ': 'https://download.geofabrik.de/asia/azerbaijan-latest.osm.pbf',
    'BA': (
        'https://download.geofabrik.de/europe/bosnia-herzegovina-latest.osm.pbf'
    ),
    'BD': 'https://download.geofabrik.de/asia/bangladesh-latest.osm.pbf',
    'BE': 'https://download.geofabrik.de/europe/belgium-latest.osm.pbf',
    'BG': 'https://download.geofabrik.de/europe/bulgaria-latest.osm.pbf',
    'BR': 'https://download.geofabrik.de/south-america/brazil-latest.osm.pbf',
    'BY': 'https://download.geofabrik.de/europe/belarus-latest.osm.pbf',
    'CA': 'https://download.geofabrik.de/north-america/canada-latest.osm.pbf',
    'CH': 'https://download.geofabrik.de/europe/switzerland-latest.osm.pbf',
    'CL': 'https://download.geofabrik.de/south-america/chile-latest.osm.pbf',
    'CN': 'https://download.geofabrik.de/asia/china-latest.osm.pbf',
    'CO': 'https://download.geofabrik.de/south-america/colombia-latest.osm.pbf',
    'CY': 'https://download.geofabrik.de/europe/cyprus-latest.osm.pbf',
    'CZ': 'https://download.geofabrik.de/europe/czech-republic-latest.osm.pbf',
    'DE': 'https://download.geofabrik.de/europe/germany-latest.osm.pbf',
    'DK': 'https://download.geofabrik.de/europe/denmark-latest.osm.pbf',
    'EE': 'https://download.geofabrik.de/europe/estonia-latest.osm.pbf',
    'EG': 'https://download.geofabrik.de/africa/egypt-latest.osm.pbf',
    'ES': 'https://download.geofabrik.de/europe/spain-latest.osm.pbf',
    'FI': 'https://download.geofabrik.de/europe/finland-latest.osm.pbf',
    'FR': 'https://download.geofabrik.de/europe/france-latest.osm.pbf',
    'GB': (
        'https://download.geofabrik.de/europe/great-britain-latest.osm.pbf'
    ),
    'GE': 'https://download.geofabrik.de/asia/georgia-latest.osm.pbf',
    'GR': 'https://download.geofabrik.de/europe/greece-latest.osm.pbf',
    'HR': 'https://download.geofabrik.de/europe/croatia-latest.osm.pbf',
    'HU': 'https://download.geofabrik.de/europe/hungary-latest.osm.pbf',
    'ID': 'https://download.geofabrik.de/asia/indonesia-latest.osm.pbf',
    'IE': (
        'https://download.geofabrik.de/europe/ireland-and-northern-ireland-latest.osm.pbf'
    ),
    'IL': (
        'https://download.geofabrik.de/asia/israel-and-palestine-latest.osm.pbf'
    ),
    'IN': 'https://download.geofabrik.de/asia/india-latest.osm.pbf',
    'IQ': 'https://download.geofabrik.de/asia/iraq-latest.osm.pbf',
    'IR': 'https://download.geofabrik.de/asia/iran-latest.osm.pbf',
    'IS': 'https://download.geofabrik.de/europe/iceland-latest.osm.pbf',
    'IT': 'https://download.geofabrik.de/europe/italy-latest.osm.pbf',
    'JO': 'https://download.geofabrik.de/asia/jordan-latest.osm.pbf',
    'JP': 'https://download.geofabrik.de/asia/japan-latest.osm.pbf',
    'KG': 'https://download.geofabrik.de/asia/kyrgyzstan-latest.osm.pbf',
    'KR': 'https://download.geofabrik.de/asia/south-korea-latest.osm.pbf',
    'KZ': 'https://download.geofabrik.de/asia/kazakhstan-latest.osm.pbf',
    'LB': 'https://download.geofabrik.de/asia/lebanon-latest.osm.pbf',
    'LI': 'https://download.geofabrik.de/europe/liechtenstein-latest.osm.pbf',
    'LT': 'https://download.geofabrik.de/europe/lithuania-latest.osm.pbf',
    'LU': 'https://download.geofabrik.de/europe/luxembourg-latest.osm.pbf',
    'LV': 'https://download.geofabrik.de/europe/latvia-latest.osm.pbf',
    'MA': 'https://download.geofabrik.de/africa/morocco-latest.osm.pbf',
    'MC': 'https://download.geofabrik.de/europe/monaco-latest.osm.pbf',
    'MD': 'https://download.geofabrik.de/europe/moldova-latest.osm.pbf',
    'ME': 'https://download.geofabrik.de/europe/montenegro-latest.osm.pbf',
    'MK': 'https://download.geofabrik.de/europe/macedonia-latest.osm.pbf',
    'MT': 'https://download.geofabrik.de/europe/malta-latest.osm.pbf',
    'MX': 'https://download.geofabrik.de/north-america/mexico-latest.osm.pbf',
    'MY': (
        'https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf'
    ),
    'NL': 'https://download.geofabrik.de/europe/netherlands-latest.osm.pbf',
    'NO': 'https://download.geofabrik.de/europe/norway-latest.osm.pbf',
    'NZ': (
        'https://download.geofabrik.de/australia-oceania/new-zealand-latest.osm.pbf'
    ),
    'PE': 'https://download.geofabrik.de/south-america/peru-latest.osm.pbf',
    'PH': 'https://download.geofabrik.de/asia/philippines-latest.osm.pbf',
    'PK': 'https://download.geofabrik.de/asia/pakistan-latest.osm.pbf',
    'PL': 'https://download.geofabrik.de/europe/poland-latest.osm.pbf',
    'PT': 'https://download.geofabrik.de/europe/portugal-latest.osm.pbf',
    'RO': 'https://download.geofabrik.de/europe/romania-latest.osm.pbf',
    'RS': 'https://download.geofabrik.de/europe/serbia-latest.osm.pbf',
    'RU': 'https://download.geofabrik.de/russia-latest.osm.pbf',
    'SA': 'https://download.geofabrik.de/asia/gcc-states-latest.osm.pbf',
    'SE': 'https://download.geofabrik.de/europe/sweden-latest.osm.pbf',
    'SG': (
        'https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf'
    ),
    'SI': 'https://download.geofabrik.de/europe/slovenia-latest.osm.pbf',
    'SK': 'https://download.geofabrik.de/europe/slovakia-latest.osm.pbf',
    'SY': 'https://download.geofabrik.de/asia/syria-latest.osm.pbf',
    'TH': 'https://download.geofabrik.de/asia/thailand-latest.osm.pbf',
    'TJ': 'https://download.geofabrik.de/asia/tajikistan-latest.osm.pbf',
    'TM': 'https://download.geofabrik.de/asia/turkmenistan-latest.osm.pbf',
    'TN': 'https://download.geofabrik.de/africa/tunisia-latest.osm.pbf',
    'TR': 'https://download.geofabrik.de/europe/turkey-latest.osm.pbf',
    'UA': 'https://download.geofabrik.de/europe/ukraine-latest.osm.pbf',
    'US': 'https://download.geofabrik.de/north-america/us-latest.osm.pbf',
    'UZ': 'https://download.geofabrik.de/asia/uzbekistan-latest.osm.pbf',
    'VN': 'https://download.geofabrik.de/asia/vietnam-latest.osm.pbf',
    'XK': 'https://download.geofabrik.de/europe/kosovo-latest.osm.pbf',
    'ZA': 'https://download.geofabrik.de/africa/south-africa-latest.osm.pbf',
}


def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


class POIHandler(osmium.SimpleHandler):

    def __init__(self):
        super(POIHandler, self).__init__()
        self.pois = []

    def process_element(self, tags, lat, lon):
        if not tags or lat is None or lon is None:
            return
        t = None
        if (
            tags.get('amenity') == 'drinking_water'
            or tags.get('natural') == 'spring'
        ):
            t = 'WATER'
        elif tags.get('shop') in ['supermarket', 'convenience']:
            t = 'MARKET'
        elif tags.get('amenity') == 'pharmacy':
            t = 'PHARMACY'
        elif tags.get('amenity') in ['clinic', 'doctors']:
            t = 'CLINIC'
        elif tags.get('amenity') == 'hospital':
            t = 'HOSPITAL'
        elif tags.get('amenity') == 'police':
            t = 'POLICE'
        elif tags.get('amenity') == 'fuel':
            t = 'FUEL'
        elif tags.get('amenity') in ['toilets', 'shower']:
            t = 'TOILET'
        elif tags.get('highway') in ['trunk', 'primary']:
            t = 'ROAD'
        elif tags.get('place') in ['city', 'town']:
            t = 'CENTER'
        if not t:
            return

        name = tags.get('name', tags.get('name:tr', tags.get('name:en', '')))
        if not name or name.lower() in [
            'bed',
            'drinking_water',
            'market',
            'toilet',
            'spring',
            'yes',
        ]:
            name = TYPES_MAP[t]

        self.pois.append({'type': t, 'name': name, 'lat': lat, 'lng': lon})

    def node(self, n):
        if (
            'amenity' in n.tags
            or 'natural' in n.tags
            or 'shop' in n.tags
            or 'place' in n.tags
        ):
            self.process_element(n.tags, n.location.lat, n.location.lon)


def process_country(country_code, file_path):
    print(f'[{country_code}] İşleniyor...', flush=True)
    with open(file_path, 'r', encoding='utf-8') as f:
        records = json.load(f)

    pbf_url = GEOFABRIK_URLS.get(country_code)
    if not pbf_url:
        print(f'[{country_code}] PBF linki yok, atlanıyor.', flush=True)
        return None

    pbf_file = f'{country_code}.osm.pbf'
    if not os.path.exists(pbf_file):
        print(f'[{country_code}] PBF indiriliyor...', flush=True)
        urllib.request.urlretrieve(pbf_url, pbf_file)

    print(f'[{country_code}] PBF ayrıştırılıyor...', flush=True)
    handler = POIHandler()
    handler.apply_file(pbf_file)
    pois = handler.pois

    pois_by_type = {}
    for p in pois:
        if p['type'] not in pois_by_type:
            pois_by_type[p['type']] = {'coords': [], 'data': []}
        pois_by_type[p['type']]['coords'].append([p['lat'], p['lng']])
        pois_by_type[p['type']]['data'].append(p)

    trees = {}
    for t, v in pois_by_type.items():
        trees[t] = cKDTree(v['coords'])

    types_added = {}
    for r in records:
        if len(r.get('nearby', [])) > 0:
            continue
        r_lat, r_lon = r.get('latitude'), r.get('longitude')
        if r_lat is None or r_lon is None:
            continue

        best_pois = {}
        for p_type, tree in trees.items():
            deg_radius = RADII[p_type] / 111.0
            dist, idx = tree.query(
                [r_lat, r_lon], k=1, distance_upper_bound=deg_radius
            )
            if idx < len(pois_by_type[p_type]['data']):
                p = pois_by_type[p_type]['data'][idx]
                real_km = haversine(r_lat, r_lon, p['lat'], p['lng'])
                if real_km <= RADII[p_type]:
                    best_pois[p_type] = {
                        'type': p['type'],
                        'name': p['name'],
                        'lat': round(p['lat'], 6),
                        'lng': round(p['lng'], 6),
                        'km': round(real_km, 2),
                    }
        nearby_list = list(best_pois.values())
        nearby_list.sort(key=lambda x: x['km'])
        r['nearby'] = nearby_list[:10]
        for p in r['nearby']:
            types_added[p['type']] = types_added.get(p['type'], 0) + 1

    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    empty_count = sum(1 for r in records if not r.get('nearby'))
    os.remove(pbf_file)
    return len(records), empty_count, types_added


def main():
    ilerleme = {}
    if os.path.exists(ILERLEME_FILE):
        with open(ILERLEME_FILE, 'r', encoding='utf-8') as f:
            ilerleme = json.load(f)

    for file_path in sorted(glob.glob(os.path.join(DATA_DIR, '*.json'))):
        filename = os.path.basename(file_path)
        if filename == 'nearby_ilerleme.json':
            continue

        country_code = os.path.splitext(filename)[0].upper()
        if country_code not in ilerleme:
            res = process_country(country_code, file_path)
            if res:
                total, empty, types_added = res
                ilerleme[country_code] = {
                    'total': total,
                    'empty': empty,
                    'filled': total - empty,
                    'types_added': types_added,
                    'date': datetime.now().isoformat(),
                }
                with open(ILERLEME_FILE, 'w', encoding='utf-8') as f:
                    json.dump(ilerleme, f, ensure_ascii=False, indent=2)
                print(
                    f'{country_code} başarıyla işlendi. Bir sonraki çalıştırma'
                    ' için duruluyor.',
                    flush=True,
                )
                break  # Sadece 1 ülke işleyip çıkar


if __name__ == '__main__':
    main()
