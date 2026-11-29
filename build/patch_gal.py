import duckdb, json
con = duckdb.connect()
rows = con.execute("select rk, dcimg, kkimg from '/workspace/fnb-curator/work/img_final.parquet' where isfeat=1").fetchall()
feat = json.load(open('/workspace/fnb-curator/data/featured.json'))
n = 0
for rk, dc, kk in rows:
    f = feat[rk]
    if dc and kk and kk not in (f.get('img'), f.get('ib')):
        f['gal'] = [kk]
        n += 1
json.dump(feat, open('/workspace/fnb-curator/data/featured.json', 'w', encoding='utf-8'),
          ensure_ascii=False, separators=(',', ':'))
print('gal added', n)
