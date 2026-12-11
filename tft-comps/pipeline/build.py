"""Build the TFT comp guide page from the raw files fetch.js saved.

Usage: python3 -I build.py [cacheDir]
Writes ../index.html and ../icons.webp (relative to this file).
"""
import ast, json, os, re, subprocess, sys, datetime
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
C = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '.cache')
SITE = os.path.dirname(HERE)
rd = lambda n: open(os.path.join(C, n), encoding='utf-8').read()
rj = lambda n: json.loads(rd(n))
LE = lambda x: ast.literal_eval(x) if isinstance(x, str) else x

# ---------------- lookups
en = rj('mt_lookup.json')
cd_all = rj('mt_comps_data.json')['results']['data']
SETN = re.search(r'\d+', cd_all['tft_set']).group(0)
tcsrc = rd(f'tt_tc_s{SETN}.js')
tc = {}
parts = re.split(r'window\.(\w+)\s*=\s*', tcsrc)
for i in range(1, len(parts), 2):
    try: tc[parts[i]] = json.loads(parts[i + 1].strip().rstrip(';').strip())
    except Exception: pass
U = tc[f's{SETN}Unitsi18n']; T = tc[f's{SETN}Traitsi18n']; I = tc[f's{SETN}Itemsi18n']; A = tc[f's{SETN}Augmentsi18n']
ULOW = {k.lower(): v for k, v in U.items()}
UNITS = {u['apiName']: u for u in en['units'] if u.get('apiName')}
UL = {k.lower(): v for k, v in UNITS.items()}
TRAITS = {t['apiName']: t for t in en['traits'] if t.get('apiName')}
enItem = {i['apiName']: i['name'] for i in en['items'] if i.get('apiName')}
MAN = {f'TFT{SETN}_Maracas': '沙鈴', f'TFT{SETN}_Ukelele': '烏克麗麗', f'TFT{SETN}_Demonvision_InfernalIdol': '地獄偶像'}
DIFF = {'EASY': '簡單', 'MEDIUM': '中等', 'HARD': '困難', 'Easy': '簡單', 'Medium': '中等', 'Hard': '困難'}
miss = set(); ITEMN = {}

def uobj(a): return UNITS.get(a) or UL.get(a.lower()) or {}
def cost(a): return uobj(a).get('cost') or 0
def un(a):
    if a in U: return U[a]
    if a.lower() in ULOW: return ULOW[a.lower()]
    miss.add(a); return uobj(a).get('name') or a
def tr(a):
    if a in T: return T[a]
    miss.add(a); return TRAITS.get(a, {}).get('name', a)
def _it(a):
    if a in I: return I[a]
    if a in MAN: return MAN[a]
    if a.endswith('_Emblem') and a[:-7] in T: return T[a[:-7]] + '紋章'
    miss.add(a); return enItem.get(a, a)
def it(a):
    ITEMN[a] = _it(a); return a
def aug(a): return A.get(a.lower())
def unit(a, stars=None, items=()):
    return {'a': a, 'n': un(a), 'c': cost(a), 's': stars, 'i': [it(x) for x in items]}
def lvl(s):
    s = s.replace('Standard', '標準').replace('4-Cost ', '').replace('Fast 8', '速8').replace('Fast 9', '速9')
    m = re.match(r'(\d)-Cost Reroll', s)
    if m: return f'{m.group(1)}費D牌'
    m = re.match(r'lvl (\d)', s)
    return f'{m.group(1)}級D牌' if m else s
def avgp(places):
    p = places[:8]; n = sum(p)
    return (sum((i + 1) * x for i, x in enumerate(p)) / n, n) if n else (None, 0)

out = {}
# ---------------- versions
mt_units = rj('mt_units.json'); rp = mt_units['resolved_patch']
mt_patch = rp['patch'] + (rp.get('b_patch_version') or '')
ah = rd('academy.html')
m = re.search(r'Patch (\d+\.\d+\w?)', ah); ac_patch = m.group(1) if m else '?'
ttxt = rd('tt_comps.txt').split('\n')
tt_patch = next((l for l in ttxt if re.fullmatch(r'\d+\.\d+\w?', l.strip())), '?').strip()
news = rd('tw_news.txt').split('\n'); tw_patch, tw_date = '?', ''
for k, l in enumerate(news):
    m = re.search(r'(\d+\.\d+)\s*版本更新', l)
    if m: tw_patch, tw_date = m.group(1), news[k - 1].strip() if k else ''; break
