"""2차 사진 반영: data/r*.json (r[14]=img) + public/data 동기화.

입력: work/pt2_raw.jsonl (local 있는 성공 건), work/pt2_targets.json
출력: data/r*.json, public/data/r*.json
"""
import json, glob, os, shutil
from collections import defaultdict

ROOT = '/workspace/fnb-curator'
tg = json.load(open(os.environ.get('TG') or f'{ROOT}/work/pt2_targets.json'))

ok = {}
key_used = {}
sha_used = {}
for line in open(os.environ.get('RAWF') or f'{ROOT}/work/pt2_raw.jsonl'):
    try:
        o = json.loads(line)
    except Exception:
        continue
    if not o.get('local'):
        continue
    tid = o['tid']
    k = o.get('key')
    if k in key_used or o.get('sha') in sha_used:
        continue
    key_used[k] = tid
    sha_used[o.get('sha')] = tid
    ok[tid] = o

print('success items', len(ok))

by_chunk = defaultdict(dict)
for tid, o in ok.items():
    t = tg[tid]
    by_chunk[t['src']][t['idx']] = o['local']

n = 0
changed = []
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    key = os.path.basename(p)[:-5]
    m = by_chunk.get(key)
    if not m:
        continue
    arr = json.load(open(p))
    for i, path in m.items():
        r = arr[int(i)]
        while len(r) < 16:
            r.append('')
        r[14] = path
        r[15] = path
        n += 1
    json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    changed.append(key)

print(f'applied {n} in {len(changed)} chunks')
for k in changed:
    shutil.copy(f'{ROOT}/data/{k}.json', f'{ROOT}/public/data/{k}.json')
print('synced public/data', len(changed))
