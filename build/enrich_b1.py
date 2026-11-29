"""B1 보완 패스
1) diningcode 'NOIMAGE' 플레이스홀더 사진 제거 → 카카오맵 → 캐치테이블 og:image → 테이블링 썸네일 → 모노그램
2) 캐치테이블 원본 HTML 메뉴(이름+가격)·테이블링 menu_top3 로 대표 메뉴 보강
3) 캐치테이블/테이블링 실측 가격으로 price tier 보강, 캐치테이블 예약 URL(r[17]) 추가
"""
import duckdb, json, glob, os, re, sys, collections

ROOT = '/workspace/fnb-curator'
PH = 'noimage'
NN = lambda s: re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())

con = duckdb.connect()
con.execute("SET memory_limit='1500MB'; SET threads=4; SET temp_directory='/workspace/tmp/duck4'")
os.makedirs('/workspace/tmp/duck4', exist_ok=True)

# ---------- 1. sources ----------
ct = {}
for alias, name, url, p10, lat, lon in con.execute("""
  SELECT trim(c.alias), c.shop_name, c.url, try_cast(c.price_mid_10k AS DOUBLE), k.lat, k.lon
  FROM read_parquet('/workspace/food_ontology_ext/data/catchtable_with_kakao.parquet') c
  JOIN read_parquet('/workspace/kakaomap_food_db/data/kakaomap_food_master.parquet') k
    ON k.place_id = c.kakao_id
  WHERE k.lat IS NOT NULL
""").fetchall():
    ct[alias] = {'name': name, 'price': p10, 'lat': lat, 'lon': lon}

menus = {}
ogimg = {}
for line in open(f'{ROOT}/work/ct_menu.jsonl', encoding='utf-8'):
    o = json.loads(line)
    a = o['alias'].strip()
    if o['items']:
        menus[a] = o['items']
    og = o.get('og') or ''
    if og and '/public/img/OG_' not in og and og.startswith('https://ugc-images.catchtable.co.kr'):
        ogimg[a] = og

src = {}   # nn -> list of dict
for alias, c in ct.items():
    items = menus.get(alias) or []
    if not items and not ogimg.get(alias) and not c['price']:
        continue
    m = ''
    if items:
        parts = [f"{nm} {p:,}원" for nm, p in items[:3]]
        m = ' · '.join(parts)
        if len(m) > 100:
            m = m[:99] + '…'
    src.setdefault(NN(c['name']), []).append({
        'lat': c['lat'], 'lon': c['lon'], 'menu': m, 'price': c['price'],
        'img': ogimg.get(alias, ''), 'ct': f"https://app.catchtable.co.kr/ct/shop/{alias}",
    })

for name, menu, med, thumb, lat, lon in con.execute("""
  SELECT name, coalesce(nullif(menu_top3,''), main_menu), try_cast(menu_med_price AS DOUBLE), thumbnail, lat, lng
  FROM read_parquet('/workspace/tabling_db/data/tabling_stores.parquet') WHERE lat IS NOT NULL
""").fetchall():
    m = ''
    if menu:
        m = re.sub(r'\((\d[\d,]*)\)', lambda x: ' ' + format(int(x.group(1).replace(',', '')), ',') + '원', menu)
        m = m.replace(' / ', ' · ')[:100]
    if not m and not thumb:
        continue
    src.setdefault(NN(name), []).append({
        'lat': lat, 'lon': lon, 'menu': m, 'price': (med / 10000.0) if med else None,
        'img': thumb or '', 'ct': '',
    })

print('source names', len(src), 'ct menus', len(menus), 'ct og', len(ogimg), flush=True)

TOL = 0.0025


def lookup(nn, lat, lon):
    lst = src.get(nn)
    if not lst:
        return None
    best, bd = None, 9e9
    for c in lst:
        dlat = abs(c['lat'] - lat)
        dlon = abs(c['lon'] - lon)
        if dlat > TOL or dlon > TOL:
            continue
        d = (dlat * 111.3) ** 2 + (dlon * 88.3) ** 2
        if d < bd:
            bd, best = d, c
    return best


