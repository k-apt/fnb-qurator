import asyncio, threading, functools, http.server, socketserver, os, json, sys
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


async def metrics(page):
    return await page.evaluate("""()=>{
      const r=s=>{const e=document.querySelector(s);if(!e)return null;const b=e.getBoundingClientRect();
        return {top:Math.round(b.top),bottom:Math.round(b.bottom),w:Math.round(b.width),h:Math.round(b.height)}};
      const imgs=[...document.querySelectorAll('img')];
      const bad=imgs.filter(i=>i.complete&&i.naturalWidth===0).length;
      const noimg=imgs.filter(i=>(i.currentSrc||i.src||'').includes('noimage')).length;
      return {vw:innerWidth,vh:innerHeight,docH:document.documentElement.scrollHeight,
        overflowX:document.documentElement.scrollWidth-innerWidth,
        hero:r('.hero'),cond:r('.cond'),tabs:r('.vtabs'),map:r('#map'),notes:r('.notes'),
        detail:r('#detail'),sum:r('#summary'),card:r('.ncard'),
        imgs:imgs.length,badImages:bad,noimage:noimg,
        cards:document.querySelectorAll('.ncard').length,
        summary:(document.querySelector('#summary')||{}).textContent,
        count:(document.querySelector('#noteCount')||{}).textContent}
    }""")


