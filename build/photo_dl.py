"""photo_plan.json 따라 사진 다운로드 → 560px webp 저장(public/img/{key}.webp).

kind=dc  : 다이닝코드 클라우드프론트(원본 URL로 확대)
kind=kk  : 카카오 CDN
kind=nv  : 네이버플레이스 페이지에서 사진 추출(photo_fetch.work 재사용)
출력: work/photo_raw2.jsonl  (pid|dc:{v_rid} 키 단위, 재개 가능)
"""
import json, os, sys, io, time, hashlib
import urllib.request, gzip
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import photo_fetch as pf

ROOT = '/workspace/fnb-curator'
IMGDIR = f'{ROOT}/public/img'
RAW = f'{ROOT}/work/photo_raw2.jsonl'
os.makedirs(IMGDIR, exist_ok=True)
tg = json.load(open(f'{ROOT}/work/photo_targets.json'))

def key_of(p):
    return p['pid'] if p['kind'] == 'nv' else f"{p['kind']}{p['tid']}"

def shrink(im):
    im = im.convert('RGB')
    im.thumbnail((560, 560), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=78, method=4)
    return buf.getvalue(), im.size

def direct(p):
    url = p['img']
    if p['kind'] == 'dc':
        url = url.replace('/300_300_', '/')
    k = key_of(p)
    if any(b in url.lower() for b in ('noimage', 'no_image', 'placeholder', 'noimg')):
        return dict(p, key=k, err='placeholder url')
    for attempt in range(3):
        try:
            st, ct, data = pf.http(url, timeout=30, tries=2)
            break
        except Exception as e:
            if attempt == 2:
                return dict(p, key=k, err=f'dl {e}')
            time.sleep(1.0)
    im = pf.validate(data)
    if not im:
        # 원본 검증 실패 시 300x300 썸네일로 재시도
        if p['kind'] == 'dc' and p['img'] != url:
            try:
                st, ct, data = pf.http(p['img'], timeout=25, tries=2)
                im = pf.validate(data)
            except Exception:
                im = None
        if not im:
            return dict(p, key=k, err='invalid image')
    blob, size = shrink(im)
    open(f'{IMGDIR}/{k}.webp', 'wb').write(blob)
    return dict(p, key=k, local=f'img/{k}.webp', origin=url, source=p['kind'],
                w=size[0], h=size[1], bytes=len(blob), sha=hashlib.md5(blob).hexdigest())

def one(p):
    if p['kind'] == 'nv':
        t = tg[p['tid']]
        r = pf.work(dict(p, n=t['n'], idx=t['idx'], src=t['src'], sg=t['sg'], dong=t['dong'], addr=t['addr'], pri=t['pri']))
        r['key'] = p['pid']
        return r
    return direct(p)

if __name__ == '__main__':
    plan = json.load(open(sys.argv[3] if len(sys.argv) > 3 else f'{ROOT}/work/photo_plan.json'))
    kind = sys.argv[1] if len(sys.argv) > 1 else 'direct'
    if kind == 'direct':
        plan = [p for p in plan if p['kind'] != 'nv']
    elif kind == 'nv':
        plan = [p for p in plan if p['kind'] == 'nv']
    done = set()
    if os.path.exists(RAW):
        for line in open(RAW):
            try:
                o = json.loads(line)
                if o.get('local'):
                    done.add(o['key'])
            except Exception:
                pass
    plan = [p for p in plan if key_of(p) not in done]
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else len(plan)
    plan = plan[:limit]
    print(f'todo {len(plan)} kind={kind}', flush=True)
    t0 = time.time(); ok = 0
    workers = 3 if kind == 'nv' else 8
    with ThreadPoolExecutor(max_workers=workers) as ex:
        with open(RAW, 'a') as fh:
            for i, r in enumerate(ex.map(one, plan)):
                fh.write(json.dumps(r, ensure_ascii=False) + '\n')
                fh.flush()
                if r.get('local'):
                    ok += 1
                if (i + 1) % 100 == 0:
                    print(f'{i+1}/{len(plan)} ok={ok} {time.time()-t0:.0f}s', flush=True)
    print(f'BATCH DONE {ok}/{len(plan)} in {time.time()-t0:.0f}s')
    from collections import Counter
    print(Counter((r.get('err') or '').split(' ')[0] for r in [] if False))