base = lambda p: re.match(r'\d+\.\d+', p).group(0) if re.match(r'\d+\.\d+', p) else p
mtxt = rd('mt_comps.txt').split('\n')
out['meta'] = dict(set=SETN, tw=tw_patch, twDate=tw_date, mt=mt_patch, ac=ac_patch, tt=tt_patch,
    same=len({base(x) for x in (tw_patch, mt_patch, ac_patch, tt_patch)}) == 1,
    mtComps=next((t for t in mtxt if re.fullmatch(r'[\d,]{7,}', t.strip())), '?'),
    built=(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).strftime('%Y/%m/%d %H:%M'))

# ---------------- MetaTFT comps (tier list text + cluster data)
EN2ZH = [(u['name'], un(a)) for a, u in UNITS.items() if a.startswith('DA_') and u.get('cost') and u.get('name')]
EN2ZH += [(t['name'], tr(a)) for a, t in TRAITS.items() if a.startswith('DA_') and t.get('name') and 'Unique' not in a]
EN2ZH.sort(key=lambda x: -len(x[0]))
en2api = {}
for a, u in UNITS.items():
    if a.startswith('DA_') and u.get('cost') and u.get('name'):
        en2api.setdefault(u['name'], a)
        en2api.setdefault(u['name'].split(' & ')[0], a)
i = mtxt.index('Avg Placement') if 'Avg Placement' in mtxt else 0
comps = []; j = i
TIERS = ('S', 'A', 'B', 'C', 'D')
while j < len(mtxt):
    if mtxt[j] in TIERS and j + 3 < len(mtxt) and mtxt[j + 1] and mtxt[j + 1] not in TIERS:
        k = j + 4; names = []
        while k < len(mtxt) and mtxt[k] != 'Avg Place':
            if not re.fullmatch(r'\d+', mtxt[k]): names.append(mtxt[k])
            k += 1
        if k + 7 >= len(mtxt): break
        comps.append(dict(tier=mtxt[j], en=mtxt[j + 1], lv=mtxt[j + 2], df=mtxt[j + 3], units=names,
            place=float(mtxt[k + 1]), pick=float(mtxt[k + 3]), win=float(mtxt[k + 5].rstrip('%')), top4=float(mtxt[k + 7].rstrip('%'))))
        j = k + 8
    else: j += 1
clusters = [(set(x.strip() for x in c['units_string'].split(',')), c) for c in cd_all['cluster_details'].values()]
mt = []
for c in comps:
    apis = [en2api[n] for n in c['units'] if n in en2api]
    s = set(apis)
    cl = max(clusters, key=lambda x: len(x[0] & s) / max(1, len(x[0] | s)))[1]
    nm = LE(cl['name'])
    zh = c['en']
    for e, z in EN2ZH: zh = re.sub(r'(?<![A-Za-z])' + re.escape(e) + r'(?![A-Za-z])', z, zh)
    carries, seen = [], set()
    for b in sorted(LE(cl['builds']), key=lambda b: -b['count']):
        if b['unit'] in seen or b['num_items'] < 3: continue
        seen.add(b['unit']); carries.append({'a': b['unit'], 'n': un(b['unit']), 'c': cost(b['unit']), 'i': [it(x) for x in b['buildName']]})
        if len(carries) == 2: break
    mt.append(dict(tier=c['tier'], zh=zh, en=c['en'], lv=lvl(c['lv']), df=DIFF.get(c['df'], c['df']),
        units=[unit(a) for a in apis], place=c['place'], top4=c['top4'], win=c['win'], pick=c['pick'],
        games=LE(cl['overall'])['count'], carries=carries, main=[x['name'] for x in nm if x['type'] == 'unit']))
out['metatft'] = mt

