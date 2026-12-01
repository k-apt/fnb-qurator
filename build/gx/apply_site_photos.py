"""웹사이트 og:image 결과를 웹 데이터에 반영."""
import json, os
import pandas as pd

BASE = '/workspace/greater_china_fnb_db'
WEB = '/workspace/fnb-curator/data'
SRC = '/workspace/fnb-curator/build/gx/website_photos.json'

photos = json.load(open(SRC))
out = {}
for track, webdir in (('china_mainland', 'cn'), ('taiwan', 'tw'), ('hk_macau', 'hk')):
    if track not in photos:
        continue
    df = pd.read_parquet(os.path.join(BASE, 'data/%s.parquet' % track))
    web = json.load(open(os.path.join(WEB, webdir, 'places.json')))
    featured = json.load(open(os.path.join(WEB, webdir, 'featured.json')))
    bykey = {}
    for r in web:
        bykey[(None if r[3] is None else round(r[3], 4), None if r[4] is None else round(r[4], 4), r[0])] = r
    added = 0
    for row in df.itertuples(index=False):
        r = row._asdict()
        uid = r.get('place_uid')
        img = photos[track].get(uid)
        if not img:
            continue
        lat = None if pd.isna(r.get('lat')) else round(float(r['lat']), 4)
        lng = None if pd.isna(r.get('lng')) else round(float(r['lng']), 4)
        name = r.get('name_ko') or r.get('name_local') or r.get('name_en') or ''
        rec = bykey.get((lat, lng, name))
        if rec is None:
            continue
        if rec[14]:
            continue
        rec[14] = img
        rec[15] = img
        added += 1
    fadd = 0
    for fr in featured:
        if fr[14]:
            continue
        k = (None if fr[3] is None else round(fr[3], 4), None if fr[4] is None else round(fr[4], 4), fr[0])
        src = bykey.get(k)
        if src and src[14]:
            fr[14] = src[14]; fr[15] = src[15]
            fadd += 1
    json.dump(web, open(os.path.join(WEB, webdir, 'places.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump(featured, open(os.path.join(WEB, webdir, 'featured.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    total = sum(1 for x in web if x[14])
    out[webdir] = {'added': added, 'featured_added': fadd, 'total_with_photo': total, 'of': len(web)}
    print(webdir, out[webdir])

json.dump(out, open('/workspace/fnb-curator/build/gx/website_photo_apply.json', 'w'), ensure_ascii=False, indent=1)
