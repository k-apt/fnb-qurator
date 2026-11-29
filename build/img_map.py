import duckdb, json, os
con = duckdb.connect()
con.execute("SET memory_limit='1000MB'; SET threads=2; SET temp_directory='/workspace/tmp/duck3'")

# targets with rid + rank so we can write back into chunks
import glob, re
idx = json.load(open('/workspace/fnb-curator/data/index.json'))
rid_sg = {r['id']: (s['name'], r['sg']) for s in idx['sidos'] for r in s['regions']}
K = 50
recs = []
feat = json.load(open('/workspace/fnb-curator/data/featured.json'))
for i, f in enumerate(feat):
    recs.append(('FEAT', i, 0, f['n'].replace("'", "''"), f['lat'], f['lon'], f.get('menu', '').replace("'", "''")))
for p in sorted(glob.glob('/workspace/fnb-curator/data/r*.json')):
    rid = os.path.basename(p)[:-5]
    arr = json.load(open(p))
    for i, r in enumerate(arr[:K]):
        recs.append((rid, i, 1, r[0].replace("'", "''"), r[3], r[4], (r[12] or '').replace("'", "''")))
print('targets', len(recs))

con.execute("CREATE TABLE tg(key VARCHAR, rk INT, isfeat INT, name VARCHAR, lat DOUBLE, lon DOUBLE, menu VARCHAR)")
con.executemany("INSERT INTO tg VALUES (?,?,?,?,?,?,?)", recs)
con.execute("""CREATE TABLE t2 AS SELECT *, regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn FROM tg""")

con.execute("""
CREATE TABLE dc AS SELECT v_rid, regexp_replace(lower(coalesce(nullif(name_full,''),name)),'[^0-9a-z가-힣]','','g') nn,
 try_cast(lat AS DOUBLE) lat, try_cast(lng AS DOUBLE) lon, image
FROM read_parquet('/workspace/diningcode_full_db/data/diningcode_all.parquet') WHERE image IS NOT NULL AND image<>''
""")
con.execute("""
CREATE TABLE kk AS SELECT cid, regexp_replace(lower(name),'[^0-9a-z가-힣]','','g') nn, lat, lon, img
FROM read_parquet('/workspace/fnb-curator/work/kakao_img.parquet') WHERE lon<>0
""")
print('dc', con.execute("select count(*) from dc").fetchone(), 'kk', con.execute("select count(*) from kk").fetchone())

con.execute("""CREATE TABLE mdc AS SELECT t.key, t.rk, d.v_rid, d.image,
  (abs(t.lat-d.lat)*111320)^2+(abs(t.lon-d.lon)*88300)^2 d2
 FROM t2 t JOIN dc d ON d.nn=t.nn AND abs(d.lat-t.lat)<0.002 AND abs(d.lon-t.lon)<0.002""")
con.execute("CREATE TABLE dcb AS SELECT key, rk, arg_min(image,d2) image, min(d2) d2 FROM mdc GROUP BY 1,2")
con.execute("""CREATE TABLE mkk AS SELECT t.key, t.rk, k.img,
  (abs(t.lat-k.lat)*111320)^2+(abs(t.lon-k.lon)*88300)^2 d2
 FROM t2 t JOIN kk k ON k.nn=t.nn AND abs(k.lat-t.lat)<0.002 AND abs(k.lon-t.lon)<0.002""")
con.execute("CREATE TABLE kkb AS SELECT key, rk, arg_min(img,d2) img, min(d2) d2 FROM mkk GROUP BY 1,2")

con.execute("""CREATE TABLE out AS SELECT t.key, t.rk, t.isfeat, t.name, t.lat, t.lon,
  b.image dcimg, sqrt(b.d2) dcdist, k.img kkimg, sqrt(k.d2) kkdist
 FROM t2 t LEFT JOIN dcb b ON b.key=t.key AND b.rk=t.rk LEFT JOIN kkb k ON k.key=t.key AND k.rk=t.rk""")
con.execute("COPY out TO '/workspace/fnb-curator/work/img_map.parquet' (FORMAT PARQUET)")
print(con.execute("""select isfeat, count(*) n,
 count(dcimg) dc, count(kkimg) kk, count(coalesce(dcimg,kkimg)) any_img
 from out group by 1""").fetchall())
print(con.execute("select count(*) from out where coalesce(dcimg,kkimg) is null").fetchone())