# ---------------- TFT Academy
m = re.search(r'data-url="/api/tierlist/comps\?set=\d+"[^>]*>(.*?)</script>', ah, re.S)
o = json.loads(m.group(1)); ac = (json.loads(o['body']) if isinstance(o.get('body'), str) else o)['guides']
ac.sort(key=lambda g: ('SABCX'.index(g['tier']) if g['tier'] in 'SABCX' else 9, g.get('displayIndex', 0)))
aca = []
for g in ac:
    fc = sorted(g['finalComp'], key=lambda u: (-len(u['items']), -cost(u['apiName'])))
    aca.append(dict(tier=g['tier'], en=g['title'], main=un(g['mainChampion']['apiName']), lv=lvl(g['style']),
        df=DIFF.get(g['difficulty'], g['difficulty']), units=[unit(u['apiName'], u['stars'], u['items']) for u in fc],
        augs=[x for x in (aug(a['apiName']) for a in g['augments'][:6]) if x], updated=g['updated'][:10]))
out['academy'] = aca
out['meta']['acUpdated'] = max(g['updated'][:10] for g in ac)

# ---------------- tactics.tools
th = rd('tt_comps.html')
nd = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', th, re.S).group(1))
tt = nd['props']['pageProps']['initialData']
tac = []
for g in tt['groups']:
    f = g['full']; seen = []
    for u in sorted(f['units'], key=lambda u: -u[2]):
        if u[0] not in seen: seen.append(u[0])
    tops = [t for t in sorted(f['traits'], key=lambda t: -t[2]) if 'Unique' not in t[0] and 'Superstar' not in t[0]]
    car = [c[0] for c in f['carryUnits'][:2]]
    items = {}
    for x in f['unitItems']: items.setdefault(x['unitId'], []).append(it(x['itemId']))
    lv = max(f['levels'], key=lambda l: l[2])[0]
    tac.append(dict(zh=f"{tr(tops[0][0])} {un(car[0])} & {un(car[1])}", place=f['place'],
        top4=round(100 * f['top4'] / f['count'], 1), win=round(100 * f['win'] / f['count'], 1), games=f['count'],
        lv=f'{lv}級', units=[dict(unit(a), i=items.get(a, [])) for a in seen[:9]], main=car))
tac.sort(key=lambda c: c['place'])
for k, l in enumerate(ttxt):
    if l == 'Place' and k > 4 and ttxt[k - 4] == 'Core':
        try: pl = float(ttxt[k + 1])
        except ValueError: continue
        cand = [c for c in tac if not c.get('_named') and abs(c['place'] - pl) < 0.006]
        for c in cand[:1]:
                c['_named'] = True
                c['zh'] = ttxt[k - 5]
                c['lv'] = ttxt[k + 6].replace('Level ', '').replace(' Reroll', '級D牌').replace('Fast ', '速')
                c['note'] = {'Items Dependent': '吃裝備', 'Consistent': '穩定吃分'}.get(ttxt[k + 7], ttxt[k + 7])
for c in tac: c.pop('_named', None)
out['tactics'] = tac; out['meta']['ttGames'] = tt['count']

# ---------------- consensus by main carry
agg = defaultdict(dict)
for c in mt:
    for a in c['main'][:1]:
        k = un(a); cur = agg[k].get('mt')
        if not cur or c['place'] < cur['place']: agg[k]['mt'] = {'tier': c['tier'], 'place': c['place'], 'name': c['zh']}
for c in aca:
    k = c['main']; cur = agg[k].get('ac')
    if not cur or 'SABCX'.index(c['tier']) < 'SABCX'.index(cur['tier']): agg[k]['ac'] = {'tier': c['tier'], 'name': c['en']}
for c in tac:
    agg[un(c['main'][0])]['tt'] = {'place': c['place'], 'name': c['zh']}
score = {'S': 5, 'A': 4, 'B': 3, 'C': 2, 'D': 1, 'X': 0}
name2api = {}
for a in UNITS:
    name2api.setdefault(un(a), a)
rows = []
for k, v in agg.items():
    rows.append(dict(carry=k, a=name2api.get(k, ''), cost=cost(name2api.get(k, '')), **v, n=len(v),
        s=sum(score[v[x]['tier']] for x in ('mt', 'ac') if x in v)))
rows.sort(key=lambda r: (-r['n'], -r['s'], r.get('mt', {}).get('place', 9)))
out['consensus'] = rows

