"""3차(2차 연장) 타깃: 7대 권역 사진 미보유 801~1000위."""
import json, glob, os, re, sys

ROOT = '/workspace/fnb-curator'
CORE = ['성동구', '용산구', '중구', '강남구', '송파구', '마포구', '종로구']
SKIP_SG = {'기타', '강남구 압구', '봉구'}
RANK_FROM = int(os.environ.get('RANK_FROM', '800'))
CORE_PER = int(os.environ.get('CORE_PER', '200'))

idx = json.load(open(f'{ROOT}/data/index.json'))
rid = {}
for s in idx['sidos']:
    for r in s['regions']:
        rid[r['id']] = (s['name'], r['sg'])


def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())


targets, seen = [], set()
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    key = os.path.basename(p)[:-5]
    sd, sg = rid.get(key, ('', ''))
    if sd != '서울' or sg not in CORE:
        continue
    arr = json.load(open(p))
    missed = 0
    for i, r in enumerate(arr):
        if len(r) >= 15 and r[14]:
            continue
        missed += 1
        if RANK_FROM < missed <= RANK_FROM + CORE_PER:
            k = (nn(r[0]), round(r[3], 4), round(r[4], 4))
            if k in seen:
                continue
            seen.add(k)
            targets.append(dict(src=key, idx=i, n=r[0], sido=sd, sg=sg, dong=r[2], lat=r[3], lon=r[4],
                                addr=r[13] if len(r) > 13 else '', sens=r[9] or 0, rc=r[6] or 0,
                                rank=missed, pri='core'))
json.dump(targets, open(f'{ROOT}/work/pt3_targets.json', 'w'), ensure_ascii=False)
from collections import Counter
print('targets', len(targets), Counter(t['sg'] for t in targets))
