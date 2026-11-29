"""2차 타깃 → 사진 소스 매칭.

규칙(1차와 동일한 3중 검증)
  - 상호 정규화 완전 일치
  - 좌표 150m 이내
  - 주소 토큰(구/시군구·동·도로명) 교차 최소 1개 (카카오는 동 일치)
소스 우선순위: 네이버플레이스(사진 여러 장·출처 구분 가능) > 다이닝코드 > 카카오
1차에서 이미 쓴 place_id / 다이닝코드 v_rid 는 제외.
출력: work/pt4_plan.json  [{tid, kind, pid|img|rid, dist, shared, src_name, addr}]
"""
import json, re, duckdb, os

ROOT = '/workspace/fnb-curator'


def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())


def toks(s):
    return {x for x in re.split(r'[\s,()\[\]/·]+', s or '') if len(x) >= 2}


tg = json.load(open(f'{ROOT}/work/pt4_targets.json'))
for i, t in enumerate(tg):
    t['tid'] = i
    t['nn'] = nn(t['n'])

# 1차에서 쓴 소스 제외
used_pids, used_rid, used_img = set(), set(), set()
for f in (f'{ROOT}/work/pt2_raw.jsonl', f'{ROOT}/work/pt3_raw.jsonl'):
    if not os.path.exists(f):
        continue
    for line in open(f):
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get('pid'):
            used_pids.add(str(o['pid']))
        if o.get('origin'):
            used_img.add(o['origin'])
if os.path.exists(f'{ROOT}/work/photo_raw2.jsonl'):
    for line in open(f'{ROOT}/work/photo_raw2.jsonl'):
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get('kind') == 'nv' or 'pid' in o and o.get('local'):
            if o.get('pid'):
                used_pids.add(str(o['pid']))
        if o.get('kind') == 'dc' and o.get('rid'):
            used_rid.add(o['rid'])
        if o.get('origin'):
            used_img.add(o['origin'])

con = duckdb.connect()
con.execute("SET memory_limit='1600MB'; SET threads=2; SET temp_directory='/workspace/tmp/duckp3'")
os.makedirs('/workspace/tmp/duckp3', exist_ok=True)
con.execute("CREATE TABLE tg(tid INT, nn VARCHAR, lat DOUBLE, lon DOUBLE, sg VARCHAR, dong VARCHAR, addr VARCHAR)")
con.executemany("INSERT INTO tg VALUES (?,?,?,?,?,?,?)",
                [(t['tid'], t['nn'], t['lat'], t['lon'], t['sg'], t['dong'], t['addr']) for t in tg])

con.execute("""
CREATE TABLE dc AS
SELECT v_rid rid, regexp_replace(lower(coalesce(nullif(name_full,''),name)),'[^0-9a-z가-힣]','','g') nn,
 lat, lng lon, name, name_full, coalesce(addr,'') addr, coalesce(road_addr,'') road,
 coalesce(sigungu,'') sg, coalesce(dong,'') dong, image, coalesce(review_cnt,0) rc
FROM '/workspace/diningcode_full_db/data/diningcode_all.parquet'
WHERE image IS NOT NULL AND image<>'' AND lat IS NOT NULL""")

con.execute("""
CREATE TABLE kk AS
SELECT regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn, lat, lon, name, dong, img
FROM '/workspace/fnb-curator/work/kakao_img.parquet'
WHERE lat IS NOT NULL AND lat<>0 AND img LIKE '%kakaocdn.net%'""")

con.execute("""
CREATE TABLE nav AS
SELECT place_id::VARCHAR pid, regexp_replace(lower(coalesce(식당명,'')),'[^0-9a-z가-힣]','','g') nn,
 식당명 name, try_cast(위도 AS DOUBLE) lat, try_cast(경도 AS DOUBLE) lon,
 coalesce(도로명주소,'') road, coalesce(전체주소,'') fulladdr, coalesce(시군구,'') sg,
 coalesce(동,'') dong, coalesce(이미지수,0) imgcnt, coalesce(별점,0) rating, coalesce(방문자리뷰수,0) rc
FROM '/workspace/naver_place_db/data/naver_place_전국.parquet'
WHERE try_cast(위도 AS DOUBLE) IS NOT NULL""")