# ---------------- carry items
UIP = rj('mt_unit_items.json')['units']; UIPL = {k.lower(): v for k, v in UIP.items()}
carr = []
for c in mt:
    for a in c['main'][:1]:
        if a not in carr: carr.append(a)
for g in ac:
    if g['mainChampion']['apiName'] not in carr: carr.append(g['mainChampion']['apiName'])
allb = [b for _, cl in clusters for b in LE(cl['builds'])]
cards = []
for a in carr:
    aggb = {}
    for b in allb:
        if b['unit'].lower() == a.lower() and b['num_items'] == 3:
            x = aggb.setdefault(tuple(sorted(b['buildName'])), [0, 0.0]); x[0] += b['count']; x[1] += b['avg'] * b['count']
    builds = sorted(([list(k), n, t / n] for k, (n, t) in aggb.items() if n >= 300), key=lambda x: -x[1])[:3]
    builds.sort(key=lambda x: x[2])
    ui = UIP.get(a) or UIPL.get(a.lower()) or {}
    top = [x['itemName'] for x in ui.get('items', []) if 'Component' not in x['itemName']][:8]
    acs = []
    for g in ac:
        for u in g['finalComp']:
            if u['apiName'].lower() == a.lower() and len(u['items']) >= 2:
                k = [it(x) for x in u['items']]
                if k not in [z['i'] for z in acs]: acs.append({'i': k, 'from': g['title']})
    if builds or acs:
        cards.append(dict(a=a, n=un(a), c=cost(a), avg=ui.get('avg'), games=ui.get('count'),
            builds=[{'i': [it(x) for x in k], 'games': n, 'avg': round(v, 2)} for k, n, v in builds],
            common=[it(x) for x in top], academy=acs[:3]))
out['carryItems'] = cards

# ---------------- early game: openers, active traits, strength ranking
TIPS = json.load(open(os.path.join(HERE, 'tips_zh.json'), encoding='utf-8'))
traitStats = {}
for r in rj('mt_traits.json')['results']:
    a, n = avgp(r['places'])
    if a: traitStats[r['trait']] = (a, n)
unitStats = {}
for r in mt_units['results']:
    a, n = avgp(r['places'])
    if a: unitStats[r['unit']] = (a, n)

def stage2_star(a):
    """Realistic star level in stage 2: 1-cost units are usually 2-star, 2/3-cost usually 1-star."""
    return 2 if cost(a) <= 1 else 1

def stage3_star(a):
    """Stage 3: 1- and 2-cost units are usually 2-star, 3-cost and up usually 1-star."""
    return 2 if cost(a) <= 2 else 1

FIGHT = 15.0  # seconds of combat used to turn ability values into per-fight numbers
SEG = re.compile(r'<(colormagic|colorphysical|colortrue|colorhealth|colorstat)>([^<]*?)</\1>')
def ability(a, star, hp=0):
    """Per-cast ability value parsed from the TW-Chinese description: (damage, shield/heal/HP)."""
    desc = U.get(a + '_desc') or ULOW.get(a.lower() + '_desc') or ''
    dmg = sus = 0.0
    for m in SEG.finditer(desc):
        tag, body = m.group(1), m.group(2)
        val = 0.0
        for part in body.split('+'):
            nums = part.split('%i')[0].strip()
            if '%' in nums or not re.match(r'^[\d./]+$', nums): continue
            xs = [float(x) for x in nums.split('/') if x]
            if xs:
                x = xs[min(star, len(xs)) - 1]
                val += x  # values are already resolved numbers (AD/AP/HP scaling applied)
        if not val: continue
        ctx = desc[max(0, m.start() - 12):m.end() + 12]
        if tag in ('colormagic', 'colorphysical', 'colortrue'): dmg += val
        elif tag == 'colorhealth': sus += val
        elif tag == 'colorstat' and '護盾' in ctx: sus += val
    return dmg, sus

def casts(a):
    st = uobj(a).get('stats') or {}; role = uobj(a).get('role') or ''
    mana = st.get('mana') or 0; asp = st.get('attackSpeed') or 0
    if not mana:  # manaless: passive values trigger on attack
        return asp * FIGHT
    rate = asp * 10 + (2 if 'Caster' in role else 0) + (6 if 'Tank' in role else 0)
    return min(4.0, max(0.0, (FIGHT * rate + (st.get('initialMana') or 0)) / mana))

