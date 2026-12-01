"""Firebase Hosting REST 배포 (fnb-curator).

해시 = sha256(gzip(file)), 업로드 본문 = gzip 바이트 (Content-Encoding 헤더 없이).
키 파일은 읽기만 하고 출력/커밋하지 않는다.
"""
import base64, gzip, hashlib, json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

SITE = 'fnb-curator'
PUBLIC = '/workspace/fnb-curator/public'
KEY = '/workspace/downloads/fnb-curator-firebase-adminsdk-fbsvc-5667d4e7fb.json'
STATE = '/workspace/fnb-curator/build/fb_state3.json'
API = 'https://firebasehosting.googleapis.com/v1beta1'
_TOK = {'v': None, 't': 0}


def token():
    if _TOK['v'] and time.time() - _TOK['t'] < 2400:
        return _TOK['v']
    sa = json.load(open(KEY))
    now = int(time.time())
    b64 = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b'=')
    signing = b64({'alg': 'RS256', 'typ': 'JWT'}) + b'.' + b64({
        'iss': sa['client_email'],
        'scope': 'https://www.googleapis.com/auth/firebase https://www.googleapis.com/auth/cloud-platform',
        'aud': 'https://oauth2.googleapis.com/token', 'iat': now, 'exp': now + 3600})
    key = serialization.load_pem_private_key(sa['private_key'].encode(), password=None)
    sig = key.sign(signing, padding.PKCS1v15(), hashes.SHA256())
    jwt = (signing + b'.' + base64.urlsafe_b64encode(sig).rstrip(b'=')).decode()
    r = requests.post('https://oauth2.googleapis.com/token', data={
        'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer', 'assertion': jwt}, timeout=30)
    if r.status_code != 200:
        raise SystemExit('token error %s' % r.status_code)
    _TOK['v'] = r.json()['access_token']; _TOK['t'] = time.time()
    return _TOK['v']


H = lambda: {'Authorization': 'Bearer ' + token(), 'Content-Type': 'application/json'}


def collect():
    files, paths = {}, {}
    for root, dirs, fs in os.walk(PUBLIC):
        for f in fs:
            p = os.path.join(root, f)
            rel = '/' + os.path.relpath(p, PUBLIC).replace(os.sep, '/')
            if rel.startswith('/.') or '/.git' in rel:
                continue
            gz = gzip.compress(open(p, 'rb').read(), 9, mtime=0)
            h = hashlib.sha256(gz).hexdigest()
            files[rel] = h
            paths[h] = p
    return files, paths


def cmd_init():
    files, paths = collect()
    print('files', len(files))
    r = requests.post(API + '/sites/%s/versions' % SITE, headers=H(), json={}, timeout=60)
    ver = r.json()['name']
    r = requests.post(API + '/%s:populateFiles' % ver, headers=H(), json={'files': files}, timeout=180)
    j = r.json()
    need = j.get('uploadRequiredHashes') or []
    state = {'version': ver, 'uploadUrl': j['uploadUrl'], 'hashes': need,
             'paths': {h: paths[h] for h in need}, 'done': []}
    json.dump(state, open(STATE, 'w'))
    print('version', ver, 'need', len(need))


def cmd_upload():
    st = json.load(open(STATE))
    done = set(st['done'])
    todo = [h for h in st['hashes'] if h not in done]
    print('remaining', len(todo), flush=True)
    lock = threading.Lock()
    fails = []
    t0 = time.time()
    stop = threading.Event()

    def up(h):
        if stop.is_set():
            return False
        p = st['paths'][h]
        body = gzip.compress(open(p, 'rb').read(), 9, mtime=0)
        try:
            r = requests.put(st['uploadUrl'] + '/' + h, data=body, timeout=90,
                             headers={'Authorization': 'Bearer ' + token(),
                                      'Content-Type': 'application/octet-stream'})
        except Exception as e:
            return 'ERR'
        if r.status_code < 300:
            with lock:
                st['done'].append(h)
            return True
        with lock:
            if len(fails) < 5:
                fails.append((h, r.status_code, re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', r.text or ''))[:100]))
        return r.status_code

    with ThreadPoolExecutor(max_workers=24) as ex:
        for i, res in enumerate(ex.map(up, todo)):
            if i % 500 == 0:
                print(' ', i, 'elapsed', round(time.time() - t0), 'fails', len(fails), flush=True)
            if time.time() - t0 > 235:
                stop.set()
    st['done'] = list(set(st['done']))
    json.dump(st, open(STATE, 'w'))
    print('done', len(st['done']), '/', len(st['hashes']), 'fails', len(fails))
    for f in fails:
        print('  ', f)


def cmd_finalize():
    st = json.load(open(STATE))
    vid = st['version'].split('/')[-1]
    r = requests.patch(API + '/sites/%s/versions/%s?updateMask=status' % (SITE, vid), headers=H(),
                       json={'status': 'FINALIZED'}, timeout=180)
    print('finalize', r.status_code, (r.text or '')[:160])


def cmd_release():
    st = json.load(open(STATE))
    vid = st['version'].split('/')[-1]
    r = requests.post(API + '/sites/%s/channels/live/releases' % SITE, headers=H(),
                      json={'version': {'name': vid}, 'message': '6권역 통합 · B/W 리뉴얼'}, timeout=180)
    print('release', r.status_code, r.text[:300])


def cmd_status():
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    print({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in st.items()
           if k in ('version', 'hashes', 'done')})


if __name__ == '__main__':
    {'init': cmd_init, 'upload': cmd_upload, 'finalize': cmd_finalize,
     'release': cmd_release, 'status': cmd_status}[sys.argv[1]]()
