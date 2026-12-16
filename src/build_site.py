"""Build site/index.html: the guest-facing Assisi lodging directory (preview).

Reads data/public/*.csv only. Photos are referenced by relative path
(../assets/photos/...), so they show only where the git-ignored photo folder exists
(Mikkoh's Mac). Optional: data/private/perks.csv (register_id,perk,conditions,verified_on)
adds "Untitled Journeys perks". Never writes the words Fora or commission into the page.
"""
import csv, json, os, html, datetime, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'data', 'public')
OUT = os.path.join(ROOT, 'site', 'index.html')
INTAKE_URL = os.environ.get('UJ_INTAKE_URL', 'https://secure.foratravel.com/intake/untitled-journeys/6dkJXjZoEC?utm_campaign=assisi-wedding-2027')

TYPE = {'Albergo': 'Hotel', 'Affittacamere': 'Guest rooms', 'Agriturismo': 'Agriturismo',
        'Bed & Breakfast': 'B&B', 'Case e appartamenti per vacanze': 'Apartment',
        'Casa religiosa di ospitalita': 'Religious guesthouse', 'Country house': 'Country house',
        'Casa per ferie': 'Holiday house', 'Ostello della gioventu': 'Hostel', 'Campeggio': 'Campsite',
        'Villaggio-Albergo': 'Hotel village', "Residenza d'epoca": 'Historic residence',
        'Alloggio del Pellegrino': 'Pilgrim lodging', 'Albergo diffuso': 'Albergo diffuso',
        'Centro soggiorno studi': 'Study centre'}
# Megan's own words from the couple's guest site (saved 2026-11-27).
MEGAN = {'giotto': "600 feet from the Basilica of St. Francis, with a pool, spa and wellness center, plus a restaurant with views of Assisi's rooftops.",
         'fontebella': "An iconic palace built into Assisi's hills, with a rose garden, rooftop restaurant and views over the Umbrian Valley.",
         'brizi': "A charming B&B with self-catering apartments in the medieval heart of Assisi, just off the main square."}
SMALL = {'di', 'del', 'della', 'e', 'la', 'il', 'le', 'lo', 'dei', 'delle', 'da', 'in', 'a', "d'"}

def title(s):
    w = s.lower().split()
    return ' '.join(x if (i and x in SMALL) else x[:1].upper() + x[1:] for i, x in enumerate(w))

def stars(s):
    m = re.match(r'(\d)', s or '')
    if not m: return ''
    n = int(m.group(1))
    if 'girasol' in s: return f'{n} sunflowers'
    if 'chiav' in s: return f'{n} keys'
    return '★' * n + (' L' if s.strip().endswith('L') else '')

def main():
    inv = list(csv.DictReader(open(os.path.join(PUB, 'inventory.csv'), encoding='utf-8')))
    photos = {}
    for p in csv.DictReader(open(os.path.join(PUB, 'photos.csv'), encoding='utf-8')):
        photos.setdefault(p['register_id'], []).append(os.environ.get('UJ_PHOTO_BASE', '../') + p['file'])
    perks = {}
    pf = os.path.join(ROOT, 'data', 'private', 'perks.csv')
    if os.path.exists(pf):
        for p in csv.DictReader(open(pf, encoding='utf-8')):
            perks.setdefault(p['register_id'], []).append([p['perk'], p.get('conditions', ''), p.get('verified_on', '')])
    rows = []
    for r in inv:
        n = r['name'].lower()
        key = None
        if (r.get('couple_pick') or '').strip():
            key = 'giotto' if 'giotto' in n else 'fontebella' if 'fontebella' in n else 'brizi' if 'brizi' in n else None
        dm = r.get('osrm_drive_min') or ''
        rows.append({'id': r['register_id'], 'n': title(r['name']), 't': TYPE.get(r['type'], r['type']),
                     's': stars(r['stars']), 'a': r['address'], 'w': r['official_website'],
                     'm': int(float(dm)) if dm else None, 'c': r['historic_centre'] == 'Y',
                     'pk': bool(key), 'y': MEGAN.get(key, ''), 'lat': r['lat'], 'lng': r['lng'],
                     'p': ([] if os.environ.get('UJ_PHOTO_BASE') == 'none' else photos.get(r['register_id'], [])[:6]), 'b': perks.get(r['register_id'], [])})
    snap = max((r['register_snapshot'] for r in inv), default='')
    tpl = open(os.path.join(ROOT, 'site', 'template.html'), encoding='utf-8').read()
    data = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    page = (tpl.replace('__DATA__', data).replace('__INTAKE__', html.escape(INTAKE_URL, quote=True))
               .replace('__UPDATED__', html.escape(snap)).replace('__COUNT__', str(len(rows))))
    open(OUT, 'w', encoding='utf-8').write(page)
    print(f'site/index.html: {len(rows)} properties, {sum(1 for x in rows if x["p"])} with photos, '
          f'{sum(1 for x in rows if x["b"])} with perks')

if __name__ == '__main__':
    main()