def power2(a, star=None):
    """Effective HP and DPS at the given star level (default: stage-2 realistic), ability included."""
    star = star or stage2_star(a)
    st = uobj(a).get('stats') or {}
    hp = (st.get('hp') or 0) * (1.8 ** (star - 1))
    dbs = st.get('damageByStar') or [st.get('damage') or 0] * 4
    dmg = dbs[min(star, len(dbs)) - 1] or 0
    asp = st.get('attackSpeed') or 0
    res = ((st.get('armor') or 0) + (st.get('magicResist') or 0)) / 2
    ad, asus = ability(a, star, hp); n = casts(a)
    desc = U.get(a + '_desc') or ''
    if '死亡時' in desc and '滿血' in desc: hp *= 1.8  # revives at full HP (minus the drain afterwards)
    auto = dmg * asp * (1 + (st.get('critChance') or 0) * ((st.get('critMultiplier') or 1.4) - 1))
    return (hp + asus * n) * (1 + res / 100), auto + ad * n / FIGHT

def active_traits(apis):
    cnt = Counter()
    for a in apis:
        for t in uobj(a).get('traitApiNames') or []: cnt[t] += 1
    res = []
    for t, n in cnt.items():
        bps = sorted(e['minUnits'] for e in (TRAITS.get(t, {}).get('effects') or []) if e['minUnits'] > 0)
        if not bps: bps = [1, 99]  # scaling trait with no fixed breakpoints
        hit = [b for b in bps if b <= n]
        nxt = next((b for b in bps if b > n), None)
        if hit:
            tier = len(hit); st = traitStats.get(f'{t}_{tier}')
            res.append(dict(a=t, n=tr(t), cnt=n, bp=hit[-1], tier=tier, unique=bps == [1],
                avg=round(st[0], 2) if st else None, games=st[1] if st else 0))
        elif nxt:
            res.append(dict(a=t, n=tr(t), cnt=n, bp=None, next=nxt, unique=False))
    res.sort(key=lambda x: (x.get('bp') is None, x.get('unique'), -(x.get('bp') or 0)))
    return res

groups = {}
for g in ac:
    key = tuple(sorted(u['apiName'] for u in g['earlyComp']))
    if not key: continue
    e = groups.setdefault(key, dict(units=[unit(u['apiName'], u['stars'], u['items']) for u in g['earlyComp']], comps=[], tip=None))
    e['comps'].append({'t': g['tier'], 'n': g['title'], 'main': un(g['mainChampion']['apiName'])})
    if not e['tip'] and g['title'] in TIPS: e['tip'] = TIPS[g['title']]
openers = list(groups.values())
for o in openers:
    apis = [u['a'] for u in o['units']]
    o['traits'] = active_traits(apis)
    tank = sum(power2(a)[0] for a in apis); dps = sum(power2(a)[1] for a in apis)
    o['raw_stat'] = (tank * dps) ** 0.5
    o['tank'] = round(tank); o['dps'] = round(dps)
    o['ones'] = sum(1 for a in apis if cost(a) <= 1)
    act = [t for t in o['traits'] if t.get('bp') and not t['unique'] and t.get('avg')]
    o['raw_trait'] = sum((4.5 - t['avg']) + 0.25 * t['tier'] for t in act)
    o['raw_use'] = len(o['comps'])
def norm(key):
    v = [o[key] for o in openers]; lo, hi = min(v), max(v)
    for o in openers: o[key.replace('raw_', 's_')] = round(100 * (o[key] - lo) / (hi - lo)) if hi > lo else 50
for k in ('raw_stat', 'raw_trait', 'raw_use'): norm(k)
for o in openers:
    o['score'] = round(0.5 * o['s_stat'] + 0.35 * o['s_trait'] + 0.15 * o['s_use'])
    for k in ('raw_stat', 'raw_trait', 'raw_use'): o.pop(k)
openers.sort(key=lambda o: -o['score'])
out['openers'] = openers
freq = Counter(); holders = Counter()
for g in ac:
    for u in g['earlyComp']:
        freq[u['apiName']] += 1
        if u['items']: holders[u['apiName']] += 1
