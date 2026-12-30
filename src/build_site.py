"""Build site/index.html: the guest-facing Assisi lodging directory (preview).

Listed: places in content/bookable.csv, which guests can book through Untitled Journeys (Mikkoh,
2026-12-27), and the couple's own picks in content/couple_only.csv (Mikkoh, 2026-12-29).

Everything Mikkoh edits is in content/: wording.md holds the text, the CSV files hold prices,
perks and the list of places (columns in docs/DATA_DICTIONARY.md, how-to in content/README.md).
Property facts come from data/public/. Photos are listed in content/photos.csv and show only where
the git-ignored site/photos/ folder exists. guard() stops the build if commission, payout or Fora
reach the page.
"""
import csv, json, os, html, datetime, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'data', 'public')
OUT = os.path.join(ROOT, 'site', 'index.html')
PHOTO_DIR = os.path.join(ROOT, 'site', 'photos')  # git-ignored until the photos are cleared for guests
PHOTOS = os.environ.get('UJ_PHOTOS', '')  # 'none' builds the page without photos
INTAKE_URL = os.environ.get('UJ_INTAKE_URL', 'https://secure.foratravel.com/intake/untitled-journeys/6dkJXjZoEC?utm_campaign=assisi-wedding-2027')

TYPE = {'Albergo': 'Hotel', 'Affittacamere': 'Guest rooms', 'Agriturismo': 'Farm stay',
        'Bed & Breakfast': 'B&B', 'Case e appartamenti per vacanze': 'Apartment',
        'Casa religiosa di ospitalita': 'Religious guesthouse', 'Country house': 'Country house',
        'Casa per ferie': 'Holiday house', 'Ostello della gioventu': 'Hostel', 'Campeggio': 'Campsite',
        'Villaggio-Albergo': 'Hotel village', "Residenza d'epoca": 'Historic residence',
        'Alloggio del Pellegrino': 'Pilgrim lodging', 'Albergo diffuso': 'Albergo diffuso',
        'Centro soggiorno studi': 'Study centre'}
# Plain groups for the type filter. Every TYPE value belongs to exactly one.
GROUP = {'Hotel': 'Hotels', 'Hotel village': 'Hotels', 'Albergo diffuso': 'Hotels', 'Historic residence': 'Hotels',
         'B&B': 'B&Bs and guest rooms', 'Guest rooms': 'B&Bs and guest rooms', 'Farm stay': 'Farm stays',
         'Apartment': 'Apartments and houses', 'Country house': 'Apartments and houses', 'Holiday house': 'Apartments and houses',
         'Religious guesthouse': 'Religious guesthouses', 'Pilgrim lodging': 'Religious guesthouses',
         'Hostel': 'Hostels and camping', 'Campsite': 'Hostels and camping', 'Study centre': 'Hostels and camping'}
# Guest-facing names for the pinned picks (the names the couple uses).
PICK_NAME = {'giotto': 'Giotto Hotel & Spa', 'fontebella': 'Hotel Fontebella', 'brizi': 'Case Brizi B&B'}
# The wedding venue is on the map as a landmark. It is never listed as a place to stay.
VENUE_ID = '7785'
# False keeps out anything that lets a guest book direct: websites, phone numbers and prices that are
# not ours. Set to True to bring them back.
SHOW_DIRECT = False
# Upper-case operator suffixes the lower-case " di <Name>" rule cannot catch (reviewed by hand).
OPERATOR_SUFFIX = {'7220': ' DI ENZO BECCHETTI', '20284': ' DI ELISEI CLAUDIO',
                   '33957': ' DI CHIAVARINI FRANCA', '36534': ' DI DELLA BINA SOFIA'}
NAME_MAP = os.path.join(ROOT, 'site', 'name_map.csv')
MAP_CSV = os.path.join(ROOT, 'site', 'map_import.csv')  # for Google My Maps, see content/README.md
SMALL = {'di', 'del', 'della', 'degli', 'e', 'la', 'il', 'le', 'lo', 'dei', 'delle', 'da', 'in', 'a', "d'"}

