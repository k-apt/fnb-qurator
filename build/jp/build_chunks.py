"""Part 2: turn enriched records into web chunks + index."""
import os, json, math, re, collections

BASE = '/workspace/japan_fnb_db'
OUT = '/workspace/fnb-curator/data/jp'

PREF_KO = {
 'hokkaido':('北海道','홋카이도'),'aomori':('青森県','아오모리'),'iwate':('岩手県','이와테'),
 'miyagi':('宮城県','미야기'),'akita':('秋田県','아키타'),'yamagata':('山形県','야마가타'),
 'fukushima':('福島県','후쿠시마'),'ibaraki':('茨城県','이바라키'),'tochigi':('栃木県','도치기'),
 'gunma':('群馬県','군마'),'saitama':('埼玉県','사이타마'),'chiba':('千葉県','지바'),
 'tokyo':('東京都','도쿄'),'kanagawa':('神奈川県','가나가와'),'niigata':('新潟県','니가타'),
 'toyama':('富山県','도야마'),'ishikawa':('石川県','이시카와'),'fukui':('福井県','후쿠이'),
 'yamanashi':('山梨県','야마나시'),'nagano':('長野県','나가노'),'gifu':('岐阜県','기후'),
 'shizuoka':('静岡県','시즈오카'),'aichi':('愛知県','아이치'),'mie':('三重県','미에'),
 'shiga':('滋賀県','시가'),'kyoto':('京都府','교토'),'osaka':('大阪府','오사카'),
 'hyogo':('兵庫県','효고'),'nara':('奈良県','나라'),'wakayama':('和歌山県','와카야마'),
 'tottori':('鳥取県','돗토리'),'shimane':('島根県','시마네'),'okayama':('岡山県','오카야마'),
 'hiroshima':('広島県','히로시마'),'yamaguchi':('山口県','야마구치'),'tokushima':('徳島県','도쿠시마'),
 'kagawa':('香川県','가가와'),'ehime':('愛媛県','에히메'),'kochi':('高知県','고치'),
 'fukuoka':('福岡県','후쿠오카'),'saga':('佐賀県','사가'),'nagasaki':('長崎県','나가사키'),
 'kumamoto':('熊本県','구마모토'),'oita':('大分県','오이타'),'miyazaki':('宮崎県','미야자키'),
 'kagoshima':('鹿児島県','가고시마'),'okinawa':('沖縄県','오키나와'),
}
PREF_ORDER = list(PREF_KO.keys())


def jpy_txt(s):
    """'JPY 40,000～JPY 49,999' -> '4만~5만엔'."""
    if not isinstance(s, str) or not s.strip():
        return ''
    t = s.replace(',', '')
    nums = [int(x) for x in re.findall(r'(\d{3,6})', t)]
    if not nums:
        return ''
    def one(v):
        if v >= 10000:
            n = v / 10000
            return ('%g' % (round(n, 1))) + '만엔'
        return format(v, ',') + '엔'
    if len(nums) >= 2:
        a, b = nums[0], nums[1]
        if a == b:
            return '약 ' + one(a)
        return one(a) + '~' + one(b)
    return '약 ' + one(nums[0])


def clean_hours(h):
    if not isinstance(h, str):
        return ''
    h = h.replace('\\u', '\\u')
    h = re.split(r'■|영업시간/휴무일은 변경', h)[0].strip()
    h = re.sub(r'\s+', ' ', h)
    return h[:110]


recs = json.load(open(os.path.join(BASE, 'work/records.json')))
print('records', len(recs))

# --- tidy extra fields -------------------------------------------------
for r in recs:
    e = r['rec'][18]
    if 'h' in e:
        e['h'] = clean_hours(e['h'])
        if not e['h']:
            e.pop('h')
    if 'b' in e:
        b = e['b']
        half = len(b) // 2
        if len(b) % 2 == 1 and b[:half] == b[half + 1:]:
            b = b[:half]
        e['b'] = jpy_txt(b) or b[:40]
    tu = e.get('tu', '')
    if tu and re.search(r'/tabelog\.com/[a-z]+/\d+/?$', tu):
        e.pop('tu')
    if 'c' in e and re.search(r'[ぁ-んァ-ヶ]', e['c']):
        e.pop('c')  # untranslated Japanese holiday note
    r['rec'][18] = e

groups = collections.defaultdict(list)
for r in recs:
    groups[r['pref']].append(r)

print('prefs', len(groups), {k: len(v) for k, v in sorted(groups.items(), key=lambda x: -len(x[1]))[:8]})