pw = {a: power2(a) for a in freq}
maxp = max(((t * d) ** 0.5 for t, d in pw.values()), default=1)
out['earlyUnits'] = [dict(a=a, n=un(a), c=cost(a), k=k, hold=holders[a],
    traits=[tr(t) for t in uobj(a).get('traitApiNames') or []],
    p=round(100 * (pw[a][0] * pw[a][1]) ** 0.5 / maxp)) for a, k in freq.most_common(16)]
for u in out['earlyUnits']: u['s'] = stage2_star(u['a'])
out['earlyTotal'] = len(ac)
# 1-cost anchors for stage 2
ones = [a for a, u in UNITS.items() if a.startswith('DA_') and u.get('cost') == 1 and u.get('traitApiNames')]
low = [a for a, u in UNITS.items() if a.startswith('DA_') and u.get('cost') in (1, 2) and u.get('traitApiNames')]
inop = Counter()
for o in openers:
    for u in o['units']: inop[u['a']] += 1
anc = []
for a in ones:
    t, d = power2(a, 2); tr_ = set(uobj(a)['traitApiNames'])
    partners = [b for b in low if b != a and tr_ & set(uobj(b)['traitApiNames'])]
    st = uobj(a).get('stats') or {}
    anc.append(dict(a=a, n=un(a), c=1, traits=[tr(x) for x in uobj(a)['traitApiNames']], raw_p=(t * d) ** 0.5,
        tank=round(t), dps=round(d), rng=st.get('range'), role=(uobj(a).get('role') or '').replace('DA_Role_', ''),
        op=inop[a], acuse=freq[a], partners=[un(b) for b in partners], raw_v=len(partners)))
for key in ('raw_p', 'raw_v', 'op'):
    v = [x[key] for x in anc]; lo, hi = min(v), max(v)
    for x in anc: x['s_' + key.replace('raw_', '')] = round(100 * (x[key] - lo) / (hi - lo)) if hi > lo else 50
for x in anc:
    x['score'] = round(0.5 * x['s_p'] + 0.25 * x['s_op'] + 0.25 * x['s_v'])
    x.pop('raw_p'); x.pop('raw_v')
anc.sort(key=lambda x: -x['score'])
out['anchors'] = anc
# ---- stage-3 transition boards (derived: low-cost units of the final board + opener, 6 slots)
def score_boards(boards, starf):
    for o in boards:
        apis = [u['a'] for u in o['units']]
        o['traits'] = active_traits(apis)
        pw_ = [power2(a, starf(a)) for a in apis]
        tank = sum(x[0] for x in pw_); dps = sum(x[1] for x in pw_)
        o['raw_stat'] = (tank * dps) ** 0.5
        act = [t for t in o['traits'] if t.get('bp') and not t['unique'] and t.get('avg')]
        o['raw_trait'] = sum((4.5 - t['avg']) + 0.25 * t['tier'] for t in act)
        o['raw_use'] = len(o['comps'])
        for u in o['units']: u['s'] = starf(u['a'])
    for key in ('raw_stat', 'raw_trait', 'raw_use'):
        v = [o[key] for o in boards]; lo, hi = min(v), max(v)
        for o in boards: o[key.replace('raw_', 's_')] = round(100 * (o[key] - lo) / (hi - lo)) if hi > lo else 50
    for o in boards:
        o['score'] = round(0.5 * o['s_stat'] + 0.35 * o['s_trait'] + 0.15 * o['s_use'])
        for k in ('raw_stat', 'raw_trait', 'raw_use'): o.pop(k)
    boards.sort(key=lambda o: -o['score'])
    return boards
g3 = {}
for g in ac:
    fin = [u for u in g['finalComp'] if 1 <= cost(u['apiName']) <= 3]
    fin.sort(key=lambda u: (-cost(u['apiName']), -len(u['items'])))
    pick = [u['apiName'] for u in fin][:6]
    for u in g['earlyComp']:
        if len(pick) >= 6: break
        if u['apiName'] not in pick: pick.append(u['apiName'])
    if len(pick) < 4: continue
    key = tuple(sorted(pick))
    e = g3.setdefault(key, dict(units=[unit(a) for a in sorted(pick, key=lambda a: (-cost(a), a))], comps=[]))
    e['comps'].append({'t': g['tier'], 'n': g['title'], 'main': un(g['mainChampion']['apiName'])})