def title(s):
    w = re.sub(r'\bs\.(?=[a-z])', 's. ', s.lower()).split()  # S.MASSEO -> S. Masseo
    out = ' '.join(x if (i and x in SMALL) else x[:1].upper() + x[1:] for i, x in enumerate(w))
    out = re.sub(r"\b([A-Za-z]{1,4})'([a-z])", lambda m: m.group(1) + "'" + m.group(2).upper(), out)  # L'Oasi, D'Assisi
    out = re.sub(r'\b(?:[A-Za-z]\.){2,}', lambda m: m.group(0).upper(), out)  # D.M.D.
    return re.sub(r'\bB&b\b', 'B&B', out)

def display_name(r, key):
    """Trade name for guests. The register `name` is left unchanged in data/public."""
    reg = r['name']
    if key:
        return PICK_NAME[key], 'pinned pick'
    suf = OPERATOR_SUFFIX.get(r['register_id'])
    if suf and reg.upper().endswith(suf):
        return title(reg[:-len(suf)].strip()), 'manual: upper-case operator suffix'
    # Register convention: "TRADE NAME di Surname Forename" (lower-case "di", mixed-case person name).
    m = re.match(r'^(.*\S)\s+di\s+(.+)$', reg)
    if m and m.group(2) != m.group(2).upper():
        return title(m.group(1).strip()), 'rule: " di <operator>" stripped'
    return title(reg), ''

def area(r):
    """Guest-facing area: the 0.85 km centre radius, else the register's hamlet, else the rest of the main town."""
    if r['historic_centre'] == 'Y': return 'In or near the historic centre'
    return title(r['frazione']) if r['frazione'].strip() else 'Assisi, outside the centre'

def stars(s):
    m = re.match(r'(\d)', s or '')
    if not m: return ''
    n = int(m.group(1))
    if 'girasol' in s: return f'{n} sunflower' + ('' if n == 1 else 's')
    if 'chiav' in s: return f'{n} keys'
    return '★' * n + (' L' if s.strip().endswith('L') else '')

RATE_COLS = ['register_id', 'place', 'channel', 'room', 'nights', 'currency', 'nightly', 'total', 'tax_basis', 'refundable', 'package', 'includes', 'checked_on', 'source']
COMP_COLS = ['register_id', 'place', 'room', 'nights', 'our_total', 'platform', 'their_total', 'refundable', 'package', 'note', 'checked_on', 'source']
BOOKABLE_COLS = ['register_id', 'place', 'checked_on', 'source']
NO_RATE_COLS = ['register_id', 'place', 'nights', 'checked_on', 'source']
ALIAS_COLS = ['register_id', 'place', 'alias', 'checked_on', 'source']
PERK_COLS = ['register_id', 'place', 'perk', 'conditions', 'checked_on', 'source']
PHOTO_COLS = ['register_id', 'place', 'file', 'alt', 'checked_on', 'source']
SCORE_COLS = ['key', 'label', 'points', 'how']
SCORE_KEYS = ['drive', 'price', 'rating', 'centre', 'perks', 'breakfast', 'couple']
# Values the build works out, for the {placeholders} in content/wording.md.
FILLS = {'intro': {'count': '__COUNT__'}, 'intro_priced': {'priced': '__PRICED__'}, 'price_basis': {'date': '${day(LAST)}'},
         'no_price': {'date': '${day(x.z)}'}, 'sources': {'date': '__UPDATED__'}}
# Words and patterns that must never reach a guest. The booking link is removed before the check.
BLOCKED = re.compile(r"commission|pay-?out|\badvisor|\bfora\b|foratravel|\bIATA\b|net rate|\brebate|booking instructions|\d(?:\.\d+)?\s?[-–]\s?\d+(?:\.\d+)?\s?%", re.I)

def guard(page, intake=INTAKE_URL):
    m = BLOCKED.search(page.replace(html.escape(intake, quote=True), ''))
    if m:
        raise SystemExit(f'BLOCKED: "{m.group(0)}" must not appear on the guest page')

