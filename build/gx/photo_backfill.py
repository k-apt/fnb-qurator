"""중화권 웹 데이터 사진 보완 — 수집 원본(gmaps raw)의 photo_urls에서 회수.

- 이미 photo_url이 있는 행은 건드리지 않는다.
- gmaps raw의 후보 중 사진이 있는 후보(사진 수 많은 순)를 골라
  웹 레코드 r[14]/r[15]/r[16]에 채운다. (좌표·이름으로 대조)
"""
import json, glob, os, collections
import pandas as pd

BASE = '/workspace/greater_china_fnb_db'
WEB = '/workspace/fnb-curator/data'

# ---------------------------------------------------------------- raw photos
raw = {}
for f in glob.glob(os.path.join(BASE, 'raw/gmaps/*.json')):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    if not isinstance(d, dict):
        continue
    uid = d.get('place_uid')
    best = None
    for t in d.get('tries') or []:
        if not isinstance(t, dict):
            continue
        for c in (t.get('cands') or []):
            if not isinstance(c, dict):
                continue
            ph = [u for u in (c.get('photo_urls') or []) if isinstance(u, str) and u.startswith('http')]
            if ph and (best is None or len(ph) > len(best)):
                best = ph
    if best:
        raw[uid] = best

print('raw uids with photos', len(raw))

report = {}
for track, webdir in (('china_mainland', 'cn'), ('taiwan', 'tw'), ('hk_macau', 'hk')):
    df = pd.read_parquet(os.path.join(BASE, 'data/%s.parquet' % track))
    web = json.load(open(os.path.join(WEB, webdir, 'places.json')))
    bykey = {}
    for r in web:
        bykey[(round(r[3], 4) if r[3] is not None else None,
               round(r[4], 4) if r[4] is not None else None, r[0])] = r
    before = sum(1 for r in web if r[14])
    added = 0
    miss = 0
    for row in df.itertuples(index=False):
        r = row._asdict()
        if r.get('photo_url') not in (None, '', 'None'):
            continue
        uid = r.get('place_uid')
        ph = raw.get(uid)
        if not ph:
            miss += 1
            continue
        lat = None if pd.isna(r.get('lat')) else round(float(r['lat']), 4)
        lng = None if pd.isna(r.get('lng')) else round(float(r['lng']), 4)
        name = r.get('name_ko') or r.get('name_local') or r.get('name_en') or ''
        rec = bykey.get((lat, lng, name))
        if rec is None:
            # 좌표만으로 한 번 더
            for k, v in bykey.items():
                if k[0] == lat and k[1] == lng:
                    rec = v
                    break
        if rec is None:
            miss += 1
            continue
        if rec[14]:
            continue
        rec[14] = ph[0]
        rec[15] = ph[0]
        rec[16] = ph[1] if len(ph) > 1 else ''
        added += 1
    after = sum(1 for r in web if r[14])
    featured = json.load(open(os.path.join(WEB, webdir, 'featured.json')))
    fkeys = set((round(r[3], 4) if r[3] is not None else None,
                 round(r[4], 4) if r[4] is not None else None, r[0]) for r in web if r[14])
    fadded = 0
    for r in featured:
        if r[14]:
            continue
        k = (round(r[3], 4) if r[3] is not None else None,
             round(r[4], 4) if r[4] is not None else None, r[0])
        src = bykey.get(k)
        if src and src[14]:
            r[14] = src[14]; r[15] = src[15]; r[16] = src[16]
            fadded += 1
    json.dump(web, open(os.path.join(WEB, webdir, 'places.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump(featured, open(os.path.join(WEB, webdir, 'featured.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    idx_p = os.path.join(WEB, webdir, 'index.json')
    if os.path.exists(idx_p):
        idx = json.load(open(idx_p))
        if isinstance(idx, dict) and 'photos' in idx:
            idx['photos'] = after
            json.dump(idx, open(idx_p, 'w'), ensure_ascii=False, separators=(',', ':'))
    report[webdir] = {'before': before, 'after': after, 'added': added, 'no_raw_photo': miss, 'featured_added': fadded}
    print(webdir, report[webdir])

json.dump(report, open('/workspace/fnb-curator/build/gx/photo_backfill_report.json', 'w'), ensure_ascii=False, indent=1)
