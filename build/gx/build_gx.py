# -*- coding: utf-8 -*-
"""Build the Greater China (CN / HK·MO / TW) datasets for the F&B curation site.

Record array format (same as the Japan mode in index.html):
  [name, genre_idx, town_label, lat, lng, rating, reviews, price_bucket, pop, sens,
   flags, 0, '', address, img, cover, '', reserve_url, extra]

flags: bit0 book, bit1 wait, bit2 franchise, 8-10 michelin (2=bib,3=1★,4=2★,5=3★),
       11-12 award (1..3 = 흑진주 1~3钻 / 오픈라이스), 13-15 source count
"""
import os, json, math, re
import pandas as pd
import numpy as np

SRC = '/workspace/greater_china_fnb_db/data'
OUT = '/workspace/fnb-curator/data'

GENRES = ['광둥·딤섬', '사천·후난', '상하이·장난', '베이징·북방', '차오조우·민난', '화이양·장쑤',
          '스시·일식', '프렌치·이탈리안', '아시안·에스닉', '훠궈·양궈', '고기·구이',
          '타이완·분식', '카페·디저트', '해산물', '채식', '기타']
GENRES_ZH = ['粵菜·點心', '川湘菜', '本幫·江南', '京菜·北方', '潮汕·閩菜', '淮揚·蘇菜',
             '壽司·日料', '法餐·義餐', '亞洲·異國', '火鍋', '燒肉·烤肉',
             '台菜·小吃', '咖啡·甜點', '海鮮', '素食', '其他']

CUISINE_RULES = [
 (0, ['광둥', '딤섬', '粵', '粤', '광둥로스트', '순더', 'cantonese', 'dim sum']),
 (1, ['쓰촨', '사천', '후난', '호남', '후베이', '윈난', '장시', '湖南', '湖北', '雲南', '江西', '川', '湘', '마라', '麻辣']),
 (2, ['상하이', '장난', '저장', '항저우', '닝보', '쑤저우', '타이저우', '원저우', '우시', '신판', '후이', '본방', '本幫', '上海', '杭幫', '浙江', '江南', '상하이향토']),
 (3, ['베이징', '북방', '둥베이', '톈진', '랴오닝', '산시', '長安', '北京', '官府', '산둥', '山东', '魯', '루요리', '東北', '天津', '陝西']),
 (4, ['차오저우', '차오조우', '민난', '푸젠', '潮', '闽', '閩', '산터우', '厦', '福']),
 (5, ['화이양', '장쑤', '양저우', '淮揚', '淮扬', '蘇']),
 (6, ['일식', '스시', '스시야', '라멘', '이자카야', '야키토리', '꼬치', '덴푸라', '寿司', '壽司', '日式', '日本', '和食', '天ぷら', '焼']),
 (7, ['프렌치', '프랑스', '이탈리아', '이탈리안', '서양', '스테이크', '유러피언', '이노베이티브', '컨템포러리', '창작', '모던', '스페인', '노르딕', '퓨전', '스페셜티', '프rench', 'French', 'Italian', '西餐']),
 (8, ['아시안', '인도', '태국', '베트남', '한식', '라틴', '멕시칸', '아랍', '터키', '에스닉']),
 (9, ['훠궈', '火鍋', '火锅', '샤브', '양궈']),
 (10, ['고기', '구이', '바베큐', '야키니쿠', '燒肉', '烧肉', '烤肉', '串']),
 (11, ['타이완', '대만', '분식', '小吃', '台菜', '牛肉麵', '牛肉面', '魯肉飯', '卤肉饭', '麵', '面', '餃', '饺', '粥', '湯', '汤', '丼', '肉粽', '滷', '卤']),
 (12, ['카페', '디저트', '커피', '베이커리', '咖啡', '甜點', '甜点', '冰', '茶', '蛋糕', '麵包', '面包']),
 (13, ['해산물', '海鮮', '海鲜', '게', '蟹', '조개']),
 (14, ['베지', '채식', '비건', '素', 'vegetarian']),
]
BAD_GENRE = {'', '음식점', '스페셜티', 'None', 'nan'}

def genre_idx(cuisine_ko, name_zh, cuisine_raw=''):
    txt = ' '.join([str(cuisine_ko or ''), str(cuisine_raw or '')])
    if txt.strip() not in BAD_GENRE:
        for idx, kws in CUISINE_RULES:
            for k in kws:
                if k.lower() in txt.lower():
                    return idx
    nm = str(name_zh or '')
    for idx, kws in CUISINE_RULES:
        for k in kws:
            if k in nm:
                return idx
    return 15

