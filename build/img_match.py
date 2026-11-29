import duckdb, json, glob, os, re, math
con = duckdb.connect()
con.execute("SET memory_limit='900MB'; SET threads=2; SET temp_directory='/workspace/tmp/duck2'")
os.makedirs('/workspace/tmp/duck2', exist_ok=True)

def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())

# ---- targets: featured + top K per region chunk ----
K = 50
CORE = {'성동구', '용산구', '중구', '강남구', '송파구', '마포구', '종로구'}
idx = json.load(open('/workspace/fnb-curator/data/index.json'))
rid_sg = {}
for s in idx['sidos']:
    for r in s['regions']:
        rid_sg[r['id']] = (s['name'], r['sg'])
targets = {}
feat = json.load(open('/workspace/fnb-curator/data/featured.json'))
for f in feat:
    key = (f['n'], round(f['lat'], 4), round(f['lon'], 4))
    targets[key] = {'n': f['n'], 'dong': f.get('dong', ''), 'lat': f['lat'], 'lon': f['lon'], 'feat': 1, 'pri': 2}
for p in sorted(glob.glob('/workspace/fnb-curator/data/r*.json')):
    rid = os.path.basename(p)[:-5]
    sido, sg = rid_sg.get(rid, ('', ''))
    pri = 1 if (sido == '서울' and sg in CORE) else 0
    arr = json.load(open(p))
    for r in arr[:K]:
        key = (r[0], round(r[3], 4), round(r[4], 4))
        if key not in targets:
            targets[key] = {'n': r[0], 'dong': r[2], 'lat': r[3], 'lon': r[4], 'feat': 0, 'pri': pri}
print('targets', len(targets))

rows = [{'tn': nn(t['n']), 'tname': t['n'], 'tlat': t['lat'], 'tlon': t['lon'],
         'dong': t['dong'], 'feat': t['feat'], 'pri': t['pri']} for t in targets.values()]
con.execute("CREATE TABLE tg AS SELECT * FROM (VALUES " + ",".join(
    "(%d,'%s',%f,%f,%f,%d)" % (i, r['tn'].replace("'", "''"), r['tlat'], r['tlon'], r['feat'], r['pri'])
    for i, r in enumerate(rows)) + ") t(tid,tn,tlat,tlon,feat,pri)")
con.execute("CREATE TABLE tinfo AS SELECT * FROM (VALUES " + ",".join(
    "(%d,'%s','%s')" % (i, rows[i]['tname'].replace("'", "''"), rows[i]['dong'].replace("'", "''"))
    for i in range(len(rows))) + ") t(tid,name,dong)")

con.execute("""
CREATE TABLE nav AS
SELECT place_id::VARCHAR pid, regexp_replace(lower(coalesce(식당명,'')),'[^0-9a-z가-힣]','','g') nn,
  try_cast(latitude AS DOUBLE) lat, try_cast(longitude AS DOUBLE) lon, 시군구 sg
FROM (SELECT *, try_cast(위도 AS DOUBLE) latitude, try_cast(경도 AS DOUBLE) longitude
      FROM read_parquet('/workspace/naver_place_db/data/naver_place_전국.parquet'))
WHERE latitude IS NOT NULL
""")
print('nav', con.execute("select count(*) from nav").fetchone())

# join by name and within ~200m
con.execute("""
CREATE TABLE m AS
SELECT t.tid, n.pid,
  (abs(t.tlat-n.lat)*111320)^2 + (abs(t.tlon-n.lon)*88300)^2 AS d2
FROM tg t JOIN nav n ON n.nn=t.tn AND abs(n.lat-t.tlat)<0.002 AND abs(n.lon-t.tlon)<0.002
""")
con.execute("""
CREATE TABLE best AS
SELECT tid, arg_min(pid, d2) pid, min(d2) d2 FROM m GROUP BY 1
""")
print('matched', con.execute("select count(*) from best where d2<40000").fetchone(),
      'total', len(rows))
con.execute("select count(*) from tg").fetchall()
con.execute("CREATE TABLE out AS SELECT t.tid, i.name, i.dong, t.tlat, t.tlon, t.feat, t.pri, b.pid, sqrt(b.d2) dist FROM tg t JOIN tinfo i USING(tid) LEFT JOIN best b USING(tid)")
con.execute("COPY out TO '/workspace/fnb-curator/work/img_targets.parquet' (FORMAT PARQUET)")
print(con.execute("select feat, count(*), count(pid) filter (where dist<200) from out group by 1").fetchall())
print(con.execute("select * from out where pid is null limit 5").fetchall())
