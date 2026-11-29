"""블루리본 동명이인 오매칭 정리 (2026-11-30 3차 보완).

원인
 - blueribbon_public_matched.csv 가 상호명만으로 다이닝코드 v_rid 를 붙여
   '밍글스'(서울 청담 3리본) → 대전 유성 '밍글스', '정식당' → 남양주, '라연' → 김포,
   '레스쁘아' → 고양, '도림' → 안양, '팔선' → 여주, '삼원가든' → 금산,
   '본앤브레드' → 부산, '콘티넨탈' → 부산 처럼 지방 동명이인 매장에 리본이 붙었다.
 - '주목할 만한 새 맛집'(ATTENTION)이 리본 1로 계산되어 1리본 배지가 붙었다.

재부여 원칙 (2·3리본 공개 명단 135건, 전부 서울)
 - 상호 정규화 완전일치(또는 지점 표기가 붙은 변형) + 서울 소재 + 장르 호환(기타는 허용)
 - 후보 1곳 → 채택
 - 여러 곳 → ① 다이닝코드 상호 완전일치 좌표 200m ② 네이버플레이스 동명 좌표 200m
              ③ 리뷰 3배 이상 우위(100+) 중 하나로만 확정, 아니면 미부여
출력 work/br_fix_plan.json, work/br_fix_review.tsv
"""
import json, glob, os, re, csv, collections, math, duckdb

ROOT = '/workspace/fnb-curator'
TOL = 200.0
BRANCH = re.compile(r'(본점|지점|점$|플래그십|타워|몰|백화점|호텔|층|점\)|가로수길|서래마을|청담|성수|안국)')

GMAP = {
    '한식': 0, '모던한식': 0, '뉴코리안': 0, '한정식': 0, '비빔밥': 0,
    '일식': 1, '스시': 1, '가이세키': 1, '모던재패니즈': 1, '한우오마카세': 1, '덴푸라': 1, '모던일식': 1, '오마카세': 1,
    '일반중식': 2, '중식': 2, '딤섬': 2,
    '프랑스식': 3, '이탈리아식': 3, '컨템포러리': 3, '프렌치비스트로': 3, '지중해식': 3,
    '이노베이티브퀴진': 3, '우드파이어그릴': 3, '그릴': 3, '스테이크': 3,
    '아시안': 4, '태국식': 4,
    '소고기구이': 5, '소갈비': 5, '돼지고기구이': 5, '고기구이': 5,
    '카페·차': 8, '디저트': 8, '베이커리': 8, '커피전문점': 8, '디저트전문점': 8,
    '위스키바': 9, '주점': 9, '바': 9,
}


def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())


def dist(a, b, c, d):
    return math.hypot((a - c) * 111320, (b - d) * 88300)


idx = json.load(open(f'{ROOT}/data/index.json'))
rid = {}
for s in idx['sidos']:
    for r in s['regions']:
        rid[r['id']] = (s['name'], r['sg'])

seoul = []
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    k = os.path.basename(p)[:-5]
    sd, sg = rid[k]
    if sd != '서울':
        continue
    for i, r in enumerate(json.load(open(p))):
        seoul.append(dict(src=k, idx=i, n=r[0], g=r[1], sg=sg, dong=r[2], lat=r[3], lon=r[4],
                          rc=r[6] or 0, sens=r[9] or 0, addr=r[13] if len(r) > 13 else ''))
bykey = collections.defaultdict(list)
for c in seoul:
    bykey[nn(c['n'])].append(c)

con = duckdb.connect()
con.execute("SET memory_limit='1500MB'; SET threads=2; SET temp_directory='/workspace/tmp/duckbr'")
os.makedirs('/workspace/tmp/duckbr', exist_ok=True)
nav = collections.defaultdict(list)
for r in con.execute("""
SELECT regexp_replace(lower(coalesce(식당명,'')),'[^0-9a-z가-힣]','','g') nn, 식당명, 시군구, 동,
       coalesce(도로명주소,''), coalesce(방문자리뷰수,0), try_cast(위도 AS DOUBLE), try_cast(경도 AS DOUBLE)
FROM '/workspace/naver_place_db/data/naver_place_전국.parquet'
WHERE 시도='서울' AND try_cast(위도 AS DOUBLE) IS NOT NULL""").fetchall():
    nav[r[0]].append(dict(name=r[1], sg=r[2], dong=r[3], road=r[4], rc=r[5], lat=r[6], lon=r[7]))

br = [e for e in csv.DictReader(open('/workspace/blueribbon_full_db/data/blueribbon_public_matched.csv', encoding='utf-8-sig'))]


def dedupe(cs):
    """같은 좌표(30m) 중복은 리뷰 많은 쪽만."""
    out = []
    for c in sorted(cs, key=lambda c: -c['rc']):
        if all(dist(c['lat'], c['lon'], o['lat'], o['lon']) > 30 for o in out):
            out.append(c)
    return out


