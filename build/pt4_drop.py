"""3차 사진 수동 검수 탈락분 제거 — 포스터·메뉴판·로고·콜라주·무관 사진."""
import json, os, collections
os.chdir('/workspace/fnb-curator')
FLAG = {
 0:[14,15,16,24,25,28,31,32,45,63,78,81,86,90,92,93,97],
 1:[137,149,163,166,168,169,176,177],
 2:[213,217,218,267,272,277,280,283,285],
 3:[305,315,325,332,352,369,383,388,391,392,399],
 4:[404,422,439,451,458,488],
 5:[502,519,526,534,542,551,578,580,581,582,593,597],
 6:[600,607,609,616,630,646,648,656,659,666,690,692],
 7:[705,709,711,726,731,758,764,769,776,782,784,795,797],
 8:[801,815,823,834,840,854,889,896],
 9:[910,912,915,925,931,950,957,958,982,983,992,999],
 10:[1000,1006,1016,1019,1034,1052,1055,1065,1070,1071,1076,1077,1084],
 11:[1100,1111,1113,1120,1125,1132,1135,1137,1170,1178],
 12:[1203,1205,1229,1236,1259,1286],
 13:[1308,1310,1318,1324,1336,1342,1350,1357,1379,1382,1384,1388,1389],
 14:[1402,1403,1407,1410,1421,1424,1426,1439,1452,1453,1461,1469],
}
idx = sorted(i for v in FLAG.values() for i in v)
items = json.load(open('work/pt4_items.json'))
drop = [items[i] for i in idx]
print('drop', len(drop))

# data 참조 해제
byname = collections.defaultdict(list)
for tid, loc, nm, sg, src in drop:
    byname[loc].append((tid, nm))
import glob
cleared = 0
for p in sorted(glob.glob('data/r*.json')):
    arr = json.load(open(p))
    ch = False
    for r in arr:
        v = r[14] if len(r) > 14 else ''
        if v in byname:
            r[14] = ''
            if len(r) > 15 and r[15] == v:
                r[15] = ''
            cleared += 1
            ch = True
    if ch:
        json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('refs cleared', cleared)

refs = set()
for p in sorted(glob.glob('data/r*.json')):
    for r in json.load(open(p)):
        if len(r) > 14 and r[14].startswith('img/'):
            refs.add(r[14])
d = 0
for tid, loc, nm, sg, src in drop:
    if loc in refs:
        continue
    for f in (loc, loc.replace('img/', 'public/img/')):
        if os.path.exists(f):
            os.remove(f)
            d += 1
print('files deleted', d)
json.dump([[t, l, n, s, so] for t, l, n, s, so in drop], open('work/pt4_dropped.json', 'w'), ensure_ascii=False)
