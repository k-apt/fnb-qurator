"""2차 실패 타깃 대체 소스 매칭 → work/pt2_plan_fb.json

대상: 1차 시도에서 사진을 못 얻은 타깃(placeholder URL·사진 없음·검증 탈락)
규칙: 상호 정규화 일치 + 150m + 주소 토큰 교차, 이미 시도한 소스는 제외
우선순위: 네이버(사진 보유) > 다이닝코드(실사진 URL) > 카카오
"""
import json, re, duckdb, os
from collections import Counter

ROOT = '/workspace/fnb-curator'


def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())


def toks(s):
    return {x for x in re.split(r'[\s,()\[\]/·]+', s or '') if len(x) >= 2}


tg = json.load(open(f'{ROOT}/work/pt2_targets.json'))
for i, t in enumerate(tg):
    t['tid'] = i
    t['nn'] = nn(t['n'])

ok_tid, tried_nv, tried_dc, tried_kk = set(), set(), set(), set()
for line in open(f'{ROOT}/work/pt2_raw.jsonl'):
    o = json.loads(line)
    tid = o.get('tid')
    if o.get('local'):
        ok_tid.add(tid)
    k = o.get('kind')
    if k == 'nv':
        tried_nv.add(tid)
    elif k == 'dc':
        tried_dc.add(tid)
    elif k == 'kk':
        tried_kk.add(tid)

fail = [t for t in tg if t['tid'] not in ok_tid and t['tid'] in (tried_nv | tried_dc | tried_kk) and tg[t['tid']].get('nn')]
print('failed targets', len(fail))

used_pids = {str(o.get('pid')) for line in open(f'{ROOT}/work/pt2_raw.jsonl')
             for o in [json.loads(line)] if o.get('pid')}
for line in open(f'{ROOT}/work/photo_raw2.jsonl'):
    o = json.loads(line)
    if o.get('pid'):
        used_pids.add(str(o['pid']))

con = duckdb.connect()
con.execute("SET memory_limit='1600MB'; SET threads=2; SET temp_directory='/workspace/tmp/duckp4'")
os.makedirs('/workspace/tmp/duckp4', exist_ok=True)
con.execute("CREATE TABLE tg(tid INT, nn VARCHAR, lat DOUBLE, lon DOUBLE, sg VARCHAR, dong VARCHAR, addr VARCHAR)")
con.executemany("INSERT INTO tg VALUES (?,?,?,?,?,?,?)",
                [(t['tid'], t['nn'], t['lat'], t['lon'], t['sg'], t['dong'], t['addr']) for t in fail])

con.execute("""
CREATE TABLE nav AS
SELECT place_id::VARCHAR pid, regexp_replace(lower(coalesce(식당명,'')),'[^0-9a-z가-힣]','','g') nn,
 식당명 name, try_cast(위도 AS DOUBLE) lat, try_cast(경도 AS DOUBLE) lon,
 coalesce(도로명주소,'') road, coalesce(전체주소,'') fulladdr, coalesce(시군구,'') sg,
 coalesce(동,'') dong, coalesce(이미지수,0) imgcnt
FROM '/workspace/naver_place_db/data/naver_place_전국.parquet'
WHERE try_cast(위도 AS DOUBLE) IS NOT NULL AND coalesce(이미지수,0)>0""")
con.execute("""
CREATE TABLE dc AS
SELECT regexp_replace(lower(coalesce(nullif(name_full,''),name)),'[^0-9a-z가-힣]','','g') nn,
 lat, lng lon, name, coalesce(addr,'') addr, coalesce(road_addr,'') road,
 coalesce(sigungu,'') sg, coalesce(dong,'') dong, image
FROM '/workspace/diningcode_full_db/data/diningcode_all.parquet'
WHERE image IS NOT NULL AND image<>'' AND lat IS NOT NULL
  AND lower(image) NOT LIKE '%noimage%' AND lower(image) NOT LIKE '%dcicons%'""")
con.execute("""
CREATE TABLE kk AS
SELECT regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn, lat, lon, name, dong, img
FROM '/workspace/fnb-curator/work/kakao_img.parquet'
WHERE lat IS NOT NULL AND lat<>0 AND img LIKE '%kakaocdn.net%'
  AND lower(img) NOT LIKE '%noimage%'""")


def cand(tbl, extra):
    q = f"""SELECT t.tid, {extra},
            sqrt(pow((t.lat-s.lat)*111320,2)+pow((t.lon-s.lon)*88300,2)) d
          FROM tg t JOIN {tbl} s ON s.nn=t.nn
          WHERE abs(s.lat-t.lat)<0.0016 AND abs(s.lon-t.lon)<0.0016 ORDER BY t.tid, d"""
    return con.execute(q).fetchall()


fails = {t['tid']: t for t in fail}
plan = {}

best = {}
for tid, pid, name, road, full, sg, dong, imgcnt, d in cand('nav', 's.pid, s.name, s.road, s.fulladdr, s.sg, s.dong, s.imgcnt'):
    if d > 150 or pid in used_pids or tid in tried_nv:
        continue
    t = fails[tid]
    shared = (toks(t['addr']) | {t['sg'], t['dong']}) & (toks(road) | toks(full) | {sg, dong})
    shared = {x for x in shared if len(x) >= 2}
    if not shared:
        continue
    score = (0 if any(x.endswith(('구', '군', '시')) for x in shared) else 1, d)
    cur = best.get(tid)
    if cur is None or score < cur[0]:
        best[tid] = (score, dict(tid=tid, kind='nv', pid=pid, dist=round(d, 1), shared=sorted(shared)[:3],
                                 src_name=name, addr=road or full, imgcnt=int(imgcnt), rc=0))
plan.update({k: v[1] for k, v in best.items()})
print('nv alt', len(plan))

best = {}
for tid, name, addr, road, sg, dong, img, d in cand('dc', 's.name, s.addr, s.road, s.sg, s.dong, s.image'):
    if d > 150 or tid in tried_dc or tid in plan:
        continue
    t = fails[tid]
    shared = (toks(t['addr']) | {t['sg'], t['dong']}) & (toks(addr) | toks(road) | {sg, dong})
    shared = {x for x in shared if len(x) >= 2}
    if not shared:
        continue
    score = (0 if any(x.endswith(('구', '군', '시')) for x in shared) else 1, d)
    cur = best.get(tid)
    if cur is None or score < cur[0]:
        best[tid] = (score, dict(tid=tid, kind='dc', img=img, dist=round(d, 1), shared=sorted(shared)[:3],
                                 src_name=name, addr=addr or road, rc=0))
add = {k: v[1] for k, v in best.items() if k not in plan}
plan.update(add)
print('dc alt +', len(add))

best = {}
for tid, name, dong, img, d in cand('kk', 's.name, s.dong, s.img'):
    if d > 150 or tid in tried_kk or tid in plan:
        continue
    t = fails[tid]
    if dong and t['dong'] and dong != t['dong']:
        continue
    cur = best.get(tid)
    if cur is None or d < cur[0]:
        best[tid] = (d, dict(tid=tid, kind='kk', img=img, dist=round(d, 1), shared=[dong or ''],
                             src_name=name, addr='', rc=0))
add = {k: v[1] for k, v in best.items() if k not in plan}
plan.update(add)
print('kk alt +', len(add))

json.dump([plan[k] for k in sorted(plan)], open(f'{ROOT}/work/pt2_plan_fb.json', 'w'), ensure_ascii=False)
print('fallback plan', len(plan), Counter(v['kind'] for v in plan.values()))