out['stage3'] = score_boards(list(g3.values()), stage3_star)
# ---- 3-cost unit ranking by role
def role_group(a):
    r = uobj(a).get('role') or ''
    if 'Tank' in r: return 'tank'
    if r.startswith('DA_Role_Magic'): return 'ap'
    if r.startswith('DA_Role_Attack'): return 'ad'
    d, _ = ability(a, 2)
    desc = U.get(a + '_desc', '')
    return 'ap' if desc.count('colormagic') >= desc.count('colorphysical') else 'ad'
threes = [a for a, u in UNITS.items() if a.startswith('DA_') and u.get('cost') == 3 and u.get('traitApiNames') and a in U]
tc3 = []
for a in threes:
    t, d = power2(a, 2); t1, d1 = power2(a, 1)
    grp = role_group(a)
    raw = t if grp == 'tank' else d
    raw = (t ** 0.3) * (d ** 0.7) if grp != 'tank' else (t ** 0.7) * (d ** 0.3)
    up = unitStats.get(a) or unitStats.get(next((k for k in unitStats if k.lower() == a.lower()), ''), (None, 0))
    ui = UIP.get(a) or UIPL.get(a.lower()) or {}
    tc3.append(dict(a=a, n=un(a), c=cost(a), g=grp, traits=[tr(x) for x in uobj(a)['traitApiNames']], raw=raw,
        tank=round(t), dps=round(d), avg=round(up[0], 2) if up[0] else None, games=up[1],
        ab=round(ability(a, 2)[0] or ability(a, 2)[1]), items=[it(x['itemName']) for x in ui.get('items', []) if 'Component' not in x['itemName']][:3]))
for cst, grp in [(c_, g_) for c_ in (3,) for g_ in ('tank', 'ap', 'ad')]:
    xs = [x for x in tc3 if x['g'] == grp and x['c'] == cst]
    if not xs: continue
    lo, hi = min(x['raw'] for x in xs), max(x['raw'] for x in xs)
    av = [x['avg'] for x in xs if x['avg']]; alo, ahi = (min(av), max(av)) if av else (0, 1)
    for x in xs:
        x['s_p'] = round(100 * (x['raw'] - lo) / (hi - lo)) if hi > lo else 50
        x['s_m'] = round(100 * (ahi - x['avg']) / (ahi - alo)) if x['avg'] and ahi > alo else 50
        x['score'] = round(0.6 * x['s_p'] + 0.4 * x['s_m'])
for x in tc3: x.pop('raw')
tc3.sort(key=lambda x: -x['score'])
out['threes'] = tc3
# ---- item analysis: tactics.tools Diamond+ stats, expert early slams, component -> comp lookup
try:
    tts = rj('tt_stats.json')
except Exception:
    tts = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', rd('tt_items.html'), re.S).group(1))['props']['pageProps']['statsData']
IT = {i['apiName']: i for i in en['items'] if i.get('apiName')}
STD = ['DA_Component_BFSword', 'DA_Component_RecurveBow', 'DA_Component_NeedlesslyLargeRod', 'DA_Component_TearOfTheGoddess',
       'DA_Component_ChainVest', 'DA_Component_NegatronCloak', 'DA_Component_GiantsBelt', 'DA_Component_SparringGloves']
def recipe(a):
    c = (IT.get(a) or {}).get('composition') or []
    return c if len(c) == 2 and all(x in STD for x in c) else None
tot = tts['totalEntries']
rows_i = []
for x in tts['items']:
    a = x['itemId']; r = recipe(a)
    tags = ' '.join((IT.get(a) or {}).get('tags') or [])
    kind = 'craft' if r else ('emblem' if a.endswith('_Emblem') else ('radiant' if 'Radiant' in a or 'Radiant' in tags else ('artifact' if 'Artifact' in a or 'Ornn' in tags else 'other')))
    if kind == 'other' or x['count'] < 150: continue
    rows_i.append(dict(a=it(a), k=kind, r=[it(c) for c in r] if r else [], games=x['count'], pr=round(x['count'] * 8 / tot, 2),
        place=x['place'], top4=x['top4'], win=x['won'], adj=round(x.get('adjDelta') or 0, 2),
        users=[{'a': u[0], 'n': un(u[0]), 'c': cost(u[0]), 'd': round(u[1], 2)} for u in (x.get('topUsers') or [])[:3]]))
