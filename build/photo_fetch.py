"""네이버플레이스 매장 사진 수집·검증 → 로컬 썸네일(webp) 저장.

입력: work/photo_matches.json
출력: work/photo_done.json  [ {tid, pid, n, src, idx, local, origin, source, w, h, bytes} ]
      public/img/{pid}.webp   (720px 이내, q80)
"""
import json, re, os, sys, time, hashlib, io, gzip, random
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

ROOT = '/workspace/fnb-curator'
IMGDIR = f'{ROOT}/public/img'
os.makedirs(IMGDIR, exist_ok=True)
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
BAD = ('noimage', 'no_image', 'noimg', 'placeholder', 'logo', 'default', 'blank', 'spacer')
SKIP_HOST = ('video-phinf', 'ssl.pstatic.net/static', 'searchad-phinf')

import threading
UAS = [UA,
       'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15',
       'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36']
_rl = threading.Lock()
_last = [0.0]
MIN_GAP = float(__import__('os').environ.get('MINGAP', '0.55'))  # 전역 요청 간격(초)

def pace():
    with _rl:
        now = time.time()
        wait = _last[0] + MIN_GAP - now
        if wait > 0:
            time.sleep(wait)
            now = time.time()
        _last[0] = now

def http(url, timeout=25, tries=4):
    last = None
    for k in range(tries):
        pace()
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': UAS[k % len(UAS)], 'Accept-Language': 'ko-KR,ko;q=0.9',
                'Accept-Encoding': 'gzip', 'Referer': 'https://m.place.naver.com/'})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = r.read()
                if r.headers.get('Content-Encoding') == 'gzip':
                    d = gzip.decompress(d)
                return r.status, r.headers.get('Content-Type', ''), d
        except urllib.error.HTTPError as e:
            last = f'HTTP{e.code}'
            if e.code in (403, 429):
                time.sleep(3.0 * (2 ** k) + random.random())
            else:
                time.sleep(0.6)
        except Exception as e:
            last = repr(e)[:80]
            time.sleep(0.8)
    raise RuntimeError(last)

def photos(html):
    out = []
    for m in re.finditer(r'"PlaceDetailTopPhotoItem:[^"]+":\{(.*?)\"clip\":', html):
        seg = m.group(1)
        src = re.search(r'"mediaSource":"([\w-]+)"', seg)
        fmt = re.search(r'"mediaFormat":"(\w+)"', seg)
        w = re.search(r'"width":(\d+)', seg)
        h = re.search(r'"height":(\d+)', seg)
        o = re.search(r'"originalUrl":"(https:[^"]+)"', seg)
        if not o:
            continue
        u = json.loads('"' + o.group(1) + '"')
        out.append((src.group(1) if src else '?', (fmt.group(1) if fmt else ''),
                    int(w.group(1)) if w else 0, int(h.group(1)) if h else 0, u))
    return out

def pick(plist):
    """가로형(3:2~16:9) 사진 우선 → 출처(사장님>방문자>블로그). 포스터·세로 배너는 뒤로."""
    srank = {'business': 0, 'placeReview': 1, 'visitor': 1, 'review': 1, 'aiView': 2}
    good = []
    for i, (s, fmt, w, h, u) in enumerate(plist):
        if fmt and fmt != 'image':
            continue
        if s in ('clip', 'pai', 'video'):
            continue
        if any(k in u for k in SKIP_HOST):
            continue
        if any(b in u.lower() for b in BAD):
            continue
        ar = (w / h) if (w and h) else 1.33
        if 1.22 <= ar <= 1.9:
            arank = 0
        elif 1.0 <= ar < 1.22 or 1.9 < ar <= 2.2:
            arank = 1
        else:
            arank = 2
        good.append((arank, srank.get(s, 2), i, s, u))
    good.sort(key=lambda x: (x[0], x[1], x[2]))
    return [(g[3], g[4]) for g in good]

def validate(data):
    try:
        im = Image.open(io.BytesIO(data))
        if im.format == 'JPEG':
            im.draft('RGB', (1440, 1440))  # 대용량 원본은 축소 디코딩(메모리 절감)
        im.load()
    except Exception:
        return None
    w, h = im.size
    if w < 300 or h < 200:
        return None
    ar = w / h
    if ar < 0.55 or ar > 2.2:
        return None
    if len(data) < 6000:
        return None
    g = im.convert('L').resize((32, 32))
    px = list(g.getdata())
    mean = sum(px) / len(px)
    var = sum((p - mean) ** 2 for p in px) / len(px)
    if var ** 0.5 < 9:  # 단색·로고 카드 류
        return None
    return im

def work(m):
    pid = m['pid']
    try:
        st, ct, d = http(f'https://m.place.naver.com/restaurant/{pid}/home')
        html = d.decode('utf-8', 'ignore')
    except Exception as e:
        return dict(m, err=f'page {e}')
    cands = pick(photos(html))
    if not cands:
        return dict(m, err='no photo on place')
    tried = 0
    for src, u in cands[:4]:
        tried += 1
        try:
            s2, ct2, data = http(u, timeout=30)
        except Exception as e:
            continue
        if len(data) > 15_000_000:
            continue
        im = validate(data)
        if not im:
            continue
        # 560px 이내 webp
        im = im.convert('RGB')
        im.thumbnail((560, 560), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, 'WEBP', quality=80, method=4)
        blob = buf.getvalue()
        path = f'{IMGDIR}/{pid}.webp'
        open(path, 'wb').write(blob)
        return dict(m, local=f'img/{pid}.webp', origin=u, source=src, w=im.size[0], h=im.size[1],
                    bytes=len(blob), sha=hashlib.md5(blob).hexdigest())
    return dict(m, err=f'all candidates failed ({tried})')

if __name__ == '__main__':
    matches = json.load(open(f'{ROOT}/work/photo_matches.json'))
    raw = f'{ROOT}/work/photo_raw.jsonl'
    done = set()
    if os.path.exists(raw):
        for line in open(raw):
            try:
                o = json.loads(line)
                if o.get('local'):
                    done.add(o['pid'])
            except Exception:
                pass
    matches = [m for m in matches if m['pid'] not in done]
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(matches)
    matches = matches[:limit]
    print(f'todo {len(matches)} (done before {len(done)})', flush=True)
    t0 = time.time()
    n_ok = 0
    lock = __import__('threading').Lock()
    with ThreadPoolExecutor(max_workers=3) as ex:
        fh = open(raw, 'a')
        for i, r in enumerate(ex.map(work, matches)):
            fh.write(json.dumps(r, ensure_ascii=False) + '\n')
            fh.flush()
            if r.get('local'):
                n_ok += 1
            if (i + 1) % 100 == 0:
                fh.flush()
                print(f'{i+1}/{len(matches)} ok={n_ok} {time.time()-t0:.0f}s', flush=True)
        fh.close()
    print(f'BATCH DONE {n_ok}/{len(matches)} in {time.time()-t0:.0f}s')
    from collections import Counter
    print(Counter((r.get('err') or '').split(' ')[0] for r in [] ))
