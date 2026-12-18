#!/usr/bin/env python3
"""Fetch mandi prices, append new rows to data/prices.csv, rebuild the data block in index.html.
Standard library only. If a page cannot be read or parsed, old data is kept (nothing is deleted)."""
import csv, re, sys, urllib.request, datetime as dt
from html.parser import HTMLParser

CSV = 'data/prices.csv'
INDEX = 'index.html'
HEAD = ['fetched_on','report_date','crop','market','district','region','min_inr_qtl','max_inr_qtl','avg_inr_qtl','stale','source']
VID = ['Nagpur','Wardha','Yavatmal','Amravati','Akola','Washim','Buldhana','Chandrapur','Bhandara','Gondia','Gadchiroli']
MAR = ['Chh. Sambhajinagar','Jalna','Beed','Latur','Dharashiv','Nanded','Parbhani','Hingoli']
ALIAS = {'aurangabad':'Chh. Sambhajinagar','chhatrapati sambhajinagar':'Chh. Sambhajinagar','chh.sambhajinagar':'Chh. Sambhajinagar','osmanabad':'Dharashiv'}
REGION = {d: 'Vidarbha' for d in VID}; REGION.update({d: 'Marathwada' for d in MAR})
DNAMES = {d.lower(): d for d in REGION}; DNAMES.update({k: v for k, v in ALIAS.items()})
CROPS = [('cotton','कापूस','Cotton'),('tur','तूर','Tur'),('turmeric','हळद','Turmeric'),('chana','हरभरा','Chana'),('moong','मूग','Moong'),('urad','उडीद','Urad'),('masoor','मसूर','Masoor')]
CO = 'https://www.commodityonline.com/mandiprices/'
MB = 'https://mandibhavindia.in/en/commodity/'
CO_SLUG = {'cotton':'cotton','tur':'arhar-turred-gram-whole','chana':'bengal-gram-gram-whole','moong':'green-gram-moong-whole','urad':'black-gram-urd-beans-whole','masoor':'lentil-masur-whole','turmeric':'turmeric'}
MB_SLUG = {'cotton':'cotton','tur':'arhar-turred-gramwhole','chana':'bengal-gram-gramwhole','moong':'green-gram-moongwhole','urad':'black-gram-urd-beanswhole','masoor':'lentil-masurwhole','turmeric':'turmeric'}
MONTHS = {m: i+1 for i, m in enumerate(['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'])}
TODAY = dt.date.today()

def pages(crop):
    out = [(CO + CO_SLUG[crop] + '/maharashtra', None, 'commodityonline.com', None),
           (MB + MB_SLUG[crop] + '/maharashtra', None, 'mandibhavindia.in', None)]
    if crop == 'turmeric':  # turmeric is grown mostly outside Vidarbha/Marathwada, so any market in these 3 states is welcome
        out = [(CO + 'turmeric/' + st, None, 'commodityonline.com', name) for st, name in
               (('maharashtra','Maharashtra'),('telangana','Telangana'),('andhra-pradesh','Andhra Pradesh'))]
        for st, d in (('maharashtra','hingoli'),('maharashtra','washim'),('maharashtra','nanded'),('maharashtra','parbhani'),
                      ('maharashtra','sangli'),('telangana','nizamabad'),('andhra-pradesh','guntur')):
            out.append((CO + 'district/' + st + '/' + d + '/turmeric', None, 'commodityonline.com', st.replace('-', ' ').title()))
        return out
    for d in VID + MAR:  # district pages show more mandis than the state page
        slug = d.lower().replace('chh. sambhajinagar', 'aurangabad')
        out.append((CO + 'district/maharashtra/' + slug + '/' + CO_SLUG[crop], d, 'commodityonline.com', None))
    return out

class T(HTMLParser):
    def __init__(s):
        super().__init__(); s.rows = []; s.cur = None; s.cell = None
    def handle_starttag(s, t, a):
        if t == 'tr': s.cur = []
        elif t in ('td', 'th') and s.cur is not None: s.cell = []
    def handle_data(s, d):
        if s.cell is not None: s.cell.append(d)
    def handle_endtag(s, t):
        if t in ('td', 'th') and s.cell is not None and s.cur is not None:
            s.cur.append(' '.join(''.join(s.cell).split())); s.cell = None
        elif t == 'tr' and s.cur is not None:
            if s.cur: s.rows.append(s.cur)
            s.cur = None

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (mandi-prices updater)'})
    return urllib.request.urlopen(req, timeout=40).read().decode('utf-8', 'ignore')

def num(x):
    x = x.replace(',', '').replace('₹', '').replace('Rs', '').strip()
    try: return float(x)
    except ValueError: return None

def pdate(x):
    x = x.strip()
    m = re.match(r'^(\d{4})-(\d{2})-(\d{2})', x)
    if m: return dt.date(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r'^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$', x)
    if m: return dt.date(int(m[3]), int(m[2]), int(m[1]))
    m = re.match(r'^(\d{1,2})[ -]([A-Za-z]{3})[a-z]*[ ,-]*(\d{4})?$', x)
    if m and m[2].lower() in MONTHS:
        y = int(m[3]) if m[3] else TODAY.year
        d = dt.date(y, MONTHS[m[2].lower()], int(m[1]))
        if d > TODAY + dt.timedelta(days=1): d = d.replace(year=d.year - 1)
        return d
    m = re.match(r'^([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})$', x)
    if m and m[1].lower() in MONTHS: return dt.date(int(m[3]), MONTHS[m[1].lower()], int(m[2]))
    return None

