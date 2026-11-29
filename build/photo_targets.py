"""사진 미보유 매장 타깃 목록 생성 (2026-11-29 사진 보완 패스).

우선순위
  A. featured.json(전국 큐레이션 600선) 중 img 없음 — 전수
  B. 7대 권역(성동·용산·중구·강남·송파·마포·종로) 구별 상위 200곳 중 img 없음
  C. 전국 감도 90+ & 리뷰 300+ 중 img 없음 — 상위 300곳
출력: work/photo_targets.json
"""
import json, glob, os

ROOT = '/workspace/fnb-curator'
CORE = ['성동구', '용산구', '중구', '강남구', '송파구', '마포구', '종로구']
PER_SG = 200
NAT_N = 400

idx = json.load(open(f'{ROOT}/data/index.json'))
rid = {}
for s in idx['sidos']:
    for r in s['regions']:
        rid[r['id']] = (s['name'], r['sg'])

targets = []
feat = json.load(open(f'{ROOT}/data/featured.json'))
for i, f in enumerate(feat):
    if not f.get('img'):
        targets.append(dict(src='feat', idx=i, n=f['n'], sido=f.get('sido', ''), sg=f.get('sg', ''),
                            dong=f.get('dong', ''), addr=f.get('addr', ''), lat=f['lat'], lon=f['lon'],
                            sens=f.get('sens', 0), rc=f.get('rc', 0), pri='A'))

by_sg = {k: [] for k in CORE}
nat = []
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    key = os.path.basename(p)[:-5]
    sd, sg = rid.get(key, ('', ''))
    arr = json.load(open(p))
    for i, r in enumerate(arr):
        if len(r) >= 15 and r[14]:
            continue
        rec = dict(src=key, idx=i, n=r[0], sido=sd, sg=sg, dong=r[2], addr=r[13] if len(r) > 13 else '',
                   lat=r[3], lon=r[4], sens=r[9], rc=r[6], pri='B')
        if sd == '서울' and sg in by_sg:
            by_sg[sg].append(rec)
        if (r[9] or 0) >= 60 and (r[6] or 0) >= 300:
            nat.append(rec)

for sg in CORE:
    rows = sorted(by_sg[sg], key=lambda x: (-(x['sens'] or 0), -(x['rc'] or 0)))[:PER_SG]
    targets += rows

seen = {(t['n'], round(t['lat'], 5), round(t['lon'], 5)) for t in targets}
for rec in sorted(nat, key=lambda x: (-(x['sens'] or 0), -(x['rc'] or 0)))[:NAT_N]:
    k = (rec['n'], round(rec['lat'], 5), round(rec['lon'], 5))
    if k in seen:
        continue
    seen.add(k)
    rec = dict(rec, pri='C')
    targets.append(rec)

os.makedirs(f'{ROOT}/work', exist_ok=True)
json.dump(targets, open(f'{ROOT}/work/photo_targets.json', 'w'), ensure_ascii=False)
from collections import Counter
print('targets', len(targets), Counter(t['pri'] for t in targets))
print('by sg', Counter(t['sg'] for t in targets).most_common(10))
