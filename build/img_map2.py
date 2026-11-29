import duckdb, json, os, glob
con = duckdb.connect()
con.execute("SET memory_limit='1200MB'; SET threads=2; SET temp_directory='/workspace/tmp/duck3'")

K = 200
recs = []
feat = json.load(open('/workspace/fnb-curator/data/featured.json'))
for i, f in enumerate(feat):
    recs.append(('FEAT', i, 1, f['n'].replace("'", "''"), f['lat'], f['lon']))
for p in sorted(glob.glob('/workspace/fnb-curator/data/r*.json')):
    rid = os.path.basename(p)[:-5]
    arr = json.load(open(p))
    for i, r in enumerate(arr[:K]):
        recs.append((rid, i, 0, r[0].replace("'", "''"), r[3], r[4]))
print('targets', len(recs), flush=True)

con.execute("CREATE TABLE tg(key VARCHAR, rk INT, isfeat INT, name VARCHAR, lat DOUBLE, lon DOUBLE)")
con.executemany("INSERT INTO tg VALUES (?,?,?,?,?,?)", recs)
con.execute("CREATE TABLE t2 AS SELECT *, regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn FROM tg")

con.execute("""
CREATE TABLE dc AS SELECT v_rid, regexp_replace(lower(coalesce(nullif(name_full,''),name)),'[^0-9a-z가-힣]','','g') nn,
 try_cast(lat AS DOUBLE) lat, try_cast(lng AS DOUBLE) lon, image
FROM read_parquet('/workspace/diningcode_full_db/data/diningcode_all.parquet') WHERE image IS NOT NULL AND image<>''
""")
con.execute("""
CREATE TABLE kk AS SELECT cid, regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn, lat, lon, img
FROM read_parquet('/workspace/fnb-curator/work/kakao_img.parquet')
WHERE lon<>0 AND img LIKE '%t1.kakaocdn.net%'
""")
con.execute("""CREATE TABLE mdc AS SELECT t.key, t.rk, d.image,
  (abs(t.lat-d.lat)*111320)^2+(abs(t.lon-d.lon)*88300)^2 d2
 FROM t2 t JOIN dc d ON d.nn=t.nn AND abs(d.lat-t.lat)<0.002 AND abs(d.lon-t.lon)<0.002""")
con.execute("CREATE TABLE dcb AS SELECT key, rk, arg_min(image,d2) dcimg, min(d2) dcd FROM mdc GROUP BY 1,2")
con.execute("""CREATE TABLE mkk AS SELECT t.key, t.rk, k.img,
  (abs(t.lat-k.lat)*111320)^2+(abs(t.lon-k.lon)*88300)^2 d2
 FROM t2 t JOIN kk k ON k.nn=t.nn AND abs(k.lat-t.lat)<0.002 AND abs(k.lon-t.lon)<0.002""")
con.execute("CREATE TABLE kkb AS SELECT key, rk, arg_min(img,d2) kkimg, min(d2) kkd FROM mkk GROUP BY 1,2")

con.execute("""
CREATE TABLE out AS
SELECT t.key, t.rk, t.isfeat, t.name,
  coalesce(b.dcimg, k.kkimg) AS src_img,
  b.dcimg, k.kkimg,
  coalesce(sqrt(b.dcd), sqrt(k.kkd)) AS dist,
  CASE WHEN b.dcimg IS NOT NULL THEN 'diningcode' ELSE 'kakao' END AS src
FROM t2 t LEFT JOIN dcb b ON b.key=t.key AND b.rk=t.rk LEFT JOIN kkb k ON k.key=t.key AND k.rk=t.rk
""")
con.execute("COPY out TO '/workspace/fnb-curator/work/img_final.parquet' (FORMAT PARQUET)")
print(con.execute("""select isfeat, count(*) n, count(src_img) has from out group by 1""").fetchall())
print(con.execute("select count(*) from out where dist>150").fetchone())
