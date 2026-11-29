"""2차 사진 다운로드 → img/{key}.webp (560px, q80).

kind=nv : 네이버플레이스 페이지에서 후보 추출 → 배너·포스터·로고 컷 통과분 저장
kind=dc : 다이닝코드 CDN 원본
kind=kk : 카카오 CDN
출력: work/pt2_raw.jsonl (key 단위, 재개 가능)
사용: python3 pt2_dl.py [limit] [kind]
"""
import json, os, sys, io, time, hashlib, threading
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import photo_fetch as pf
from img_metrics import metric, reject_reason

ROOT = '/workspace/fnb-curator'
IMGDIR = f'{ROOT}/img'
PUBDIR = f'{ROOT}/public/img'
RAW = f'{ROOT}/work/pt2_raw.jsonl'
os.makedirs(IMGDIR, exist_ok=True)
os.makedirs(PUBDIR, exist_ok=True)
tg = json.load(open(os.environ.get('TG') or f'{ROOT}/work/pt2_targets.json'))

# 기존 이미지 sha (공용 로고 재사용 차단)
known_sha = set()
for d in (IMGDIR,):
    for f in os.listdir(d):
        if f.endswith('.webp'):
            known_sha.add(hashlib.md5(open(os.path.join(d, f), 'rb').read()).hexdigest())
print('known images', len(known_sha), flush=True)

Srank = {'business': 0, 'placeReview': 1, 'visitor': 1, 'review': 1, 'aiView': 2, 'streetview': 3}
SKIP_HOST = ('video-phinf', 'ssl.pstatic.net/static', 'searchad-phinf', 'blogthumb', 'post-phinf')
BAD = ('noimage', 'no_image', 'noimg', 'placeholder', 'logo', 'default', 'blank', 'spacer', 'notice')


def pick2(plist):
    out = []
    for i, (s, fmt, w, h, u) in enumerate(plist):
        if fmt and fmt != 'image':
            continue
        if s in ('clip', 'pai', 'video', 'streetview', 'aiView'):
            continue
        if any(k in u for k in SKIP_HOST):
            continue
        if any(b in u.lower() for b in BAD):
            continue
        ar = (w / h) if (w and h) else 1.33
        if 1.2 <= ar <= 1.78:
            arank = 0
        elif 1.0 <= ar < 1.2 or 1.78 < ar <= 2.1:
            arank = 1
        else:
            arank = 2
        out.append(((arank, Srank.get(s, 2), i), s, u))
    out.sort(key=lambda x: x[0])
    return [(s, u) for _, s, u in out]


def strong(data):
    """기본 검증 + 배너/포스터/로고 컷."""
    im = pf.validate(data)
    if not im:
        return None, 'basic'
    m = metric(im)
    r = reject_reason(m)
    if r:
        return None, r
    if m['flat'] > 0.42 and m['sat'] > 0.38 and m['edge'] < 0.14:
        return None, 'flat-banner'
    return im, None


def shrink(im):
    im = im.convert('RGB')
    im.thumbnail((560, 560), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=78, method=4)
    return buf.getvalue(), im.size


_sha_lock = threading.Lock()


def save(im, key, **meta):
    blob, size = shrink(im)
    sha = hashlib.md5(blob).hexdigest()
    with _sha_lock:
        if sha in known_sha:
            return None
        known_sha.add(sha)
    open(f'{IMGDIR}/{key}.webp', 'wb').write(blob)
    open(f'{PUBDIR}/{key}.webp', 'wb').write(blob)
    return dict(meta, key=key, local=f'img/{key}.webp', w=size[0], h=size[1], bytes=len(blob), sha=sha)