def price_bucket(p):
    p = str(p or '').strip()
    if not p or p.lower() == 'nan':
        return 0
    m = re.match(r'^\$([0-9]+)-([0-9]+)$', p)
    if m:
        v = (int(m.group(1)) + int(m.group(2))) / 2
        return 1 if v <= 100 else 2 if v <= 200 else 3 if v <= 400 else 4
    n = p.count('$')
    return max(0, min(4, n))

def award_bits(tier):
    """-> (michelin bits, award tier 0..3)"""
    t = str(tier or '')
    mi = 0
    if '미쉐린' in t:
        if '3스타' in t or '3★' in t:
            mi = 5
        elif '2스타' in t or '2★' in t:
            mi = 4
        elif '1스타' in t or '1★' in t:
            mi = 3
        else:
            mi = 3
    aw = 0
    m = re.search(r'흑진주\s*([123])钻', t)
    if m:
        aw = int(m.group(1))
    elif '오픈라이스' in t:
        aw = 1
    return mi, aw

def num(v):
    try:
        f = float(v)
        if math.isnan(f):
            return None
        return f
    except Exception:
        return None

def build(track, out_key, city_field='region_lv2_ko'):
    df = pd.read_parquet(os.path.join(SRC, f'{track}.parquet'))
    recs = []
    for _, r in df.iterrows():
        d = r.to_dict()
        zh = str(d.get('name_local') or '').strip()
        ko = str(d.get('name_ko') or '').strip()
        en = str(d.get('name_en') or '').strip()
        nzh = str(d.get('name_zh') or '').strip()
        if not re.search(r'[\u4e00-\u9fff]', zh) and nzh:
            zh = nzh
        name = ko or zh or en
        if not name:
            continue
        g = genre_idx(d.get('cuisine_ko'), zh or nzh, d.get('cuisine_raw'))
        town = str(d.get('region_lv3') or '').strip() or str(d.get('region_lv2_ko') or '').strip()
        lat, lng = num(d.get('lat')), num(d.get('lng'))
        gr, gv = num(d.get('google_rating')), num(d.get('google_reviews'))
        ok = bool(d.get('gm_ok'))
        rating = gr if (ok and gr) else (num(d.get('rating')) or 0)
        reviews = gv if (ok and gv) else (num(d.get('reviews')) or 0)
        if rating and rating > 5.2:
            rating = round(rating / 2, 2)
        bucket = price_bucket(d.get('price_range'))
        mi, aw = award_bits(d.get('award_tier'))
        sens = min(100, 34 + mi * 9 + aw * 7 + min(18, math.log10(1 + (reviews or 0)) * 7))
        pop = min(100, 8 + math.log10(1 + (reviews or 0)) * 22) if reviews else 6
        src_n = 3 if d.get('source') == 'michelin' else 2 if d.get('source') == 'blackpearl' else 1
        flags = (0 & 1) | (0 << 1) | (0 << 2) | (int(mi) << 8) | (int(aw) << 11) | (min(3, src_n) << 13)
        photo = str(d.get('photo_url') or '').strip()
        addr = str(d.get('address') or '').strip() or str(d.get('google_address') or '').strip()
        extra = {}
        if zh and zh != name:
            extra['j'] = zh
        if en and en != name and en != zh:
            extra['e'] = en
        lv2 = str(d.get('region_lv2_ko') or '').strip()
        lv2z = str(d.get('region_lv2_zh') or '').strip()
        lv1 = str(d.get('region_lv1_ko') or '').strip()
        lv1z = str(d.get('region_lv1_zh') or '').strip()
        if lv1:
            extra['l1'] = lv1
        if lv2:
            extra['l2'] = lv2
            extra['w'] = lv2
        if lv2z:
            extra['wj'] = lv2z
        if town:
            extra['t'] = town
        cu = str(d.get('cuisine_ko') or '').strip()
        if cu and cu not in ('음식점', 'nan'):
            extra['g'] = cu
        gp = str(d.get('google_phone') or '').strip()
        if gp:
            extra['p'] = gp
        gh = str(d.get('google_hours') or '').strip()
        if gh:
            extra['h'] = gh[:220]
        if d.get('google_website'):
            extra['web'] = str(d['google_website'])[:200]
        if d.get('maps_url'):
            extra['gm'] = str(d['maps_url'])
        if d.get('gm_name') and str(d['gm_name']) != name:
            extra['gn'] = str(d['gm_name'])
        extra['n'] = src_n
        at = str(d.get('award_tier') or '').strip()
        if at and at != 'nan':
            extra['aw'] = at
        ax = str(d.get('url') or '').strip()
        if ax:
            extra['u'] = ax
        rec = [name, g, town, (round(lat, 5) if lat else None), (round(lng, 5) if lng else None),
               round(rating, 2) if rating else 0, int(reviews or 0), bucket,
               round(pop, 1), round(sens, 1), flags, 0, '', addr, photo, photo, '', '', extra]
        recs.append({'lv1': lv1, 'lv1zh': lv1z,
                     'lv2': lv2, 'lv2zh': lv2z, 'rec': rec, 'mi': mi, 'aw': aw,
                     'rating': rec[5], 'reviews': rec[6], 'sens': rec[9], 'photo': bool(photo),
                     'lat': lat, 'lng': lng})

    # ---- regions
    from collections import defaultdict
    reg = defaultdict(lambda: {'n': 0, 'la': [], 'lo': [], 'subs': defaultdict(list), 'zh': ''})
    for x in recs:
        k = x['lv1'] or '기타'
        r = reg[k]
        r['n'] += 1
        r['zh'] = r['zh'] or x['lv1zh']
        if x['lat']:
            r['la'].append(x['lat'])
            r['lo'].append(x['lng'])
        s = x['lv2'] or '시 전체'
        r['subs'][s].append(x)
    regions = []
    for k, r in sorted(reg.items(), key=lambda kv: -kv[1]['n']):
        subs = []
        for s, items in sorted(r['subs'].items(), key=lambda kv: -len(kv[1])):
            la = [i['lat'] for i in items if i['lat']]
            lo = [i['lng'] for i in items if i['lng']]
            subs.append({'ko': s, 'zh': items[0]['lv2zh'], 'n': len(items),
                         'la': round(sum(la) / len(la), 4) if la else 0,
                         'lo': round(sum(lo) / len(lo), 4) if lo else 0})
        regions.append({'ko': k, 'zh': r['zh'], 'n': r['n'],
                        'la': round(sum(r['la']) / len(r['la']), 4) if r['la'] else 0,
                        'lo': round(sum(r['lo']) / len(r['lo']), 4) if r['lo'] else 0,
                        'regions': subs})
    index = {'generated': '2026-12-01', 'total': len(recs),
             'blackpearl': sum(1 for x in recs if x['aw'] > 0),
             'onepick': sum(1 for x in recs if x['rec'][18].get('aw','').startswith('원픽') or x['rec'][18].get('aw','') == '원픽(릴스·쇼츠)'),
             'michelin': sum(1 for x in recs if x['mi'] >= 3),
             'awards': sum(1 for x in recs if x['mi'] >= 3 or x['aw'] > 0),
             'photos': sum(1 for x in recs if x['photo']),
             'geocoded': sum(1 for x in recs if x['lat']),
             'regions': regions}
    # ---- featured
    def score(x):
        return x['sens'] + (x['reviews'] or 0) ** 0.35
    feat = sorted(recs, key=lambda x: -score(x))
    limit = {'cn': 405, 'hk': 175, 'tw': 400}[out_key]
    feat = [x['rec'] for x in feat[:limit]]
    outdir = os.path.join(OUT, out_key)
    os.makedirs(outdir, exist_ok=True)
    json.dump(index, open(os.path.join(outdir, 'index.json'), 'w'), ensure_ascii=False)
    json.dump(feat, open(os.path.join(outdir, 'featured.json'), 'w'), ensure_ascii=False)
    json.dump([x['rec'] for x in recs], open(os.path.join(outdir, 'places.json'), 'w'), ensure_ascii=False)
    print(out_key, 'records', len(recs), 'regions', len(regions),
          'photos', index['photos'], 'geo', index['geocoded'],
          'size places.json', round(os.path.getsize(os.path.join(outdir, 'places.json')) / 1024), 'KB')

if __name__ == '__main__':
    build('china_mainland', 'cn')
    build('hk_macau', 'hk')
    build('taiwan', 'tw')
