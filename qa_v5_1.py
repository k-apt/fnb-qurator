import asyncio, threading, functools, http.server, socketserver, os, json
from playwright.async_api import async_playwright

ROOT = '/workspace/fnb-curator'
SHOT = os.path.join(ROOT, 'qa_shots')
SRV = {}


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    with socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT)) as h:
        SRV['port'] = h.server_address[1]
        h.serve_forever()


PANEL_JS = """()=>({
  head:(document.querySelector('#aiPanel .aiph h2')||{}).textContent||'',
  k:(document.querySelector('#aiPanel .aiph .k')||{}).textContent||'',
  cards:document.querySelectorAll('#aiPanel .aicard').length,
  ranks:[...document.querySelectorAll('#aiPanel .aicard .rank')].map(e=>e.textContent.trim()),
  names:[...document.querySelectorAll('#aiPanel .aicard .nm')].map(e=>e.textContent.replace(/^\\d\\d/,'').trim()),
  pgn:(document.querySelector('#aiPanel .aipg')||{}).textContent||'',
  rotHead:!!document.querySelector('#aiPanel .airot'),
  rotFoot:(document.querySelector('#aiPanel .aifoot .rot')||{}).textContent||'',
  footRot:(document.querySelector('#aiPanel .aifoot .rot em')||{}).textContent||'',
  tags:[...document.querySelectorAll('#aiPanel .aitag b')].map(b=>b.textContent),
  note:(document.querySelector('#aiPanel .ainote')||{}).textContent||'',
  toast:(document.querySelector('#toast')||{}).textContent||'',
  overflowX:document.documentElement.scrollWidth-innerWidth
})"""


async def ask(page, q):
    await page.fill('#aiq', '')
    await page.fill('#aiq', q)
    await page.click('#aigo')
    await page.wait_for_selector('#aiPanel .aicard, #aiPanel .aiempty', timeout=30000)
    await page.wait_for_timeout(450)
    return await page.evaluate(PANEL_JS)


async def rotate(page, times=1):
    out = []
    for _ in range(times):
        await page.click('#aiPanel .aifoot .rot')
        await page.wait_for_timeout(300)
        out.append(await page.evaluate(PANEL_JS))
    return out


async def run(name, w, h, mobile):
    out = {}
    async with async_playwright() as p:
        br = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await br.new_context(viewport={'width': w, 'height': h},
                                   device_scale_factor=2 if mobile else 1,
                                   is_mobile=mobile, has_touch=mobile)
        page = await ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
        await page.goto(f"http://127.0.0.1:{SRV['port']}/index.html?v={name}{os.getpid()}",
                        wait_until='networkidle')
        await page.wait_for_timeout(1200)
        out['og'] = await page.evaluate("""()=>({
          image:document.querySelector('meta[property="og:image"]').content,
          secure:document.querySelector('meta[property="og:image:secure_url"]').content,
          tw:document.querySelector('meta[name="twitter:image"]').content})""")

        # 1) rotation on a broad query
        q = '강남역 혼밥 가성비'
        a = await ask(page, q)
        out['q'] = q
        out['page1'] = a
        rots = await rotate(page, 3)
        out['rot'] = rots
        seq = [a['names']] + [r['names'] for r in rots]
        out['dupWithinPage'] = [len(s) - len(set(s)) for s in seq]
        if not mobile:
            await page.evaluate("()=>{const e=document.querySelector('#aiPanel');e.scrollIntoView({block:'start'})}")
            await page.wait_for_timeout(300)
            await page.screenshot(path=f'{SHOT}/v5_1-desktop-rotate.png', full_page=False)
        overlap = []
        for i in range(1, len(seq)):
            overlap.append(len(set(seq[i]) & set(seq[i - 1])))
        out['overlapConsecutive'] = overlap
        allnames = [n for s in seq for n in s]
        out['distinctAcross4'] = len(set(allnames))

        # wrap-around back to page 1
        pages = a['pgn']
        wrap = await rotate(page, 1)
        out['wrap'] = {'pgn': wrap[0]['pgn'], 'sameAsPage1': set(wrap[0]['names']) == set(a['names']), 'pages': pages}

        # 2) keyword sensitivity: same area/genre family, different menu word
        p1 = await ask(page, '성수 파스타')
        p2 = await ask(page, '성수 스테이크')
        out['kwPair'] = {'A': {'q': '성수 파스타', 'tags': p1['tags'], 'names': p1['names']},
                         'B': {'q': '성수 스테이크', 'tags': p2['tags'], 'names': p2['names']},
                         'same': p1['names'] == p2['names']}

        # 3) different query again -> avoid previous 5
        p3 = await ask(page, '성수 파스타 데이트')
        out['reQuery'] = {'tags': p3['tags'], 'names': p3['names'],
                          'overlapWithPrev': len(set(p3['names']) & set(p2['names']))}

        # 4) mobile rotation screenshot (fresh query on mobile)
        await ask(page, '성수 분위기 좋은 파스타 5만원 이하')
        if mobile:
            await page.click('#aiPanel .aifoot .rot')
            await page.wait_for_timeout(400)
            await page.evaluate("()=>{const e=document.querySelector('#aiPanel');e.scrollIntoView({block:'start'})}")
            await page.wait_for_timeout(300)
            await page.screenshot(path=f'{SHOT}/v5_1-mobile-rotate.png', full_page=False)
            out['mobileRot'] = await page.evaluate(PANEL_JS)
            await page.screenshot(path=f'{SHOT}/v5_1-mobile-rotate-full.png', full_page=True)

        # 5) no-result query still fine (no rotate button)
        e1 = await ask(page, '성수 오마카세 1만원 이하 웨이팅 없는 곳')
        out['relax'] = {'tags': e1['tags'], 'cards': e1['cards'], 'pgn': e1['pgn'], 'note': e1['note']}

        out['errors'] = errs[:10]
        await br.close()
    return out


async def main():
    os.makedirs(SHOT, exist_ok=True)
    threading.Thread(target=serve, daemon=True).start()
    while 'port' not in SRV:
        await asyncio.sleep(0.05)
    res = {}
    res['desktop1440'] = await run('d', 1440, 900, False)
    res['mobile390'] = await run('m', 390, 844, True)
    print(json.dumps(res, ensure_ascii=False, indent=1))


asyncio.run(main())
