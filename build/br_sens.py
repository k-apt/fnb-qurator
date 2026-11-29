"""블루리본 정정에 따른 감도(sens) 보정.

sens 산식에 블루리본 +18 이 들어가므로, 리본이 잘못 붙었던 행은 -18, 새로 정확히 붙은 행은 +18
(0~100 클램프). 이후 청크 정렬(감도 desc, 리뷰 desc)을 다시 맞춘다.
"""
import json, glob, os, subprocess, collections, re

ROOT = '/workspace/fnb-curator'
os.chdir(ROOT)


def git_json(path):
    return json.loads(subprocess.run(['git', 'show', f'HEAD:{path}'], capture_output=True, text=True, check=True).stdout)


up = dn = 0
changed = []
for p in sorted(glob.glob('data/r*.json')):
    rel = p
    old = git_json(rel)
    arr = json.load(open(p))
    assert len(old) == len(arr)
    for i, r in enumerate(arr):
        ob = (old[i][10] >> 11) & 3
        nb = (r[10] >> 11) & 3
        if ob == nb:
            continue
        if ob == 0 and nb > 0:
            r[9] = min(100, (r[9] or 0) + 18); up += 1
        elif ob > 0 and nb == 0:
            r[9] = max(0, (r[9] or 0) - 18); dn += 1
    arr.sort(key=lambda r: (-(r[9] or 0), -(r[6] or 0)))
    json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    changed.append(rel)
print('sens +18', up, '-18', dn, 'chunks resorted', len(changed))

# featured
oldf = git_json('data/featured.json')
feat = json.load(open('data/featured.json'))
df = 0
for a, b in zip(oldf, feat):
    ob, nb = a.get('bb', 0), b.get('bb', 0)
    if ob == nb:
        continue
    if ob == 0 and nb > 0:
        b['sens'] = min(100, b['sens'] + 18); df += 1
    elif ob > 0 and nb == 0:
        b['sens'] = max(0, b['sens'] - 18); df += 1
feat.sort(key=lambda f: -(f['sens'] * 1.0 + min(f['rc'], 3000) / 300.0))
json.dump(feat, open('data/featured.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('featured sens adjusted', df)