plan, review = {}, []
for e in br:
    if e['ribbon'] not in ('2', '3'):
        continue
    rib = int(e['ribbon'])
    g = GMAP.get(e['category'])
    key = nn(e['name'])
    dcname = nn(e['dc_name'])
    cands = list(bykey.get(key, []))
    kind = 'exact'
    if not cands and len(key) >= 2:
        variants = collections.defaultdict(list)
        for k2, cs in bykey.items():
            if k2 == key:
                continue
            if k2.startswith(key):
                suf = k2[len(key):]
                if BRANCH.search(suf):
                    variants[k2] = cs
            elif key.startswith(k2) and len(k2) >= 2:
                suf = key[len(k2):]
                if suf in ('레스토랑', '플래그십', '더플래그십', '본점'):
                    variants[k2] = cs
        flat = [c for cs in variants.values() for c in cs]
        if len(variants) == 1:          # 브랜드 서울 매장이 하나뿐 → 그 지점
            cands = flat
            kind = 'brand-single'
        elif len(variants) > 1:
            # 다이닝코드 주소가 지점 하나만 가리키면 그 지점
            if e['matched'] == '1' and e['dc_sido'] == '서울' and e['lat']:
                dcs = (float(e['lat']), float(e['lng']))
                near = [c for c in flat if dist(c['lat'], c['lon'], *dcs) <= TOL]
                if len(dedupe(near)) == 1:
                    cands = dedupe(near)
                    kind = 'branch-dc'
        if not cands:
            cands = []
    # 장르 (기타=11 은 허용)
    if g is not None and cands:
        gm = [c for c in cands if c['g'] == g or c['g'] == 11]
        if gm:
            cands = gm
    cands = dedupe(cands)
    chosen, method, note = None, '', ''
    if len(cands) == 1:
        chosen, method = cands[0], 'unique'
    elif len(cands) > 1:
        dcs = None
        if e['matched'] == '1' and e['dc_sido'] == '서울' and e['lat'] and dcname == key:
            dcs = (float(e['lat']), float(e['lng']))
        if dcs:
            cs = sorted(cands, key=lambda c: dist(c['lat'], c['lon'], *dcs))
            if dist(cs[0]['lat'], cs[0]['lon'], *dcs) <= TOL and (
                    len(cs) == 1 or dist(cs[1]['lat'], cs[1]['lon'], *dcs) > 300):
                chosen, method = cs[0], 'dc-near'
        if chosen is None:
            navs = nav.get(key, [])
            if navs:
                def nd(c):
                    return min(dist(c['lat'], c['lon'], n['lat'], n['lon']) for n in navs)
                cs = sorted(cands, key=nd)
                if nd(cs[0]) <= TOL and (len(cs) == 1 or nd(cs[1]) > 300):
                    chosen, method = cs[0], 'naver-near'
        if chosen is None:
            cs = sorted(cands, key=lambda c: -c['rc'])
            if cs[0]['rc'] >= 100 and cs[0]['rc'] >= 3 * max(cs[1]['rc'], 5):
                chosen, method = cs[0], 'review-dominant'
        if chosen is None:
            note = '모호: ' + ' / '.join(f"{c['sg']}{c['dong']}({c['rc']})" for c in sorted(cands, key=lambda c: -c['rc'])[:4])
    else:
        note = '상호 후보 없음'
    if chosen:
        plan[(chosen['src'], chosen['idx'])] = dict(ribbon=rib, entry=e['name'], category=e['category'], method=method)
        review.append([e['edition'], e['name'], rib, e['category'], chosen['src'], chosen['idx'], chosen['n'],
                       f"{chosen['sg']} {chosen['dong']}", chosen['addr'], method, note])
    else:
        review.append([e['edition'], e['name'], rib, e['category'], '', '', '', '', e['dc_addr'], 'SKIP', note])

# 2026·2027 중복 → 높은 리본
grp = collections.defaultdict(list)
for k, v in plan.items():
    grp[k].append(v)
for k, vs in grp.items():
    plan[k] = max(vs, key=lambda v: v['ribbon'])

json.dump({f'{k[0]}|{k[1]}': v for k, v in plan.items()}, open(f'{ROOT}/work/br_fix_plan.json', 'w'), ensure_ascii=False)
with open(f'{ROOT}/work/br_fix_review.tsv', 'w') as f:
    f.write('edition\tbluer_name\tribbon\tcategory\tchunk\tidx\tfnb_name\tfnb_loc\tfnb_addr\tmethod\tnote\n')
    for r in review:
        f.write('\t'.join(str(x) for x in r) + '\n')
print('2/3리본', sum(1 for e in br if e['ribbon'] in ('2', '3')), '→ 부여', len(plan),
      collections.Counter(v['method'] for v in plan.values()))
print('SKIP', sum(1 for r in review if r[9] == 'SKIP'))