def cand(tbl, extra):
    q = f"""SELECT t.tid, s.nn, {extra},
            sqrt(pow((t.lat-s.lat)*111320,2)+pow((t.lon-s.lon)*88300,2)) d
          FROM tg t JOIN {tbl} s ON s.nn=t.nn
          WHERE abs(s.lat-t.lat)<0.0016 AND abs(s.lon-t.lon)<0.0016 ORDER BY t.tid, d"""
    return con.execute(q).fetchall()

plan = {}

# 1) 네이버플레이스
best = {}
for tid, nname, pid, name, road, full, sg, dong, imgcnt, rating, rc, d in cand(
        'nav', "s.pid, s.name, s.road, s.fulladdr, s.sg, s.dong, s.imgcnt, s.rating, s.rc"):
    if d > 150 or pid in used_pids or imgcnt <= 0:
        continue
    t = tg[tid]
    shared = (toks(t['addr']) | {t['sg'], t['dong']}) & (toks(road) | toks(full) | {sg, dong})
    shared = {x for x in shared if len(x) >= 2}
    if not shared:
        continue
    score = (0 if any(x.endswith(('구', '군', '시')) for x in shared) else 1, d)
    cur = best.get(tid)
    if cur is None or score < cur[0]:
        best[tid] = (score, dict(tid=tid, kind='nv', pid=pid, dist=round(d, 1), shared=sorted(shared)[:3],
                                 src_name=name, addr=road or full, imgcnt=int(imgcnt), rc=int(rc or 0)))
print('nv', len(best))
plan.update({k: v[1] for k, v in best.items()})

# 2) 다이닝코드
best = {}
for tid, nname, rid, name, addr, road, sg, dong, img, rc, d in cand(
        'dc', "s.rid, s.name, s.addr, s.road, s.sg, s.dong, s.image, s.rc"):
    if d > 150 or rid in used_rid or img in used_img or tid in plan:
        continue
    t = tg[tid]
    shared = (toks(t['addr']) | {t['sg'], t['dong']}) & (toks(addr) | toks(road) | {sg, dong})
    shared = {x for x in shared if len(x) >= 2}
    if not shared:
        continue
    score = (0 if any(x.endswith(('구', '군', '시')) for x in shared) else 1, d)
    cur = best.get(tid)
    if cur is None or score < cur[0]:
        best[tid] = (score, dict(tid=tid, kind='dc', rid=rid, img=img, dist=round(d, 1),
                                 shared=sorted(shared)[:3], src_name=name, addr=addr or road, rc=int(rc or 0)))
print('dc +', len(best))
plan.update({k: v[1] for k, v in best.items() if k not in plan})

# 3) 카카오
best = {}
for tid, nname, name, dong, img, d in cand('kk', "s.name, s.dong, s.img"):
    if d > 150 or tid in plan or img in used_img:
        continue
    t = tg[tid]
    if dong and t['dong'] and dong != t['dong']:
        continue
    cur = best.get(tid)
    if cur is None or d < cur[0]:
        best[tid] = (d, dict(tid=tid, kind='kk', img=img, dist=round(d, 1), shared=[dong or ''],
                             src_name=name, addr='', rc=0))
print('kk +', len(best))
plan.update({k: v[1] for k, v in best.items() if k not in plan})

json.dump([plan[k] for k in sorted(plan)], open(f'{ROOT}/work/pt4_plan.json', 'w'), ensure_ascii=False)
from collections import Counter
print('plan', len(plan), 'of', len(tg), Counter(v['kind'] for v in plan.values()))
print('by pri', Counter(tg[k]['pri'] for k in plan))