rows_i.sort(key=lambda x: x['place'])
out['itemStats'] = rows_i
out['meta']['ttItemEntries'] = tot
# expert early slams (items placed on stage-2 boards in TFT Academy guides)
slam = Counter(); slamBy = defaultdict(list)
for g in ac:
    for u in g['earlyComp']:
        for x in u['items']:
            slam[x] += 1
            if g['title'] not in slamBy[x]: slamBy[x].append(g['title'])
ist = {x['itemId']: x for x in tts['items']}
out['earlySlams'] = [dict(a=it(a), k=k, r=[it(c) for c in (recipe(a) or [])], comps=slamBy[a][:6],
    place=(ist.get(a) or {}).get('place')) for a, k in slam.most_common(14)]
# comps with their item needs, for the 3-component picker
pick = []
for g in ac:
    its = [x for u in g['finalComp'] for x in u['items'] if recipe(x)]
    if its: pick.append(dict(src='Academy', t=g['tier'], n=g['title'], main=un(g['mainChampion']['apiName']),
        ma=g['mainChampion']['apiName'], i=[it(x) for x in its]))
for c in mt:
    its = [x for cr in c['carries'] for x in cr['i'] if recipe(x)]
    if its: pick.append(dict(src='MetaTFT', t=c['tier'], n=c['zh'], main=un(c['main'][0]) if c['main'] else '',
        ma=c['main'][0] if c['main'] else '', i=its, place=c['place']))
out['pickComps'] = pick
out['recipes'] = {a: [it(c) for c in recipe(a)] for a in IT if recipe(a)}
out['components'] = [it(c) for c in STD]
out['items'] = ITEMN

# ---------------- icons -> sprite
ICON = os.path.join(C, 'icons'); os.makedirs(ICON, exist_ok=True)
blob = json.dumps(out)
uapis = sorted(set(re.findall(r'"a": "(DA_[^"]+|TFT[^"]+)"', blob)) - set(TRAITS))
keys = [('u', a) for a in uapis] + [('i', a) for a in sorted(ITEMN)]
for t, a in keys:
    f = os.path.join(ICON, f'{t}-{a}.png')
    if os.path.exists(f) and os.path.getsize(f) > 0: continue
    kind = 'champions' if t == 'u' else 'items'
    subprocess.run(['curl', '-s', '-f', '-H', 'Accept: image/png', '-o', f,
        f'https://cdn.metatft.com/cdn-cgi/image/width=64,height=64,format=png/https://cdn.metatft.com/file/metatft/{kind}/{a.lower()}.png'])
from PIL import Image
COLS, S = 16, 48; pos = {}; good = []
for t, a in keys:
    f = os.path.join(ICON, f'{t}-{a}.png')
    try: good.append((a, Image.open(f).convert('RGBA').resize((S, S), Image.LANCZOS)))
    except Exception: pass
rows_n = max(1, (len(good) + COLS - 1) // COLS)
sheet = Image.new('RGBA', (COLS * S, rows_n * S), (0, 0, 0, 0))
for n, (a, im) in enumerate(good):
    sheet.paste(im, ((n % COLS) * S, (n // COLS) * S)); pos[a] = n
sheet.save(os.path.join(SITE, 'icons.webp'), 'WEBP', quality=82, method=6)
sprite = {'cols': COLS, 'size': S, 'pos': pos}

# ---------------- render
tpl = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
html = tpl.replace('__DATA__', json.dumps(out, ensure_ascii=False).replace('</', '<\\/')).replace('__SPRITE__', json.dumps(sprite))
open(os.path.join(SITE, 'index.html'), 'w', encoding='utf-8').write(html)
print('ok', out['meta'], 'comps', len(mt), len(aca), len(tac), 'openers', len(openers), 'icons', len(pos))
print('untranslated', sorted(x for x in miss if not x.startswith(('DA_BaronNashor', 'DA_Mystic'))))