def one(p):
    t = tg[p['tid']]
    pfx = os.environ.get('KEYPFX', '')
    key0 = (pfx + p['pid']) if p['kind'] == 'nv' else ('d2' if p['kind'] == 'dc' else 'k2') + pfx + str(p['tid'])
    fp = f'{IMGDIR}/{key0}.webp'
    if os.path.exists(fp):
        data = open(fp, 'rb').read()
        im = Image.open(io.BytesIO(data))
        return dict(p, key=key0, local=f'img/{key0}.webp', source='kept', origin='', w=im.size[0], h=im.size[1],
                    bytes=len(data), sha=hashlib.md5(data).hexdigest())
    if p['kind'] == 'nv':
        key = pfx + p['pid']
        try:
            st, ct, d = pf.http(f'https://m.place.naver.com/restaurant/{p["pid"]}/home')
            html = d.decode('utf-8', 'ignore')
        except Exception as e:
            return dict(p, key=key, err=f'page {e}')
        cands = pick2(pf.photos(html))
        if not cands:
            return dict(p, key=key, err='no photo on place')
        tried = []
        for src, u in cands[:5]:
            try:
                s2, ct2, data = pf.http(u, timeout=30)
            except Exception:
                tried.append('dl')
                continue
            if len(data) > 15_000_000:
                continue
            im, why = strong(data)
            if not im:
                tried.append(why)
                continue
            r = save(im, key, tid=p['tid'], pid=p['pid'], origin=u, source=src)
            if r:
                return r
            tried.append('dup')
            break
        return dict(p, key=key, err='reject:' + ','.join(sorted(set(tried)))[:60])

    key = ('d2' if p['kind'] == 'dc' else 'k2') + os.environ.get('KEYPFX', '') + str(p['tid'])
    url = p['img']
    if any(b in p['img'].lower() for b in BAD + ('dcicons', 'icon/', '/icon')):
        return dict(p, key=key, err='placeholder url')
    if p['kind'] == 'dc':
        url = url.replace('/300_300_', '/')
    for attempt in range(2):
        try:
            st, ct, data = pf.http(url, timeout=30, tries=2)
            break
        except Exception as e:
            if attempt == 1:
                return dict(p, key=key, err=f'dl {e}')
            time.sleep(0.6)
    im, why = strong(data)
    if not im and p['kind'] == 'dc' and url != p['img']:
        try:
            st, ct, data = pf.http(p['img'], timeout=25, tries=2)
            im, why = strong(data)
        except Exception as e:
            im, why = None, f'dl {e}'
    if not im:
        return dict(p, key=key, err=f'reject:{why}')
    r = save(im, key, tid=p['tid'], origin=url, source=p['kind'])
    return r or dict(p, key=key, err='dup')


if __name__ == '__main__':
    plan = json.load(open(os.environ.get('PLAN') or f'{ROOT}/work/pt2_plan.json'))
    RAW = os.environ.get('RAWF') or f'{ROOT}/work/pt2_raw.jsonl'
    kind = sys.argv[2] if len(sys.argv) > 2 else 'all'
    if kind != 'all':
        plan = [p for p in plan if p['kind'] == kind]
    done = set()
    if os.path.exists(RAW):
        for line in open(RAW):
            try:
                o = json.loads(line)
                if o.get('key'):
                    done.add(o['key'])
            except Exception:
                pass
    pk = os.environ.get('KEYPFX', '')
    plan = [p for p in plan if ((pk + p['pid']) if p['kind'] == 'nv' else ('d2' if p['kind'] == 'dc' else 'k2') + pk + str(p['tid'])) not in done]
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(plan)
    plan = plan[:limit]
    print(f'todo {len(plan)} kind={kind} (done {len(done)})', flush=True)
    t0 = time.time()
    ok = 0
    w = int(os.environ.get('WORKERS', '6' if kind == 'dc' else '4'))
    with ThreadPoolExecutor(max_workers=w) as ex:
        with open(RAW, 'a') as fh:
            for i, r in enumerate(ex.map(one, plan)):
                fh.write(json.dumps(r, ensure_ascii=False) + '\n')
                if (i + 1) % 50 == 0:
                    fh.flush()
                if r and r.get('local'):
                    ok += 1
                if (i + 1) % 100 == 0:
                    fh.flush()
                    print(f'{i+1}/{len(plan)} ok={ok} {time.time()-t0:.0f}s', flush=True)
    print(f'DONE ok={ok}/{len(plan)} {time.time()-t0:.0f}s', flush=True)
