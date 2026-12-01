"""Firebase Hosting REST 배포 (fnb-curator). 키 파일은 읽기만 하고 절대 출력/커밋하지 않는다.

사용:
  python3 firebase_deploy.py init
  python3 firebase_deploy.py upload        # 300초 제한에 맞춰 반복 호출 가능
  python3 firebase_deploy.py finalize
  python3 firebase_deploy.py release
  python3 firebase_deploy.py status
"""
import base64, gzip, hashlib, io, json, os, sys, time, threading
from concurrent.futures import ThreadPoolExecutor
import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

SITE = 'fnb-curator'
PUBLIC = '/workspace/fnb-curator/public'
KEY = '/workspace/downloads/fnb-curator-firebase-adminsdk-fbsvc-5667d4e7fb.json'
STATE = '/workspace/fnb-curator/build/fb_state.json'
API = 'https://firebasehosting.googleapis.com/v1beta1'


def token():
    sa = json.load(open(KEY))
    now = int(time.time())
    header = {'alg': 'RS256', 'typ': 'JWT'}
    claim = {
        'iss': sa['client_email'],
        'scope': 'https://www.googleapis.com/auth/firebase https://www.googleapis.com/auth/cloud-platform',
        'aud': 'https://oauth2.googleapis.com/token',
        'iat': now, 'exp': now + 3600,
    }
    def b64(o):
        return base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b'=')
    signing_input = b64(header) + b'.' + b64(claim)
    key = serialization.load_pem_private_key(sa['private_key'].encode(), password=None)
    sig = key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    jwt = (signing_input + b'.' + base64.urlsafe_b64encode(sig).rstrip(b'=')).decode()
    r = requests.post('https://oauth2.googleapis.com/token', data={
        'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer',
        'assertion': jwt}, timeout=30)
    if r.status_code != 200:
        raise SystemExit('token error %s %s' % (r.status_code, r.text[:300]))
    return r.json()['access_token']


def hdr(tok):
    return {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'}


def files_map():
    out = {}
    for root, dirs, fs in os.walk(PUBLIC):
        for f in fs:
            p = os.path.join(root, f)
            rel = '/' + os.path.relpath(p, PUBLIC).replace(os.sep, '/')
            if rel.startswith('/.') or '/.git' in rel:
                continue
            h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            out[rel] = (h, p)
    return out


def cmd_init():
    tok = token()
    fm = files_map()
    print('files', len(fm))
    body = {'files': {k: v[0] for k, v in fm.items()}}
    r = requests.post(API + '/sites/%s/versions' % SITE, headers=hdr(tok), json={}, timeout=60)
    if r.status_code >= 300:
        raise SystemExit('create version %s %s' % (r.status_code, r.text[:400]))
    ver = r.json()['name']
    print('version', ver)
    r = requests.post(API + '/%s:populateFiles' % ver, headers=hdr(tok), json=body, timeout=180)
    if r.status_code >= 300:
        raise SystemExit('populate %s %s' % (r.status_code, r.text[:400]))
    j = r.json()
    need = j.get('uploadRequiredHashes') or []
    state = {'version': ver, 'uploadUrl': j['uploadUrl'], 'hashes': need,
             'map': {k: v[0] for k, v in fm.items()}, 'paths': {v[0]: v[1] for v in fm.values()},
             'done': [], 'finalized': False}
    json.dump(state, open(STATE, 'w'))
    print('need upload', len(need))


def cmd_upload():
    st = json.load(open(STATE))
    tok = token()
    todo = [h for h in st['hashes'] if h not in set(st['done'])]
    print('remaining', len(todo))
    lock = threading.Lock()
    fails = []
    t0 = time.time()

    def up(h):
        p = st['paths'][h]
        raw = open(p, 'rb').read()
        data = gzip.compress(raw)
        r = requests.put(st['uploadUrl'] + '/' + h, data=data,
                         headers={'Authorization': 'Bearer ' + tok,
                                  'Content-Type': 'application/octet-stream',
                                  'Content-Encoding': 'gzip'}, timeout=120)
        if r.status_code < 300:
            with lock:
                st['done'].append(h)
            return True
        import re as _re
        b = _re.sub(r'<[^>]+>', ' ', r.text or '')
        b = _re.sub(r'\s+', ' ', b)[:120]
        with lock:
            fails.append((h, r.status_code, b))
        return r.status_code

    with ThreadPoolExecutor(max_workers=16) as ex:
        for i, res in enumerate(ex.map(up, todo)):
            if res is not True:
                print('upload fail', res)
            if i % 300 == 0:
                a = requests.post('https://oauth2.googleapis.com/token', data={}, timeout=1) if False else None
                print(' ', i, 'elapsed', round(time.time() - t0), 's', flush=True)
            if time.time() - t0 > 240:
                print('time budget reached, saving state')
                break
    json.dump(st, open(STATE, 'w'))
    print('done total', len(st['done']), '/', len(st['hashes']), 'fails', len(fails))
    for f in fails[:3]:
        print('  fail sample', f[1], f[2])


def cmd_finalize():
    st = json.load(open(STATE))
    tok = token()
    r = requests.post(API + '/%s:finalize' % st['version'], headers=hdr(tok), json={}, timeout=120)
    print('finalize', r.status_code, r.text[:200])
    if r.status_code < 300:
        st['finalized'] = True
        json.dump(st, open(STATE, 'w'))


def cmd_release():
    st = json.load(open(STATE))
    tok = token()
    body = {'message': '맛.zip 6권역 · B/W 리뉴얼', 'versionName': st['version']}
    r = requests.post(API + '/sites/%s/channels/live/releases' % SITE, headers=hdr(tok),
                      json=body, timeout=120)
    print('release', r.status_code, r.text[:300])


def cmd_status():
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    print({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in st.items()
           if k in ('version', 'hashes', 'done', 'finalized')})


if __name__ == '__main__':
    {'init': cmd_init, 'upload': cmd_upload, 'finalize': cmd_finalize,
     'release': cmd_release, 'status': cmd_status}[sys.argv[1]]()
