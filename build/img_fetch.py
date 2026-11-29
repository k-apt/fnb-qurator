import json, re, sys, time, os, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
H = {'User-Agent': UA, 'Accept-Language': 'ko-KR,ko;q=0.9'}
OUT = '/workspace/fnb-curator/work/img_photos.jsonl'
LOCK = threading.Lock()


def fetch(pid):
    url = f"https://m.place.naver.com/restaurant/{pid}/home"
    last = None
    for a in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25)
            return r.read().decode('utf-8', 'ignore')
        except Exception as e:
            last = e
            time.sleep(2 + 4 * a)
    raise last


ITEM = re.compile(r'"PlaceDetailTopPhotoItem:[^"]+":\{(.*?)"clip":')


def parse(html):
    out = []
    for m in ITEM.finditer(html):
        seg = m.group(1)
        o = re.search(r'"originalUrl":"(https:[^"]+)"', seg)
        if not o:
            continue
        src = re.search(r'"mediaSource":"(\w+)"', seg)
        w = re.search(r'"width":(\d+)', seg)
        h = re.search(r'"height":(\d+)', seg)
        out.append([src.group(1) if src else '', json.loads('"' + o.group(1) + '"'),
                    int(w.group(1)) if w else 0, int(h.group(1)) if h else 0])
    t = re.search(r'<title>([^<]{1,80})</title>', html)
    nm = t.group(1).strip() if t else ''
    return out, nm


def done_pids():
    s = set()
    if os.path.exists(OUT):
        for line in open(OUT, encoding='utf-8'):
            try:
                s.add(json.loads(line)['pid'])
            except Exception:
                pass
    return s


def main(budget=260, workers=6):
    import duckdb
    con = duckdb.connect()
    pids = [r[0] for r in con.execute(
        "select pid from '/workspace/fnb-curator/work/img_targets.parquet' where pid is not null "
        "group by 1, pri order by pri desc").fetchall()]
    have = done_pids()
    todo = [p for p in pids if p not in have]
    print(f'total {len(pids)} have {len(have)} todo {len(todo)}', flush=True)
    if not todo:
        print('ALLDONE')
        return
    t0 = time.time()
    fh = open(OUT, 'a', encoding='utf-8')
    cnt = {'ok': 0, 'empty': 0, 'err': 0}

    def work(p):
        if time.time() - t0 > budget:
            return
        try:
            ph, nm = parse(fetch(p))
            rec = {'pid': p, 'nm': nm, 'ph': ph}
            cnt['ok' if ph else 'empty'] += 1
        except Exception as e:
            rec = {'pid': p, 'ph': [], 'e': str(e)[:60]}
            cnt['err'] += 1
        with LOCK:
            fh.write(json.dumps(rec, ensure_ascii=False) + '\n')
        time.sleep(0.15)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(work, todo))
    fh.close()
    print(f"ok={cnt['ok']} empty={cnt['empty']} err={cnt['err']} in {time.time()-t0:.0f}s have_now={len(done_pids())}", flush=True)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 260, int(sys.argv[2]) if len(sys.argv) > 2 else 6)