def wording():
    """content/wording.md as {label: text}. A label is a `## ` line; `# ` and `> ` lines never show."""
    out, key = {}, None
    for n, line in enumerate(open(os.path.join(ROOT, 'content', 'wording.md'), encoding='utf-8-sig'), 1):
        line = line.strip()
        if line.startswith('## '):
            key = line[3:].strip()
            if key in out: raise SystemExit(f'wording.md line {n}: the label "{key}" is there twice')
            out[key] = []
        elif line.startswith('# '): key = None
        elif line and not line.startswith('>') and key: out[key].append(line)
    empty = [k for k, v in out.items() if not v]
    if empty: raise SystemExit(f'wording.md: no text under {", ".join(empty)}')
    return {k: ' '.join(v) for k, v in out.items()}

def fill(tpl, words):
    """Put the wording into the template. Text is escaped, so no wording can break the page."""
    used = set(re.findall(r'\{\{(\w+)\}\}', tpl))
    words = {k: v for k, v in words.items() if k not in {'couple_' + p for p in PICK_NAME}}
    if used != set(words):
        raise SystemExit(f'wording.md: missing labels {sorted(used - set(words))}, unknown labels {sorted(set(words) - used)}')
    def text(m):
        k = m.group(1); t = html.escape(words[k], quote=True)
        for a, b in (('\\', '&#92;'), ('`', '&#96;'), ('$', '&#36;')): t = t.replace(a, b)
        for name, value in FILLS.get(k, {}).items(): t = t.replace('{' + name + '}', value)
        left = re.search(r'(?<!\$)\{\w*\}', t)
        if left: raise SystemExit(f'wording.md: {k} cannot use {left.group(0)}')
        return t
    return re.sub(r'\{\{(\w+)\}\}', text, tpl)

def content(name, cols, ids):
    """Rows of content/<name>, or none. Refuses any column or property it does not know."""
    p = os.path.join(ROOT, 'content', name)
    if not os.path.exists(p): return []
    with open(p, encoding='utf-8-sig') as f:
        rd = csv.DictReader(f); rows = list(rd)
    if rd.fieldnames != cols: raise SystemExit(f'{name}: columns must be exactly {cols}')
    for r in rows:
        if r['register_id'] not in ids or not r['source'].strip() or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', r['checked_on']):
            raise SystemExit(f'{name}: {r["register_id"]} needs a known property, a source and a date')
    return rows

def scoring():
    """content/scoring.csv: how many of the 100 points each measure is worth, and the text guests read about it."""
    with open(os.path.join(ROOT, 'content', 'scoring.csv'), encoding='utf-8-sig') as f:
        rd = csv.DictReader(f); rows = list(rd)
    if rd.fieldnames != SCORE_COLS or sorted(r['key'] for r in rows) != sorted(SCORE_KEYS):
        raise SystemExit(f'scoring.csv: columns must be {SCORE_COLS} and keys exactly {SCORE_KEYS}')
    if not all(r['points'].isdigit() and r['how'].strip() for r in rows) or sum(int(r['points']) for r in rows) != 100:
        raise SystemExit('scoring.csv: every row needs whole points and a text, and the points must add up to 100')
    return rows

def shares(x, lo, hi):
    """Share (0 to 1) of each measure's points for one place, from facts already on the page. content/scoring.csv explains them."""
    m, nightly = x['m'], min((r['p'] for r in x['r']), default=None)
    n = re.match(r'\d', x['s'])
    stars_ = x['s'].count('★') or (int(n.group(0)) if n and 'sunflower' in x['s'] else 0)
    return {'drive': 0 if m is None else min(1, max(0, (27 - m) / 15)),
            'price': 0 if nightly is None else .5 + .5 * ((hi - nightly) / (hi - lo) if hi > lo else 1),
            'rating': stars_ / 5 if stars_ else .5, 'centre': int(x['c']), 'perks': int(bool(x['b'])),
            'breakfast': int(any(r['i'].startswith('Breakfast') or 'with breakfast' in r['r'] for r in x['r'])), 'couple': int(x['pk'])}

