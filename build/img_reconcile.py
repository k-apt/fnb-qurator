"""로컬 사진 참조 정합성: 파일 없는 참조는 비우고, 참조 없는 파일은 목록만 보고."""
import json, glob, os, collections
os.chdir('/workspace/fnb-curator')
cleared = 0
local = 0
for p in sorted(glob.glob('data/r*.json')):
    arr = json.load(open(p))
    ch = False
    for r in arr:
        v = r[14] if len(r) > 14 else ''
        if v and v.startswith('img/'):
            if os.path.exists(v):
                local += 1
            else:
                r[14] = ''
                if len(r) > 15 and r[15] == v:
                    r[15] = ''
                cleared += 1
                ch = True
    if ch:
        json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('local refs', local, 'cleared broken', cleared)
refs = set()
for p in sorted(glob.glob('data/r*.json')):
    for r in json.load(open(p)):
        if len(r) > 14 and r[14].startswith('img/'):
            refs.add(r[14])
files = {'img/' + f for f in os.listdir('img') if f.endswith('.webp')}
print('files', len(files), 'orphans', len(files - refs))
