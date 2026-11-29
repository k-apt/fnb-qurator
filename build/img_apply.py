import duckdb, json, glob, os, re, sys

K = 200
pat = sys.argv[1] if len(sys.argv) > 1 else '/workspace/fnb-curator/data/s*.json'
con = duckdb.connect()
con.execute("SET memory_limit='1200MB'; SET threads=2; SET temp_directory='/workspace/tmp/duck3'")

files = sorted(p for p in glob.glob(pat) if re.match(r's\d+\.json$', os.path.basename(p)))
recs = []
for p in files:
    key = os.path.basename(p)[:-5]
    arr = json.load(open(p))
    for i, r in enumerate(arr[:K]):
        recs.append((key, i, r[0].replace("'", "''"), r[3], r[4]))
print('targets', len(recs), 'files', len(files), flush=True)

con.execute("CREATE TABLE tg(key VARCHAR, rk INT, name VARCHAR, lat DOUBLE, lon DOUBLE)")
con.executemany("INSERT INTO tg VALUES (?,?,?,?,?)", recs)
con.execute("CREATE TABLE t2 AS SELECT *, regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn FROM tg")
con.execute("""
CREATE TABLE dc AS SELECT regexp_replace(lower(coalesce(nullif(name_full,''),name)),'[^0-9a-z가-힣]','','g') nn,
 try_cast(lat AS DOUBLE) lat, try_cast(lng AS DOUBLE) lon, image
FROM read_parquet('/workspace/diningcode_full_db/data/diningcode_all.parquet') WHERE image IS NOT NULL AND image<>''
""")
con.execute("""
CREATE TABLE kk AS SELECT regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn, lat, lon, img
FROM read_parquet('/workspace/fnb-curator/work/kakao_img.parquet') WHERE lon<>0 AND img LIKE '%t1.kakaocdn.net%'
""")
con.execute("""CREATE TABLE mdc AS SELECT t.key, t.rk, d.image,
  (abs(t.lat-d.lat)*111320)^2+(abs(t.lon-d.lon)*88300)^2 d2
 FROM t2 t JOIN dc d ON d.nn=t.nn AND abs(d.lat-t.lat)<0.002 AND abs(d.lon-t.lon)<0.002""")
con.execute("CREATE TABLE dcb AS SELECT key, rk, image FROM (SELECT *, row_number() OVER (PARTITION BY key, rk ORDER BY d2) rn FROM mdc) WHERE rn=1")
con.execute("""CREATE TABLE mkk AS SELECT t.key, t.rk, k.img,
  (abs(t.lat-k.lat)*111320)^2+(abs(t.lon-k.lon)*88300)^2 d2
 FROM t2 t JOIN kk k ON k.nn=t.nn AND abs(k.lat-t.lat)<0.002 AND abs(k.lon-t.lon)<0.002""")
con.execute("CREATE TABLE kkb AS SELECT key, rk, img FROM (SELECT *, row_number() OVER (PARTITION BY key, rk ORDER BY d2) rn FROM mkk) WHERE rn=1")
con.execute("""CREATE TABLE out AS SELECT t.key, t.rk, b.image dcimg, k.img kkimg
 FROM t2 t LEFT JOIN dcb b ON b.key=t.key AND b.rk=t.rk LEFT JOIN kkb k ON k.key=t.key AND k.rk=t.rk""")
rows = con.execute("select key, rk, dcimg, kkimg from out").fetchall()
print('matched', sum(1 for r in rows if r[2] or r[3]), 'of', len(rows))

bykey = {}
for key, rk, dc, kk in rows:
    if dc:
        bykey.setdefault(key, {})[rk] = (dc, re.sub(r'/300_300_', '/', dc))
    elif kk:
        bykey.setdefault(key, {})[rk] = (kk, kk)
n = 0
for p in files:
    key = os.path.basename(p)[:-5]
    m = bykey.get(key)
    if not m:
        continue
    arr = json.load(open(p))
    for i, r in enumerate(arr):
        im = m.get(i)
        if im:
            while len(r) < 14:
                r.append('')
            r[14:16] = list(im)
            n += 1
    json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('patched', n)