def rank(places, rules):
    """Add 'sp' (points per measure, in the order of rules), 'sc' (total) and 'rk' (1 = best). Ties go to the shorter drive, then A to Z."""
    prices = [r['p'] for x in places for r in x['r']]
    lows = [min(r['p'] for r in x['r']) for x in places if x['r']] or prices or [0]
    for x in places:
        s = shares(x, min(lows), max(lows))
        x['sp'] = [int(int(r['points']) * s[r['key']] + .5) for r in rules]
        x['sc'] = sum(x['sp'])
    for i, x in enumerate(sorted(places, key=lambda x: (-x['sc'], x['m'] if x['m'] is not None else 999, x['n'])), 1): x['rk'] = i

def google_map():
    """ID of the shared Google My Maps map in content/google_map.txt, or '' when none is set."""
    p = os.path.join(ROOT, 'content', 'google_map.txt')
    lines = [l.strip() for l in open(p, encoding='utf-8-sig')] if os.path.exists(p) else []
    ids = [l for l in lines if l and not l.startswith('#')]
    if len(ids) > 1 or (ids and not re.fullmatch(r'[\w-]{10,80}', ids[0])):
        raise SystemExit('google_map.txt: paste only the map ID, on one line')
    return ids[0] if ids else ''

def saving(ours, theirs):
    """Percent our total is below (+) or above (-) the other site's total."""
    return round((theirs - ours) / theirs * 100, 1)

