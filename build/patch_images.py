import duckdb, json, glob, os, re, shutil
con = duckdb.connect()
rows = con.execute("select key, rk, dcimg, kkimg from '/workspace/fnb-curator/work/img_final.parquet'").fetchall()

def make(dc, kk):
    """return (thumb, cover) or None"""
    if dc:
        orig = re.sub(r'/300_300_', '/', dc)
        return dc, orig
    if kk:
        return kk, kk
    return None

imgs = {}
for key, rk, dc, kk in rows:
    m = make(dc, kk)
    if m:
        imgs[(key, rk)] = m

stats = {'chunk_records': 0, 'chunk_imgs': 0, 'feat': 0, 'feat_imgs': 0, 'files': 0}
onlykk = 0
for key, rk, dc, kk in rows:
    if not dc and kk:
        onlykk += 1

feat = json.load(open('/workspace/fnb-curator/data/featured.json'))
for i, f in enumerate(feat):
    m = imgs.get(('FEAT', i))
    stats['feat'] += 1
    if m:
        f['img'], f['ib'] = m
        stats['feat_imgs'] += 1
json.dump(feat, open('/workspace/fnb-curator/data/featured.json', 'w', encoding='utf-8'),
          ensure_ascii=False, separators=(',', ':'))

for p in sorted(glob.glob('/workspace/fnb-curator/data/r*.json')):
    rid = os.path.basename(p)[:-5]
    arr = json.load(open(p))
    n = 0
    for i, r in enumerate(arr):
        stats['chunk_records'] += 1
        m = imgs.get((rid, i))
        if m:
            while len(r) < 14:
                r.append('')
            r[14:16] = list(m)
            n += 1
    stats['chunk_imgs'] += n
    json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    stats['files'] += 1

print(stats, 'only-kakao', onlykk)
print('total size data/', round(sum(os.path.getsize(f) for f in glob.glob('/workspace/fnb-curator/data/*.json')) / 1e6, 1), 'MB')