index_prefs = []
MAX_PART = 4000
total_bytes = 0
for pk in PREF_ORDER + (['etc'] if 'etc' in groups else []):
    rows = groups.get(pk, [])
    if not rows:
        continue
    rows.sort(key=lambda r: (r['ward'] or '~', -(r['rec'][5] or 0), -r['sens']))
    parts = []
    chunks = [rows[i:i + MAX_PART] for i in range(0, len(rows), MAX_PART)]
    for i, ch in enumerate(chunks):
        fname = pk if len(chunks) == 1 else '%s_%d' % (pk, i)
        path = os.path.join(OUT, fname + '.json')
        with open(path, 'w') as f:
            json.dump([r['rec'] for r in ch], f, ensure_ascii=False, separators=(',', ':'))
        sz = os.path.getsize(path)
        total_bytes += sz
        parts.append({'f': fname, 'n': len(ch), 'kb': round(sz / 1024)})
    # regions = wards
    regs = collections.OrderedDict()
    for r in rows:
        w = r['ward']
        if not w:
            continue
        k = w
        if k not in regs:
            regs[k] = {'ko': r['ward_ko'] or w, 'ja': w, 'n': 0, 'la': 0.0, 'lo': 0.0, 'c': 0}
        regs[k]['n'] += 1
        if r['lat'] is not None:
            regs[k]['la'] += r['lat']
            regs[k]['lo'] += r['lng']
            regs[k]['c'] += 1
    rl = []
    for k, v in sorted(regs.items(), key=lambda x: -x[1]['n']):
        c = v['c'] or 1
        rl.append({'ko': v['ko'], 'ja': v['ja'], 'n': v['n'],
                   'la': round(v['la'] / c, 4), 'lo': round(v['lo'] / c, 4)})
    lat = [r['lat'] for r in rows if r['lat'] is not None]
    lng = [r['lng'] for r in rows if r['lng'] is not None]
    index_prefs.append({
        'id': pk,
        'ko': PREF_KO.get(pk, ('', '지역 미상'))[1],
        'ja': PREF_KO.get(pk, ('', '지역 미상'))[0],
        'n': len(rows),
        'la': round(sum(lat) / len(lat), 4) if lat else 36.2,
        'lo': round(sum(lng) / len(lng), 4) if lng else 138.2,
        'parts': parts,
        'regions': rl,
        'cur': sum(1 for r in rows if (r['rec'][10] >> 11) & 3 or (r['rec'][10] >> 8) & 7),
    })

index_prefs.sort(key=lambda p: -p['n'])
total = len(recs)
michelin = sum(1 for r in recs if r['rec'][18].get('mi'))
awards = sum(1 for r in recs if (r['rec'][10] >> 11) & 3)
withcoord = sum(1 for r in recs if r['rec'][3] is not None)
with_photo = sum(1 for r in recs if r['rec'][14])
with_reserve = sum(1 for r in recs if r['rec'][17])
idx = {'generated': '2026-12-01', 'total': total, 'michelin': michelin, 'awards': awards,
       'geocoded': withcoord, 'photos': with_photo, 'reservable': with_reserve,
       'prefs': index_prefs}
with open(os.path.join(OUT, 'index.json'), 'w') as f:
    json.dump(idx, f, ensure_ascii=False, separators=(',', ':'))
print('index bytes', os.path.getsize(os.path.join(OUT, 'index.json')), 'chunks total MB', round(total_bytes / 1e6, 1))

# --- featured (national default view) ---------------------------------
def score(r):
    mi = (r['rec'][10] >> 8) & 7
    aw = (r['rec'][10] >> 11) & 3
    return (mi * 12 + aw * 8 + min(20, math.log10(1 + r['reviews']) * 6) + r['sens'] * 0.35)

feat, seen = [], set()
per_pref = collections.Counter()
by_pref = collections.defaultdict(list)
for r in recs:
    by_pref[r['pref']].append(r)
for pk, rows in by_pref.items():
    rows = [r for r in rows if r['rec'][5] > 0 or (r['rec'][10] >> 8) & 7 or (r['rec'][10] >> 11) & 3]
    rows.sort(key=score, reverse=True)
    for r in rows[:14]:
        feat.append(r)
# national fill by score
rest = sorted([r for r in recs if r['rec'][3] is not None and (r['rec'][5] > 0 or (r['rec'][10] >> 11) & 3)], key=score, reverse=True)
for r in rest:
    if len(feat) >= 1200:
        break
    key = (r['rec'][0], r['rec'][3], r['rec'][4])
    if key in seen:
        continue
    if per_pref[r['pref']] >= 60:
        continue
    feat.append(r)
uniq, keys = [], set()
for r in feat:
    key = (r['rec'][0], r['rec'][3], r['rec'][4])
    if key in keys:
        continue
    keys.add(key)
    uniq.append(r['rec'])
with open(os.path.join(OUT, 'featured.json'), 'w') as f:
    json.dump(uniq, f, ensure_ascii=False, separators=(',', ':'))
print('featured', len(uniq), 'bytes', os.path.getsize(os.path.join(OUT, 'featured.json')))
print('prefs in index', len(index_prefs), 'largest', [(p['id'], p['n'], p['parts']) for p in index_prefs[:4]])
