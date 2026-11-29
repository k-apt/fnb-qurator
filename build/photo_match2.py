"""타깃 → 사진 후보 매칭 2단계.

1) 다이닝코드(주소·좌표 보유) 사진 — 상호 정규화 일치 + 150m + 주소 토큰 교차
2) 카카오맵 사진 — 상호 일치 + 150m + 동 일치(있을 때)
3) 남은 건 네이버플레이스 place_id (work/photo_matches.json)
출력: work/photo_plan.json  [{tid, kind:'dc'|'kk'|'nv', url|pid, ...}]
"""
import json, re, duckdb, os

ROOT = '/workspace/fnb-curator'
def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())
def toks(s):
    return set(x for x in re.split(r'[\s,()]+', s or '') if len(x) >= 2)

tg = json.load(open(f'{ROOT}/work/photo_targets.json'))
for i, t in enumerate(tg):
    t['tid'] = i
    t['nn'] = nn(t['n'])

con = duckdb.connect()
con.execute("SET memory_limit='1800MB'; SET threads=2; SET temp_directory='/workspace/tmp/duckp2'")
os.makedirs('/workspace/tmp/duckp2', exist_ok=True)
con.execute("CREATE TABLE tg(tid INT, nn VARCHAR, lat DOUBLE, lon DOUBLE)")
con.executemany("INSERT INTO tg VALUES (?,?,?,?)", [(t['tid'], t['nn'], t['lat'], t['lon']) for t in tg])

con.execute("""CREATE TABLE dc AS
SELECT regexp_replace(lower(coalesce(nullif(name_full,''),name)),'[^0-9a-z가-힣]','','g') nn,
 try_cast(lat AS DOUBLE) lat, try_cast(lng AS DOUBLE) lon, name, name_full,
 coalesce(addr,'') addr, coalesce(road_addr,'') road, coalesce(sigungu,'') sg, coalesce(dong,'') dong,
 image, coalesce(review_cnt,0) rc
FROM '/workspace/diningcode_full_db/data/diningcode_all.parquet'
WHERE image IS NOT NULL AND image<>'' AND try_cast(lat AS DOUBLE) IS NOT NULL""")

con.execute("""CREATE TABLE kk AS
SELECT regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn, lat, lon, name, dong, img
FROM '/workspace/fnb-curator/work/kakao_img.parquet'
WHERE lon<>0 AND img LIKE '%t1.kakaocdn.net%'""")

def run(tbl, imgcol, addrcols):
    q = f"""SELECT t.tid, s.{imgcol}, {addrcols}, sqrt(pow((t.lat-s.lat)*111320,2)+pow((t.lon-s.lon)*88300,2)) d
            FROM tg t JOIN {tbl} s ON s.nn=t.nn
            WHERE abs(s.lat-t.lat)<0.0016 AND abs(s.lon-t.lon)<0.0016 ORDER BY t.tid, d"""
    return con.execute(q).fetchall()

plan = {}
picked_dc = 0
rows = run('dc', 'image', "s.name, s.addr, s.road, s.sg, s.dong, s.rc")
best = {}
for tid, img, name, addr, road, sg, dong, rc, d in rows:
    if d > 150: continue
    t = tg[tid]
    myt = toks(t['addr']) | {t['sg'], t['dong']}
    ct = toks(addr) | toks(road) | {sg, dong}
    shared = myt & ct
    # 구/시군구·동·도로명 중 최소 1개 일치해야 인정 (동명만 겹치는 오매칭 방지: 2자 이상 토큰만)
    shared = {x for x in shared if len(x) >= 2}
    if not shared: continue
    cur = best.get(tid)
    score = (0 if any(x.endswith(('구', '군', '시')) for x in shared) else 1, d)
    if cur is None or score < cur[0]:
        best[tid] = (score, dict(tid=tid, kind='dc', img=img, dist=round(d, 1), shared=sorted(shared)[:3],
                                 src_name=name, addr=addr or road, rc=int(rc)))
plan.update({k: v[1] for k, v in best.items()})
print('dc', len(plan))

rows = run('kk', 'img', "s.name, '' , '', '', s.dong, 0")
best = {}
for tid, img, name, addr, road, sg, dong, rc, d in rows:
    if d > 150: continue
    t = tg[tid]
    if dong and t['dong'] and dong != t['dong']:
        continue
    cur = best.get(tid)
    if cur is None or d < cur[0]:
        best[tid] = (d, dict(tid=tid, kind='kk', img=img, dist=round(d, 1), shared=[dong],
                             src_name=name, addr='', rc=0))
added = 0
for tid, v in best.items():
    if tid not in plan:
        plan[tid] = v[1]; added += 1
print('kk +', added)

# 네이버 플레이스
nvm = {m['tid']: m for m in json.load(open(f'{ROOT}/work/photo_matches.json'))}
addn = 0
for tid, m in nvm.items():
    if tid not in plan:
        plan[tid] = dict(tid=tid, kind='nv', pid=m['pid'], dist=m['dist'], shared=m['shared'],
                         src_name=m['nav_name'], addr=m['nav_road'] or m['nav_full'], rc=0)
        addn += 1
print('naver +', addn)
print('total planned', len(plan), 'of', len(tg))
json.dump([plan[k] for k in sorted(plan)], open(f'{ROOT}/work/photo_plan.json', 'w'), ensure_ascii=False)
from collections import Counter
print(Counter(v['kind'] for v in plan.values()))
