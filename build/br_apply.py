"""블루리본 오매칭 정리 반영: flags bit11-12 초기화 후 계획대로 재부여 + featured.json bb 갱신."""
import json, glob, os, collections

ROOT = '/workspace/fnb-curator'
plan = json.load(open(f'{ROOT}/work/br_fix_plan.json'))
by_chunk = collections.defaultdict(dict)
for k, v in plan.items():
    src, i = k.split('|')
    by_chunk[src][int(i)] = v

cleared = 0
changed = []
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    key = os.path.basename(p)[:-5]
    arr = json.load(open(p))
    n0 = 0
    for i, r in enumerate(arr):
        f = r[10]
        bb = (f >> 11) & 3
        target = by_chunk.get(key, {}).get(i, {}).get('ribbon', 0)
        if bb:
            n0 += 1
        if bb != target:
            f = (f & ~(3 << 11)) | (int(target) << 11)
            r[10] = f
            cleared += 1
    if n0 or by_chunk.get(key):
        json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        changed.append(key)
print('rows touched', cleared, 'chunks', len(changed))

# featured.json: 이름+좌표로 매칭해 bb 재설정
feat = json.load(open(f'{ROOT}/data/featured.json'))
import re
def nn(s): return re.sub(r'[^0-9a-z가-힣]', '', (s or '').lower())
import math
rows = []
for k, v in plan.items():
    src, i = k.split('|')
print('featured entries', len(feat))
# data 쪽 최종상태에서 (이름,좌표) → bb 맵 구성
bbmap = {}
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    for r in json.load(open(p)):
        bb = (r[10] >> 11) & 3
        if bb:
            bbmap[(nn(r[0]), round(r[3], 3), round(r[4], 3))] = bb
n = 0
for f in feat:
    k = (nn(f['n']), round(f['lat'], 3), round(f['lon'], 3))
    want = bbmap.get(k, 0)
    if f.get('bb', 0) != want:
        f['bb'] = want
        n += 1
json.dump(feat, open(f'{ROOT}/data/featured.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('featured bb changed', n)
