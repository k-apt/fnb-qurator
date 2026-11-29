"""타깃 → 네이버플레이스 place_id 매칭 (상호 정규화 일치 + 150m + 주소 토큰 교차 확인).

입력: work/photo_targets.json
출력: work/photo_matches.json  [{tkey, pid, dist, nav_name, nav_addr, img_cnt, ok}]
"""
import json, re, duckdb, os

ROOT = '/workspace/fnb-curator'
os.makedirs(f'{ROOT}/work', exist_ok=True)

def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())

targets = json.load(open(f'{ROOT}/work/photo_targets.json'))
for i, t in enumerate(targets):
    t['tid'] = i
    t['nn'] = nn(t['n'])

con = duckdb.connect()
con.execute("SET memory_limit='1500MB'; SET threads=2; SET temp_directory='/workspace/tmp/duckp'")
os.makedirs('/workspace/tmp/duckp', exist_ok=True)
con.execute("CREATE TABLE tg(tid INT, nn VARCHAR, n VARCHAR, lat DOUBLE, lon DOUBLE, sg VARCHAR, dong VARCHAR, addr VARCHAR)")
con.executemany("INSERT INTO tg VALUES (?,?,?,?,?,?,?,?)",
                [(t['tid'], t['nn'], t['n'], t['lat'], t['lon'], t['sg'], t['dong'], t['addr']) for t in targets])

con.execute("""
CREATE TABLE nav AS
SELECT place_id::VARCHAR pid, regexp_replace(lower(coalesce(식당명,'')),'[^0-9a-z가-힣]','','g') nn,
  식당명 name, try_cast(위도 AS DOUBLE) lat, try_cast(경도 AS DOUBLE) lon,
  coalesce(도로명주소,'') road, coalesce(전체주소,'') fulladdr, coalesce(시군구,'') sg,
  coalesce(동,'') dong, coalesce(이미지수,0) imgcnt, coalesce(별점,0) rating
FROM '/workspace/naver_place_db/data/naver_place_전국.parquet'
WHERE try_cast(위도 AS DOUBLE) IS NOT NULL
""")
print('nav', con.execute("select count(*) from nav").fetchone())

con.execute("""
CREATE TABLE cand AS
SELECT t.tid, n.pid, n.name, n.road, n.fulladdr, n.sg, n.dong, n.imgcnt, n.rating,
  sqrt(pow((t.lat-n.lat)*111320,2)+pow((t.lon-n.lon)*88300,2)) dist
FROM tg t JOIN nav n ON n.nn=t.nn
WHERE abs(n.lat-t.lat)<0.0016 AND abs(n.lon-t.lon)<0.0016 AND n.imgcnt>0
""")
print('cand rows', con.execute("select count(*) from cand").fetchone())

rows = con.execute("""SELECT tid,pid,name,road,fulladdr,sg,dong,imgcnt,rating,dist FROM cand ORDER BY tid,dist""").fetchall()

def toks(s):
    return set(x for x in re.split(r'[\s,()]+', s or '') if len(x) >= 2)

out = []
by_t = {}
for tid, pid, name, road, fulladdr, sg, dong, imgcnt, rating, dist in rows:
    by_t.setdefault(tid, []).append(dict(pid=pid, name=name, road=road, full=fulladdr, sg=sg, dong=dong,
                                         imgcnt=imgcnt, rating=float(rating or 0), dist=float(dist)))

for t in targets:
    cands = by_t.get(t['tid'], [])
    best = None
    myt = toks(t['addr']) | {t['sg'], t['dong']}
    for c in cands:
        if c['dist'] > 150:
            continue
        ct = toks(c['road']) | toks(c['full']) | {c['sg'], c['dong']}
        shared = myt & ct
        # 구/시군구 또는 동 또는 도로명 하나라도 겹쳐야 함
        if not shared:
            continue
        c['shared'] = sorted(shared)[:3]
        if best is None or c['dist'] < best['dist']:
            best = c
    if best:
        out.append(dict(tid=t['tid'], pid=best['pid'], dist=round(best['dist'], 1), nav_name=best['name'],
                        nav_road=best['road'], nav_full=best['full'], nav_sg=best['sg'], nav_dong=best['dong'],
                        imgcnt=best['imgcnt'], shared=best['shared'], n=t['n'], sg=t['sg'], dong=t['dong'],
                        addr=t['addr'], pri=t['pri'], src=t['src'], idx=t['idx']))

print('matched', len(out), 'of', len(targets))
json.dump(out, open(f'{ROOT}/work/photo_matches.json', 'w'), ensure_ascii=False)
from collections import Counter
print(Counter(o['pri'] for o in out))
print(Counter(round(o['dist'] / 10) * 10 for o in out).most_common(8))
