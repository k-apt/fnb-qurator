"""pt4 적용 되돌리기: pt4 대상 행의 r[14]/r[15] 를 비우고 참조되지 않는 파일 삭제."""
import json, glob, os, collections

ROOT = '/workspace/fnb-curator'
os.chdir(ROOT)
tg = json.load(open('work/pt4_targets.json'))
for tid, t in enumerate(tg):
    t['tid'] = tid
by_chunk = collections.defaultdict(dict)
for t in tg:
    by_chunk[t['src']][t['idx']] = t

applied = {}
for line in open('work/pt4_raw_round1.jsonl'):
    o = json.loads(line)
    if o.get('local'):
        applied[o['tid']] = o['local']

n = 0
for p in sorted(glob.glob('data/r*.json')):
    key = os.path.basename(p)[:-5]
    m = by_chunk.get(key)
    if not m:
        continue
    arr = json.load(open(p))
    ch = False
    for i, t in m.items():
        r = arr[int(i)]
        loc = applied.get(t['tid'])
        if loc and len(r) > 14 and r[14] == loc:
            r[14] = ''
            if len(r) > 15:
                r[15] = ''
            ch = True
            n += 1
    if ch:
        json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('reverted rows', n)

# 참조 중인 로컬 경로 수집
refs = set()
for p in sorted(glob.glob('data/r*.json')):
    for r in json.load(open(p)):
        v = r[14] if len(r) > 14 else ''
        if v and v.startswith('img/'):
            refs.add(v)
print('referenced local images', len(refs))
dele = 0
for tid, loc in applied.items():
    if loc not in refs:
        for d in (loc, loc.replace('img/', 'public/img/')):
            if os.path.exists(d):
                os.remove(d)
                dele += 1
print('files deleted', dele, 'orphan now', len(os.listdir('img')) - len(refs))
