import json, glob, duckdb, os
con = duckdb.connect()
con.execute("SET memory_limit='900MB'; SET threads=2; SET temp_directory='/workspace/tmp/duck3'")
os.makedirs('/workspace/tmp/duck3', exist_ok=True)
out = '/workspace/fnb-curator/work/kakao_img.parquet'
rows = []
for fn in sorted(glob.glob('/workspace/kakaomap_food_db/raw/items_food_*.jsonl')):
    n = 0
    with open(fn) as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            img = o.get('img') or ''
            if not img:
                continue
            rows.append((str(o.get('confirmid')), o.get('name') or '', o.get('dong') or '',
                         float(o.get('lat') or 0), float(o.get('lon') or 0), img))
            n += 1
    print(fn, n, flush=True)
print('rows', len(rows))
con.execute("CREATE TABLE t(cid VARCHAR, name VARCHAR, dong VARCHAR, lat DOUBLE, lon DOUBLE, img VARCHAR)")
con.executemany("INSERT INTO t VALUES (?,?,?,?,?,?)", rows)
con.execute(f"COPY t TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
print('written', con.execute(f"select count(*) from '{out}'").fetchone())