def main():
    inv = list(csv.DictReader(open(os.path.join(PUB, 'inventory.csv'), encoding='utf-8')))
    perks = {}
    ids = {r['register_id'] for r in inv}
    for p in content('perks.csv', PERK_COLS, ids):
        perks.setdefault(p['register_id'], []).append([p['perk'], p['conditions'], p['checked_on']])
    # content/photos.csv in order, first is the cover. Only files that exist in site/photos/ are shown.
    photos = {}
    if PHOTOS != 'none':
        for p in content('photos.csv', PHOTO_COLS, ids):
            if not re.fullmatch(r'[\w-]+\.jpg', p['file']) or not p['alt'].strip():
                raise SystemExit(f'photos.csv: {p["file"]} needs a plain .jpg name and a description')
            if os.path.exists(os.path.join(PHOTO_DIR, p['file'])): photos.setdefault(p['register_id'], []).append(['photos/' + p['file'], p['alt']])
    words = wording()
    bookable = {p['register_id'] for p in content('bookable.csv', BOOKABLE_COLS, ids)} - {VENUE_ID}
    # Couple's picks we may not be able to book: listed, with an "ask us" button and a note.
    asked = {p['register_id'] for p in content('couple_only.csv', BOOKABLE_COLS, ids)} - bookable
    listed = bookable | asked
    rates, comps = {}, {}
    for p in content('rates.csv', RATE_COLS, ids):
        if p['channel'] != 'us' and not SHOW_DIRECT: continue
        rates.setdefault(p['register_id'], []).append({'h': p['channel'], 'r': p['room'], 'n': int(p['nights']), 'c': p['currency'], 'p': float(p['nightly']) if p['nightly'] else round(float(p['total']) / int(p['nights']) + 1e-9, 2),
            't': float(p['total']), 'x': p['tax_basis'], 'f': p['refundable'], 'k': p['package'], 'i': p['includes'], 'd': p['checked_on']})
    # Show only each place's latest check, and drop a price that a later check could no longer find.
    gone = {}
    for p in content('no_rates.csv', NO_RATE_COLS, ids):
        gone[p['register_id'], int(p['nights'])] = p['checked_on']
    for i in list(rates):
        rates[i] = [x for x in rates[i] if x['d'] >= gone.get((i, x['n']), '')]
        rates[i] = [x for x in rates[i] if x['d'] == max(y['d'] for y in rates[i])]
        if not rates[i]: del rates[i]
    for v in rates.values(): v.sort(key=lambda x: (x['n'], x['t']))
    for p in content('comparisons.csv', COMP_COLS, ids):
        o, t = float(p['our_total']), float(p['their_total'])
        comps.setdefault(p['register_id'], []).append({'r': p['room'], 'n': int(p['nights']), 'o': o, 'h': p['platform'], 't': t, 's': saving(o, t),
            'f': p['refundable'], 'k': p['package'], 'z': p['note'], 'd': p['checked_on']})
    aliases = {}
    for p in content('aliases.csv', ALIAS_COLS, ids):
        aliases.setdefault(p['register_id'], []).append(p['alias'])
    comps = {i: c for i, c in comps.items() if i in rates}
    # Website overrides (data/public/link_overrides.csv): hide dead or hijacked sites, or replace a stale one.
    links = {o['register_id']: o for o in csv.DictReader(open(os.path.join(PUB, 'link_overrides.csv'), encoding='utf-8'))}
    rows, changed = [], []
    for r in inv:
        if r['register_id'] not in listed | {VENUE_ID}: continue
        n = r['name'].lower()
        key = None
        if (r.get('couple_pick') or '').strip():
            key = 'giotto' if 'giotto' in n else 'fontebella' if 'fontebella' in n else 'brizi' if 'brizi' in n else None
        dm = r.get('osrm_drive_min') or ''
        dn, why = display_name(r, key)
        if why:
            changed.append([r['register_id'], r['type'], r['name'], dn, why])
        o = links.get(r['register_id'])
        site = r['official_website'] if not o else (o['url'] if o['action'] == 'replace' else '')
        rows.append({'id': r['register_id'], 'n': dn, 't': TYPE.get(r['type'], r['type']), 'g': GROUP[TYPE.get(r['type'], r['type'])], 'f': area(r), 'u': r['units'], 'k': r['beds'],
                     's': stars(r['stars']), 'a': re.sub(r'\s*,\s*', ', ', ' '.join(r['address'].split())), 'w': site if SHOW_DIRECT else '', 'tel': r['phone'] if SHOW_DIRECT and not site else '', 'v': r['register_id'] == VENUE_ID,
                     'm': int(float(dm)) if dm else None, 'c': r['historic_centre'] == 'Y',
                     'pk': bool(key), 'y': words['couple_' + key] if key else '', 'lat': r['lat'], 'lng': r['lng'],
                     'p': photos.get(r['register_id'], []), 'nb': r['register_id'] in asked, 'b': perks.get(r['register_id'], []),
                     'r': rates.get(r['register_id'], []), 'q': comps.get(r['register_id'], []),
                     'o': aliases.get(r['register_id'], []),
                     'z': gone.get((r['register_id'], 2), '')})
    rules = scoring()
    rank([x for x in rows if not x['v']], rules)
    method = json.dumps([[r['label'], int(r['points']), r['how']] for r in rules], ensure_ascii=False).replace('</', '<\\/')
    with open(NAME_MAP, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(['register_id', 'type', 'register_name', 'display_name', 'rule']); w.writerows(changed)
    with open(MAP_CSV, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(['Name', 'Latitude', 'Longitude', 'Rank', 'Score', 'Address'])
        w.writerows([x['n'], x['lat'], x['lng'], x.get('rk', 'Wedding venue'), x.get('sc', ''), x['a']] for x in sorted(rows, key=lambda x: x.get('rk', 0)))
    snap = max((r['register_snapshot'] for r in inv), default='')
    tpl = open(os.path.join(ROOT, 'site', 'template.html'), encoding='utf-8').read()
    tpl = fill(tpl, words)
    data = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    page = (tpl.replace('__DATA__', data).replace('__METHOD__', method).replace('__GMAP__', google_map()).replace('__INTAKE__', html.escape(INTAKE_URL, quote=True))
               .replace('__UPDATED__', html.escape(datetime.date.fromisoformat(snap).strftime('%-d %b %Y'))).replace('__COUNT__', str(len(listed))).replace('__PRICED__', str(len(bookable & rates.keys())))
               .replace('__PHOTO_NOTE__', ' Photos show each place as our booking platform lists it.' if any(x['p'] for x in rows) else ''))
    guard(page)
    open(OUT, 'w', encoding='utf-8').write(page)
    print(f'site/index.html: {len(bookable)} bookable places, {len(asked)} to ask about, plus the venue marker, {sum(1 for x in rows if x["p"])} with photos, '
          f'{sum(1 for x in rows if x["b"])} with perks, {len(bookable & rates.keys())} with prices, {len(bookable & comps.keys())} compared; {len(changed)} display names changed (site/name_map.csv)')

if __name__ == '__main__':
    main()
