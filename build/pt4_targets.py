"""4차(3차 보완) 타깃: 7대 권역 1,001위 이하 + 지방 광역시·경기 감도 상위, 사진 미보유.

  core : 7대 권역(성동·용산·중구·강남·송파·마포·종로) 사진 미보유 1001~1200위
  metro: 부산·대구·대전·인천·광주·울산·경기 — 사진 미보유 & 감도 상위(지역별 상한)
출력 work/pt4_targets.json
"""
import json, glob, os, re, sys
from collections import Counter

ROOT = '/workspace/fnb-curator'
CORE = ['성동구', '용산구', '중구', '강남구', '송파구', '마포구', '종로구']
SKIP_SG = {'기타', '강남구 압구', '봉구'}
RANK_FROM = int(os.environ.get('RANK_FROM', '1000'))
CORE_PER = int(os.environ.get('CORE_PER', '200'))
METRO = ['부산', '대구', '대전', '인천', '광주', '울산', '경기']
METRO_PER = int(os.environ.get('METRO_PER', '60'))
METRO_SENS = int(os.environ.get('METRO_SENS', '50'))
METRO_RC = int(os.environ.get('METRO_RC', '80'))

idx = json.load(open(f'{ROOT}/data/index.json'))
rid = {}
for s in idx['sidos']:
    for r in s['regions']:
        rid[r['id']] = (s['name'], r['sg'])


def nn(s):
    return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())


targets, seen = [], set()


def add(rec):
    k = (nn(rec['n']), round(rec['lat'], 4), round(rec['lon'], 4))
    if k in seen:
        return False
    seen.add(k)
    targets.append(rec)
    return True


metro_pool = []
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    key = os.path.basename(p)[:-5]
    sd, sg = rid.get(key, ('', ''))
    if sg in SKIP_SG:
        continue
    arr = json.load(open(p))
    missed = 0
    for i, r in enumerate(arr):
        has = len(r) >= 15 and r[14]
        if has:
            continue
        missed += 1
        rec = dict(src=key, idx=i, n=r[0], sido=sd, sg=sg, dong=r[2], lat=r[3], lon=r[4],
                   addr=r[13] if len(r) > 13 else '', sens=r[9] or 0, rc=r[6] or 0, rank=missed)
        if sd == '서울' and sg in CORE:
            if RANK_FROM < missed <= RANK_FROM + CORE_PER:
                rec['pri'] = 'core'
                add(rec)
        elif sd in METRO:
            if (rec['sens'] >= METRO_SENS and rec['rc'] >= METRO_RC):
                metro_pool.append(rec)

metro_pool.sort(key=lambda x: (-x['sens'], -x['rc']))
per = Counter()
for rec in metro_pool:
    if per[rec['sido']] >= METRO_PER:
        continue
    rec = dict(rec, pri='metro')
    if add(rec):
        per[rec['sido']] += 1

json.dump(targets, open(f'{ROOT}/work/pt4_targets.json', 'w'), ensure_ascii=False)
print('targets', len(targets), Counter(t['pri'] for t in targets))
print('core by sg', Counter(t['sg'] for t in targets if t['pri'] == 'core'))
print('metro by sido', Counter(t['sido'] for t in targets if t['pri'] == 'metro'))
