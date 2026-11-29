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
      return {vw:innerWidth,vh:innerHeight,docH:document.documentElement.scrollHeight,
        overflowX:document.documentElement.scrollWidth-innerWidth,
        hero:r('.hero'),ask:r('.ask'),aif:r('.aif'),cond:r('.cond'),tabs:r('.vtabs'),map:r('#map'),
        notes:r('.notes'),detail:r('#detail'),card:r('.ncard'),panel:r('#aiPanel'),
        badImages:bad,cards:document.querySelectorAll('.ncard').length,
        summary:(document.querySelector('#summary')||{}).textContent}
    }""")


async def ai_run(page, q, tag):
    out = {}
    await page.fill('#aiq', '')
    await page.fill('#aiq', q)
    await page.click('#aigo')
    try:
        await page.wait_for_selector('#aiPanel .aicard, #aiPanel .aiempty', timeout=25000)
    except Exception as e:
        out['waitErr'] = str(e)[:120]
    await page.wait_for_timeout(500)
    out['state'] = await page.evaluate("""()=>({
      tags:[...document.querySelectorAll('#aiPanel .aitag')].map(t=>t.querySelector('b').textContent),
      cards:[...document.querySelectorAll('#aiPanel .aicard')].length,
      names:[...document.querySelectorAll('#aiPanel .aicard .nm')].map(e=>e.textContent.trim()),
      why:[...document.querySelectorAll('#aiPanel .aicard .rs')].map(e=>e.textContent.trim()),
      head:(document.querySelector('#aiPanel .aiph h2')||{}).textContent,
      note:(document.querySelector('#aiPanel .ainote')||{}).textContent||'',
      mt:[...document.querySelectorAll('#aiPanel .aicard .mt')].map(e=>e.textContent.trim()),
      imgs:[...document.querySelectorAll('#aiPanel .aicard img')].length,
      broken:[...document.querySelectorAll('#aiPanel .aicard img')].filter(i=>i.complete&&i.naturalWidth===0).length,
      summary:(document.querySelector('#summary')||{}).textContent,
      sido:(document.querySelector('#sido')||{}).value,
      sg:(document.querySelector('#sigungu')||{}).value,
      genre:(()=>{const b=document.querySelector('#genres .chip.on');return b?b.textContent.trim():''})(),
      overflowX:document.documentElement.scrollWidth-innerWidth
    })""")
    # panel screenshot at top of page
    await page.evaluate("()=>window.scrollTo(0,0)")
    await page.wait_for_timeout(300)
    await page.screenshot(path=f'{SHOT}/v5-{tag}-panel.png', full_page=False)
    out['why'] = out['state'].get('why')
    # click first card -> detail
    if out['state']['cards']:
        await page.locator('#aiPanel .aicard').first.click()
        await page.wait_for_timeout(700)
        out['detail'] = await page.evaluate("""()=>({
          name:(document.querySelector('#detail .dn')||{}).textContent||'',
          cta:[...document.querySelectorAll('#detail .cta a,#detail .cta button')].map(a=>a.textContent.trim()),
          hash:location.hash
        })""")
    out['metrics'] = await metrics(page)
    await page.screenshot(path=f'{SHOT}/v5-{tag}.png', full_page=False)
    return out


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
        await page.goto(f"http://127.0.0.1:{SRV['port']}/index.html?v={name}{os.getpid()}", wait_until='networkidle')
        await page.wait_for_timeout(1500)
        out['brand'] = await page.evaluate("()=>({brand:(document.querySelector('.brand')||{}).innerText,title:document.title,ogsite:document.querySelector('meta[property=\"og:site_name\"]').content,ogtitle:document.querySelector('meta[property=\"og:title\"]').content})")
        out['examples'] = await page.evaluate("()=>[...document.querySelectorAll('#aiChips [data-fill]')].map(b=>b.textContent)")
        out['first'] = await metrics(page)
        await page.screenshot(path=f'{SHOT}/v5-{name}-home.png', full_page=False)

        # 조립 칩 클릭 → 입력창에 담기는지 (v5.2: 예시 문장은 가이드 줄에서 즉시 실행)
        await page.locator('#aiChips [data-fill]').nth(1).click()
        out['chipFill'] = await page.evaluate("()=>document.querySelector('#aiq').value")
        if await page.is_visible('#aiGuide [data-ex]'):
            await page.locator('#aiGuide [data-ex]').first.click()
        else:
            await page.fill('#aiq', '오늘 저녁 성수 2인 5만원 이하 조용한 파스타, 예약 되는 곳')
            await page.click('#aigo')
        try:
            await page.wait_for_selector('#aiPanel .aicard', timeout=25000)
        except Exception as e:
            out['chipErr'] = str(e)[:100]
        await page.wait_for_timeout(400)
        out['chipRun'] = await page.evaluate("()=>({q:document.querySelector('#aiq').value,cards:document.querySelectorAll('#aiPanel .aicard').length,tags:[...document.querySelectorAll('#aiPanel .aitag b')].map(b=>b.textContent)})")

        # 쿼리 3종
        out['q1'] = await ai_run(page, '성수 분위기 좋은 파스타 5만원 이하', f'{name}-ai-result')
        out['q2'] = await ai_run(page, '강남역 혼밥 가성비', f'{name}-ai-solo')
        out['q3'] = await ai_run(page, '잠실 기념일 예약', f'{name}-ai-date')
        # 태그 하나 제거 → 재검색
        try:
            n0 = await page.evaluate("()=>document.querySelectorAll('#aiPanel .aicard').length")
            await page.locator('#aiPanel .aitag button').first.click()
            await page.wait_for_timeout(2500)
            out['tagRemove'] = await page.evaluate("()=>({q:document.querySelector('#aiq').value,tags:[...document.querySelectorAll('#aiPanel .aitag b')].map(b=>b.textContent),cards:document.querySelectorAll('#aiPanel .aicard').length})")
        except Exception as e:
            out['tagRemove'] = 'ERR ' + str(e)[:80]

        # 0건 → 완화
        out['q4'] = await ai_run(page, '성수 오마카세 1만원 이하 웨이팅 없는 곳', f'{name}-ai-relax')
        out['q5'] = await ai_run(page, '을지로 노포 웨이팅 없는 곳', f'{name}-ai-nopo')
        out['q6'] = await ai_run(page, '연남동 카페', f'{name}-ai-dong')
        out['q7'] = await ai_run(page, '부산 해운대 해산물 3만원 이하', f'{name}-ai-busan')
        out['q8'] = await ai_run(page, '전국 오마카세 10만원 이상', f'{name}-ai-national')

        # 뷰 전환 연동 확인
        await page.locator('#vtabs button[data-v="list"]').click()
        await page.wait_for_timeout(900)
        out['list'] = await page.evaluate("()=>({rows:document.querySelectorAll('#listBody .lrow').length,sub:(document.querySelector('#listSub')||{}).textContent})")
        await page.screenshot(path=f'{SHOT}/v5-{name}-list.png', full_page=False)
        await page.locator('#vtabs button[data-v="map"]').click()
        await page.wait_for_timeout(2200)
        out['map'] = await page.evaluate("()=>({pins:document.querySelectorAll('#lmap path.leaflet-interactive').length,sub:(document.querySelector('#lmapSub')||{}).textContent})")
        await page.screenshot(path=f'{SHOT}/v5-{name}-map.png', full_page=False)
        await page.locator('#vtabs button[data-v="home"]').click()
        await page.wait_for_timeout(600)

        # 조건 초기화
        try:
            await page.locator('#aiPanel [data-aiview="reset"]').click()
            await page.wait_for_timeout(1200)
            out['reset'] = await page.evaluate("()=>({panel:document.querySelector('#aiPanel').className,q:document.querySelector('#aiq').value,sido:document.querySelector('#sido').value,cards:document.querySelectorAll('.ncard').length})")
        except Exception as e:
            out['reset'] = 'ERR ' + str(e)[:80]

        out['errors'] = errs[:10]
        out['failedReq'] = [u for u in failed if not any(k in u for k in ('kakaocdn', 'catchtable', 'tabling', 'cloudfront'))][:8]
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
