"""2차 사진 보완 타깃 목록 (2026-11-29). 1차(권역별 상위 200) 이후 범위.

우선순위
  core : 7대 권역(성동·용산·중구·강남·송파·마포·종로) 사진 미보유 순위 201~800위
  seoul: 그 외 서울 자치구 상위 40곳(사진 미보유)
  nat  : 경기·부산 등 주요 도시 상위 20곳(감도 60+·리뷰 150+ 우선)
출력: work/pt2_targets.json
사용: python3 pt2_targets.py [core_per]
      core_per 생략 시 600 (201~800위)
"""
import json, glob, os, re, sys
from collections import Counter, defaultdict

ROOT = '/workspace/fnb-curator'
CORE = ['성동구', '용산구', '중구', '강남구', '송파구', '마포구', '종로구']
SKIP_SG = {'기타', '강남구 압구', '봉구'}
RANK_FROM = 200          # 1차에서 상위 200(사진 미보유 기준)을 이미 채움
core_per = int(sys.argv[1]) if len(sys.argv) > 1 else 600
SEOUL_N = 40
NAT_PER = 20
NAT_CAP = 420
NAT_SENS = 55
NAT_RC = 120

idx = json.load(open(f'{ROOT}/data/index.json'))
rid = {}
for s in idx['sidos']:
    for r in s['regions']:
        rid[r['id']] = (s['name'], r['sg'], r.get('n') or 0)

def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())

targets = []
seen = set()

def add(rec):
    k = (nn(rec['n']), round(rec['lat'], 4), round(rec['lon'], 4))
    if k in seen:
        return False
    seen.add(k)
    targets.append(rec)
    return True

nat_pool = []
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    key = os.path.basename(p)[:-5]
    sd, sg, ntotal = rid.get(key, ('', '', 0))
    if sg in SKIP_SG:
        continue
    arr = json.load(open(p))
    core_rows, seoul_rows = [], []
    missed = 0
    for i, r in enumerate(arr):
        has = len(r) >= 15 and r[14]
        if not has:
            missed += 1
            rec = dict(src=key, idx=i, n=r[0], sido=sd, sg=sg, dong=r[2], lat=r[3], lon=r[4],
                       addr=r[13] if len(r) > 13 else '', sens=r[9] or 0, rc=r[6] or 0, rank=missed)
            if sd == '서울' and sg in CORE:
                if missed > RANK_FROM and missed <= RANK_FROM + core_per:
                    rec['pri'] = 'core'
                    core_rows.append(rec)
            elif sd == '서울':
                if missed <= SEOUL_N:
                    rec['pri'] = 'seoul'
                    seoul_rows.append(rec)
            elif (rec['sens'] >= NAT_SENS and rec['rc'] >= NAT_RC) and ntotal >= 2000:
                nat_pool.append(rec)
    for rec in core_rows + seoul_rows:
        add(rec)

nat_pool.sort(key=lambda x: (-x['sens'], -x['rc']))
n_nat = 0
for rec in nat_pool:
    if n_nat >= min(NAT_CAP, NAT_PER * 400):
        break
    # 지역별 상한
    if sum(1 for t in targets if t.get('pri') == 'nat' and t['src'] == rec['src']) >= NAT_PER:
        continue
    rec = dict(rec, pri='nat')
    if add(rec):
        n_nat += 1

os.makedirs(f'{ROOT}/work', exist_ok=True)
json.dump(targets, open(f'{ROOT}/work/pt2_targets.json', 'w'), ensure_ascii=False)
print('total', len(targets), Counter(t['pri'] for t in targets))
print('by sido', Counter(t['sido'] for t in targets).most_common())
print('core by sg', Counter(t['sg'] for t in targets if t['pri'] == 'core'))
print('nat regions', len({t['src'] for t in targets if t['pri'] == 'nat'}))