def parse(html, page_district, lookup, page_state=None):
    p = T(); p.feed(html); res = []
    for cells in p.rows:
        date = next((d for d in (pdate(c) for c in cells) if d), None)
        if not date: continue
        nums = [(i, num(c)) for i, c in enumerate(cells)]
        price = None
        for k in range(len(nums) - 2):
            (i1, a), (i2, b), (i3, c) = nums[k:k+3]
            if None in (a, b, c) or i2 != i1 + 1 or i3 != i2 + 1: continue
            if min(a, b, c) >= 500 and a <= b and a <= c <= b: price = (a, b, c)  # keep the last fit
        if not price: continue
        market, district = None, page_district
        for c in cells:
            low = c.lower().strip()
            if low in DNAMES: district = DNAMES[low]
            elif market is None and num(c) is None and not pdate(c) and c and low not in ('maharashtra', 'cotton'):
                market = c
        if market:
            m = re.match(r'^(.*?)\s*\(([^)]+)\)$', market)
            if m and m[2].strip().lower() in DNAMES: market, district = m[1].strip(), DNAMES[m[2].strip().lower()]
        if not market: continue
        if not district: district = lookup.get(market.lower())
        region = REGION.get(district)
        if not region and page_state:  # open markets: any market of the state counts
            texts = [c for c in cells if c and num(c) is None and not pdate(c) and c != market]
            district = texts[0] if texts else page_state
            region = page_state
        if not region: continue
        res.append((date, market, district, region, int(price[0]), int(price[1]), int(price[2])))
    return res

def load_csv():
    try: return list(csv.DictReader(open(CSV, encoding='utf-8')))
    except FileNotFoundError: return []

def main():
    hist = load_csv()
    lookup = {r['market'].lower(): r['district'] for r in hist}
    seen = {(r['report_date'], r['crop'], r['market']) for r in hist}
    new = []
    for crop, _, _ in CROPS:
        for url, pd_, src, pst in pages(crop):
            try: rows = parse(get(url), pd_, lookup, pst)
            except Exception as e:
                print('FAIL', url, e); continue
            print(len(rows), 'rows', url)
            for date, mk, di, rg, lo, hi, av in rows:
                k = (date.isoformat(), crop, mk)
                if k in seen: continue
                seen.add(k)
                new.append(dict(fetched_on=TODAY.isoformat(), report_date=date.isoformat(), crop=crop, market=mk, district=di,
                                region=rg, min_inr_qtl=lo, max_inr_qtl=hi, avg_inr_qtl=av, stale='no', source=src))
    print('new rows:', len(new))
    allrows = hist + new
    if new:
        with open(CSV, 'a', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, HEAD, lineterminator='\n')
            for r in new: w.writerow(r)
    # rebuild the board from the whole history (latest-only rule)
    blocks = []
    for crop, mr, en in CROPS:
        rs = [r for r in allrows if r['crop'] == crop]
        best = {}
        for r in rs:
            k = (r['market'], r['district'])
            if k not in best or r['report_date'] > best[k]['report_date']: best[k] = r
        keep, stale, asof = [], False, ''
        if best:
            N = max(r['report_date'] for r in best.values()); Nd = dt.date.fromisoformat(N)
            stale = (TODAY - Nd).days > 7
            lim = N if stale else (Nd - dt.timedelta(days=3)).isoformat()
            keep = [r for r in best.values() if r['report_date'] >= lim]
            ds = sorted(dt.date.fromisoformat(r['report_date']) for r in keep)
            f = lambda d: str(d.day) + ' ' + d.strftime('%b')
            asof = f(ds[0]) if ds[0] == ds[-1] else (str(ds[0].day) + '-' + f(ds[-1]) if ds[0].month == ds[-1].month else f(ds[0]) + '-' + f(ds[-1]))
        keep.sort(key=lambda r: (r['region'], r['district'], r['market']))
        js = ','.join('[%r,%r,%r,%d,%d,%d]' % (r['market'], r['district'], r['region'], float(r['min_inr_qtl']), float(r['max_inr_qtl']), float(r['avg_inr_qtl'])) for r in keep)
        blocks.append(" {id:'%s',mr:'%s',en:'%s',asOf:'%s',stale:%s,rows:[%s]}" % (crop, mr, en, asof, 'true' if stale else 'false', js))
    html = open(INDEX, encoding='utf-8').read()
    pat = re.compile(r'(// DATA-START[^\n]*\n)var CROPS = \[.*?\];\n(// DATA-END)', re.S)
    if not pat.search(html): sys.exit('data block not found in index.html')
    body = 'var CROPS = [\n' + ',\n'.join(blocks) + '\n];\n'
    open(INDEX, 'w', encoding='utf-8').write(pat.sub(lambda m: m[1] + body + m[2], html, count=1))

main()
