"""CN/TW 웹사이트 og:image 수집 (사진 없는 매장 보완)."""
import json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import requests

BASE = '/workspace/greater_china_fnb_db'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
BAD = re.compile(r'(logo|icon|favicon|sprite|placeholder|default|noimage|blank|avatar)', re.I)


def og_image(url):
    try:
        r = requests.get(url, headers={'User-Agent': UA, 'Accept-Language': 'ko,en;q=0.8'},
                         timeout=8, allow_redirects=True)
        if r.status_code >= 400 or 'text/html' not in r.headers.get('content-type', ''):
            return None
        t = r.text[:400000]
        for pat in (r'<meta[^>]+property=["\']og:image(?::secure_url)?["\'][^>]+content=["\']([^"\']+)',
                    r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image',
                    r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)'):
            m = re.search(pat, t, re.I)
            if m:
                u = m.group(1).strip()
                if u.startswith('//'):
                    u = 'https:' + u
                if not u.startswith('http') or BAD.search(u):
                    continue
                return u
        return None
    except Exception:
        return None


def run(track, limit=None):
    df = pd.read_parquet(os.path.join(BASE, 'data/%s.parquet' % track))
    todo = []
    for row in df.itertuples(index=False):
        r = row._asdict()
        if r.get('photo_url'):
            continue
        w = r.get('google_website')
        if not isinstance(w, str) or not w.startswith('http'):
            continue
        if any(d in w for d in ('facebook.com', 'instagram.com', 'youtube.com', 'tripadvisor')):
            continue
        todo.append((r['place_uid'], w))
    if limit:
        todo = todo[:limit]
    print(track, 'candidates', len(todo), flush=True)
    out = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for (uid, w), img in zip(todo, ex.map(lambda x: og_image(x[1]), todo)):
            if img:
                out[uid] = img
    print(track, 'found', len(out), flush=True)
    return out


if __name__ == '__main__':
    res = {}
    for t in sys.argv[1:] or ['china_mainland', 'taiwan']:
        res[t] = run(t, int(os.environ.get('LIMIT','0')) or None)
    p = '/workspace/fnb-curator/build/gx/website_photos.json'
    old = {}
    if os.path.exists(p):
        old = json.load(open(p))
    old.update(res)
    json.dump(old, open(p, 'w'), ensure_ascii=False, indent=1)
