"""검증된 사진을 data/featured.json·data/r*.json 에 반영 (index.html 은 건드리지 않음).

입력: work/photo_raw2.jsonl (local 필드 있는 성공 건)
출력: data/featured.json, data/r*.json 갱신 + public/data 동기화
"""
import json, glob, os, shutil
from collections import defaultdict

ROOT = '/workspace/fnb-curator'
tg = json.load(open(f'{ROOT}/work/photo_targets.json'))

# 성공 건 수집 (tid → local)
ok = {}
dup_sha = defaultdict(list)
for line in open(f'{ROOT}/work/photo_raw2.jsonl'):
    o = json.loads(line)
    if o.get('local'):
        ok[o['tid']] = o
        dup_sha[o.get('sha')].append(o['tid'])

# 같은 파일이 2곳 이상에 쓰이면 로고·공용 이미지로 보고 전부 제외
bad = {t for s, ts in dup_sha.items() if s and len(ts) > 1 for t in ts}
if bad:
    print('dup-file targets dropped:', len(bad))
for t in bad:
    ok.pop(t, None)

# 같은 매장(pid)이 두 타깃에 붙은 경우 한 번만
seen_key = {}
for tid, o in list(ok.items()):
    k = o.get('key') or o.get('pid')
    if k in seen_key:
        ok.pop(tid, None)
    else:
        seen_key[k] = tid

print('apply targets', len(ok))

# featured
feat = json.load(open(f'{ROOT}/data/featured.json'))
n_feat = 0
for tid, o in ok.items():
    t = tg[tid]
    if t['src'] != 'feat':
        continue
    f = feat[t['idx']]
    f['img'] = o['local']
    f['ib'] = o['local']
    n_feat += 1
json.dump(feat, open(f'{ROOT}/data/featured.json', 'w', encoding='utf-8'),
          ensure_ascii=False, separators=(',', ':'))

# 청크
by_chunk = defaultdict(dict)
for tid, o in ok.items():
    t = tg[tid]
    if t['src'] == 'feat':
        continue
    by_chunk[t['src']][t['idx']] = o['local']
n_chunk = 0
changed = []
for p in sorted(glob.glob(f'{ROOT}/data/r*.json')):
    key = os.path.basename(p)[:-5]
    m = by_chunk.get(key)
    if not m:
        continue
    arr = json.load(open(p))
    for i, path in m.items():
        r = arr[i]
        while len(r) < 16:
            r.append('')
        r[14] = path
        r[15] = path
        n_chunk += 1
    json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    changed.append(key)

print(f'applied featured {n_feat}, chunks {n_chunk} in {len(changed)} files')

# public/data 동기화
for name in ['featured.json'] + [f'{k}.json' for k in changed]:
    shutil.copy(f'{ROOT}/data/{name}', f'{ROOT}/public/data/{name}')
print('synced public/data', 1 + len(changed), 'files')