async def run(name, w, h, mobile):
    out = {}
    async with async_playwright() as p:
        br = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await br.new_context(viewport={'width': w, 'height': h},
                                   device_scale_factor=2 if mobile else 1,
                                   is_mobile=mobile, has_touch=mobile,
                                   permissions=['clipboard-read', 'clipboard-write'])
        page = await ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
        failed = []
        page.on('requestfailed', lambda r: failed.append(r.url))
        url = f"http://127.0.0.1:{SRV['port']}/index.html?v={name}{os.getpid()}"
        await page.goto(url, wait_until='networkidle')
        await page.wait_for_timeout(1200)
        out['first'] = await metrics(page)
        await page.screenshot(path=f'{SHOT}/v4-{name}-home.png', full_page=False)

        # 노트 첫 카드 클릭 → 상세
        if await page.locator('.ncard').count():
            await page.locator('.ncard').first.click()
            await page.wait_for_timeout(700)
            out['afterCard'] = await metrics(page)
            sel = await page.evaluate("()=>{const d=document.querySelector('#detail');return d?d.innerText.slice(0,300):''}")
            out['detailText'] = sel
            out['hasCTA'] = await page.evaluate("()=>!!document.querySelector('#detail .cta a')")
            out['ctaLinks'] = await page.evaluate("()=>[...document.querySelectorAll('#detail .cta a,#detail .cta button')].map(a=>a.textContent.trim()+'|'+(a.getAttribute('href')||''))")
            await page.screenshot(path=f'{SHOT}/v4-{name}-detail.png', full_page=False)

        # 세부 필터 시트
        await page.locator('#fbtn').click()
        await page.wait_for_timeout(500)
        out['sheetOpen'] = await page.evaluate("()=>document.querySelector('#fsheet').classList.contains('on')")
        await page.screenshot(path=f'{SHOT}/v4-{name}-filter.png', full_page=False)
        await page.locator('#sido').select_option('서울')
        await page.wait_for_timeout(900)
        await page.locator('#sigungu').select_option('성동구')
        await page.wait_for_timeout(1500)
        out['seongsu'] = await metrics(page)
        out['dongChips'] = await page.evaluate("()=>[...document.querySelectorAll('#dongs .chip')].slice(0,6).map(b=>b.textContent.trim())")
        out['stationChips'] = await page.evaluate("()=>[...document.querySelectorAll('#stations .chip')].slice(0,6).map(b=>b.textContent.trim())")
        # 동 선택
        dn = page.locator('#dongs .chip[data-d]').first
        if await page.locator('#dongs .chip[data-d]').count() > 1:
            await page.locator('#dongs .chip[data-d]').nth(1).click()
            await page.wait_for_timeout(500)
        out['afterDong'] = await metrics(page)
        await page.screenshot(path=f'{SHOT}/v4-{name}-filter-seongsu.png', full_page=False)
        await page.locator('#fapply').click()
        await page.wait_for_timeout(600)
        await page.screenshot(path=f'{SHOT}/v4-{name}-seongsu.png', full_page=False)

        # 리스트 뷰
        await page.locator('#vtabs button[data-v="list"]').click()
        await page.wait_for_timeout(800)
        out['list'] = await page.evaluate("()=>({rows:document.querySelectorAll('#listBody .lrow').length,sub:document.querySelector('#listSub').textContent})")
        await page.screenshot(path=f'{SHOT}/v4-{name}-list.png', full_page=False)

        # 지도 뷰
        await page.locator('#vtabs button[data-v="map"]').click()
        await page.wait_for_timeout(2500)
        out['map'] = await page.evaluate("""()=>({pins:document.querySelectorAll('#lmap path.leaflet-interactive').length,
            sub:(document.querySelector('#lmapSub')||{}).textContent,
            tiles:document.querySelectorAll('#lmap img.leaflet-tile').length,
            h:(document.querySelector('#lmap')||{}).clientHeight})""")
        await page.screenshot(path=f'{SHOT}/v4-{name}-map.png', full_page=False)
        # 핀 클릭
        pins = page.locator('#lmap path.leaflet-interactive')
        if await pins.count():
            await pins.first.click(force=True)
            await page.wait_for_timeout(700)
            out['mapDetail'] = await page.evaluate("()=>document.querySelector('#mapDetail').innerText.slice(0,160)")
            await page.screenshot(path=f'{SHOT}/v4-{name}-map-pin.png', full_page=False)

        # 비교
        await page.locator('#vtabs button[data-v="vs"]').click()
        await page.wait_for_timeout(800)
        out['vs'] = await page.evaluate("()=>({cards:document.querySelectorAll('#vsBody .cmpc').length,sub:(document.querySelector('#vsSub')||{}).textContent})")
        await page.screenshot(path=f'{SHOT}/v4-{name}-vs.png', full_page=False)

        # 코스
        await page.locator('#vtabs button[data-v="course"]').click()
        await page.wait_for_timeout(800)
        out['course'] = await page.evaluate("()=>({steps:document.querySelectorAll('#courseBody .cstep').length})")
        await page.screenshot(path=f'{SHOT}/v4-{name}-course.png', full_page=False)

        # 찜 + 복사
        await page.locator('#vtabs button[data-v="home"]').click()
        await page.wait_for_timeout(700)
        fav = page.locator('.ncard .fav').first
        if await fav.count():
            await fav.click()
            await page.wait_for_timeout(400)
        out['favChip'] = await page.evaluate("()=>document.querySelector('#neigh [data-favfilter]').textContent.trim()")
        out['favStore'] = await page.evaluate("()=>localStorage.getItem('menu_fav_v1')?'yes':'no'")
        # 찜 필터
        await page.locator('#neigh [data-favfilter]').click()
        await page.wait_for_timeout(700)
        out['favMode'] = await metrics(page)
        await page.screenshot(path=f'{SHOT}/v4-{name}-fav.png', full_page=False)
        # 찜 해제(원복)
        await page.locator('#neigh [data-favfilter]').click()
        await page.wait_for_timeout(600)
        # 복사 버튼
        await page.locator('#vtabs button[data-v="course"]').click()
        await page.wait_for_timeout(700)
        try:
            await page.locator('#courseCopy').click()
            await page.wait_for_timeout(400)
            out['clip'] = (await page.evaluate("()=>navigator.clipboard.readText()"))[:160]
        except Exception as e:
            out['clip'] = 'ERR ' + str(e)[:80]
        # 상황 프리셋
        await page.locator('#vtabs button[data-v="home"]').click()
        await page.wait_for_timeout(500)
        await page.locator('#neigh [data-situ="nowait"]').click()
        await page.wait_for_timeout(600)
        out['situ'] = await metrics(page)
        await page.screenshot(path=f'{SHOT}/v4-{name}-situ.png', full_page=False)
        await page.locator('#neigh [data-situ="nowait"]').click()
        await page.wait_for_timeout(400)

        out['errors'] = errs[:8]
        out['failedReq'] = [u for u in failed if 'kakaocdn' not in u and 'catchtable' not in u and 'tabling' not in u and 'cloudfront' not in u][:8]
        await br.close()
    return out


async def main():
    os.makedirs(SHOT, exist_ok=True)
    threading.Thread(target=serve, daemon=True).start()
    while 'port' not in SRV:
        await asyncio.sleep(0.05)
    res = {}
    res['desktop1440'] = await run('desktop', 1440, 900, False)
    res['mobile390'] = await run('mobile', 390, 844, True)
    print(json.dumps(res, ensure_ascii=False, indent=1))


asyncio.run(main())
