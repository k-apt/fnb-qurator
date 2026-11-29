import json, re, sys, time, os, random
import urllib.request, gzip
from concurrent.futures import ThreadPoolExecutor

UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"

def fetch(pid, kind='home'):
    url = f"https://m.place.naver.com/restaurant/{pid}/{kind}"
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ko-KR,ko;q=0.9',
                                               'Accept-Encoding': 'gzip'})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = r.read()
        if r.headers.get('Content-Encoding') == 'gzip':
            data = gzip.decompress(data)
    return data.decode('utf-8', 'ignore')

def photos(html):
    out = []
    for m in re.finditer(r'"PlaceDetailTopPhotoItem:[^"]+":\{(.*?)"clip":', html):
        seg = m.group(1)
        src = re.search(r'"mediaSource":"(\w+)"', seg)
        o = re.search(r'"originalUrl":"(https:[^"]+)"', seg)
        if o:
            out.append((src.group(1) if src else '?', json.loads('"' + o.group(1) + '"')))
    return out

if __name__ == '__main__':
    import duckdb
    con = duckdb.connect()
    pids = [r[0] for r in con.execute("select pid from '/workspace/fnb-curator/work/img_targets.parquet' where pid is not null order by random() limit 40").fetchall()]
    t = time.time()
    def work(p):
        try:
            h = fetch(p)
            return p, photos(h), len(h)
        except Exception as e:
            return p, str(e), 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(work, pids))
    dt = time.time() - t
    ok = sum(1 for p, ph, n in res if isinstance(ph, list) and ph)
    print(f"{len(pids)} pages in {dt:.1f}s = {len(pids)/dt:.1f}/s; with photos {ok}")
    for p, ph, n in res[:6]:
        print(p, (ph[:2] if isinstance(ph, list) else ph), n)