def tier(p):
    if not p or p <= 0:
        return 0
    if p < 1.5: return 1
    if p < 3: return 2
    if p < 6: return 3
    if p < 10: return 4
    return 5


# ---------- 2. image fix map from img_final ----------
imgfix = {}
for key, rk, dc, kk in con.execute(f"SELECT key, rk, dcimg, kkimg FROM '{ROOT}/work/img_final.parquet'").fetchall():
    if dc and PH not in dc:
        imgfix[(key, rk)] = (dc, re.sub(r'/300_300_', '/', dc))
    elif kk:
        imgfix[(key, rk)] = (kk, kk)

st = collections.Counter()

def fix_rec(r, key):
    cur = r[14] if len(r) > 14 else ''
    ctn = lookup(NN(r[0]), r[3], r[4]) if r[3] and r[4] else None
    # --- image ---
    if (not cur) or (PH in cur):
        im = imgfix.get(key)
        if not im and ctn and ctn['img']:
            im = (ctn['img'], ctn['img'])
        if im:
            while len(r) < 16:
                r.append('')
            r[14], r[15] = im
            st['img_replaced'] += 1
        elif cur:
            while len(r) < 16:
                r.append('')
            r[14] = r[15] = ''
            st['img_cleared'] += 1
    # --- menu / price / ct url ---
    if ctn:
        curmenu = r[12] if len(r) > 12 else ''
        if ctn['menu'] and (not curmenu or len(curmenu) < 25 or '|' in curmenu):
            while len(r) < 13:
                r.append('')
            if r[12] != ctn['menu']:
                r[12] = ctn['menu']
                st['menu_set'] += 1
        if r[7] == 0 and ctn['price']:
            t = tier(ctn['price'])
            if t:
                r[7] = t
                st['price_set'] += 1
        if ctn['ct']:
            while len(r) < 18:
                r.append('')
            if len(r) < 18:
                r.append(ctn['ct'])
            else:
                r[17] = ctn['ct']
            st['cturl_set'] += 1
    return True


def patch_file(path, key_of):
    arr = json.load(open(path))
    n = 0
    for i, r in enumerate(arr):
        if not isinstance(r, list):
            continue
        fix_rec(r, key_of(i))
        n += 1
    json.dump(arr, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return n


rfiles = sorted(glob.glob(f'{ROOT}/data/r*.json'))
for k, p in enumerate(rfiles):
    rid = os.path.basename(p)[:-5]
    patch_file(p, lambda i, rid=rid: (rid, i))
    if k % 50 == 0:
        print('r', k, rid, dict(st), flush=True)
st['files_r'] = len(glob.glob(f'{ROOT}/data/r*.json'))

# sido chunks: 레코드를 이름+좌표로 다시 매칭
for p in sorted(glob.glob(f'{ROOT}/data/s*.json')):
    patch_file(p, lambda i: ('S' + os.path.basename(p), i))
st['files_s'] = len(glob.glob(f'{ROOT}/data/s*.json'))

# featured
feat = json.load(open(f'{ROOT}/data/featured.json'))
fm = 0
for f in feat:
    cur = f.get('img') or ''
    ctn = lookup(NN(f['n']), f['lat'], f['lon'])
    if (not cur) or (PH in cur):
        im = None
        if ctn and ctn['img']:
            im = (ctn['img'], ctn['img'])
        if im:
            f['img'], f['ib'] = im
            st['feat_img'] += 1
        elif cur and PH in cur:
            f['img'] = f['ib'] = ''
            st['feat_img_cleared'] += 1
    if ctn:
        if ctn['menu'] and (not f.get('menu') or len(f.get('menu') or '') < 25 or '|' in (f.get('menu') or '')):
            f['menu'] = ctn['menu']
            st['feat_menu'] += 1
        if not f.get('p') and ctn['price']:
            t = tier(ctn['price'])
            if t:
                f['p'] = t
                st['feat_price'] += 1
        if ctn['ct']:
            f['cturl'] = ctn['ct']
            st['feat_cturl'] += 1
json.dump(feat, open(f'{ROOT}/data/featured.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

print(dict(st))
