import os
os.environ.setdefault('LD_LIBRARY_PATH',
                      '/workspace/chromedeps/usr/lib/x86_64-linux-gnu:/workspace/syslibs/usr/lib/x86_64-linux-gnu')
import asyncio, threading, functools, http.server, socketserver, json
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
  names:[...document.querySelectorAll('#aiPanel .aicard .nm')].map(e=>e.textContent.replace(/^\\d\\d/,'').trim()),
  tags:[...document.querySelectorAll('#aiPanel .aitag b')].map(b=>b.textContent),
  quick:[...document.querySelectorAll('#aiPanel .aiquick button')].map(b=>b.textContent.trim()),
  pgn:(document.querySelector('#aiPanel .aipg')||{}).textContent||'',
  note:(document.querySelector('#aiPanel .ainote')||{}).textContent||'',
  toast:(document.querySelector('#toast')||{}).textContent||'',
  overflowX:document.documentElement.scrollWidth-innerWidth,
  shareBtn:!!document.querySelector('#aiPanel [data-share]'),
  saveBtn:!!document.querySelector('#aiPanel [data-saveimg]')
})"""

INPUT_JS = """()=>({
  val:(document.querySelector('#aiq')||{}).value||'',
  ph:(document.querySelector('#aiq')||{}).placeholder||'',
  guide:(document.querySelector('#aiGuide')||{}).textContent.replace(/\\s+/g,' ').trim(),
  chips:[...document.querySelectorAll('#aiChips button[data-fill]')].map(b=>b.dataset.fill),
  chipKind:[...document.querySelectorAll('#aiChips button[data-fill]')].map(b=>b.dataset.kind),
  segs:[...document.querySelectorAll('#aiChips .aiseg')].length,
  hint:(document.querySelector('#aiHint')||{}).textContent||'',
  panelOn:!!document.querySelector('#aiPanel.on')
})"""


async def ask(page, q):
    await page.fill('#aiq', '')
    await page.fill('#aiq', q)
    await page.click('#aigo')
    await page.wait_for_selector('#aiPanel .aicard, #aiPanel .aiempty', timeout=30000)
    await page.wait_for_timeout(500)
    d = await page.evaluate(PANEL_JS)
    d['intent'] = await page.evaluate("()=>({kws:AI.intent.kws,genres:AI.intent.genres,moods:AI.intent.moods,party:AI.intent.party,price:AI.intent.price,buckets:AI.intent.buckets,area:AI.intent.areaLabel,station:AI.intent.station?AI.intent.station.n:null,dongs:AI.intent.dongs})")
    return d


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
        dls = []
        page.on('download', lambda d: dls.append(d.suggested_filename))
        await page.goto(f"http://127.0.0.1:{SRV['port']}/index.html?qa=v52{name}{os.getpid()}",
                        wait_until='networkidle')
        await page.wait_for_timeout(1200)

        # ---- 1. input UX ----
        out['input'] = await page.evaluate(INPUT_JS)
        if mobile:
            await page.screenshot(path=f'{SHOT}/v5_2-mobile-home.png')
            out['mobileHome'] = await page.evaluate("""()=>{
              const r=s=>{const e=document.querySelector(s);if(!e)return null;const b=e.getBoundingClientRect();return {y:Math.round(b.top+scrollY),h:Math.round(b.height)}};
              return {ask:r('#ask'),map:r('.mapwrap'),notes:r('.notes'),firstCard:r('.ncard'),vh:innerHeight,overflowX:document.documentElement.scrollWidth-innerWidth}
            }""")
        out['shape'] = await page.evaluate("""()=>{
          const r=s=>{const e=document.querySelector(s);if(!e)return null;const b=e.getBoundingClientRect();return {y:Math.round(b.top+scrollY),h:Math.round(b.height),w:Math.round(b.width)}};
          return {ask:r('#ask'), field:r('.aif'), guide:r('#aiGuide'), chips:r('#aiChips'), cond:r('.cond'), map:r('.mapwrap'), notes:r('.notes'), firstCard:r('.ncard'), vh:innerHeight}
        }""")

        # builder chip fills input (does not run)
        await page.click('#aiChips [data-fill="파스타"]')
        await page.wait_for_timeout(250)
        chip1 = await page.evaluate(INPUT_JS)
        await page.click('#aiChips [data-fill="2인 5만"]')
        await page.wait_for_timeout(200)
        chip2 = await page.evaluate(INPUT_JS)
        await page.click('#aiChips [data-fill="조용한"]')
        await page.wait_for_timeout(200)
        chip3 = await page.evaluate(INPUT_JS)
        out['chipFill'] = {'afterMenu': chip1['val'], 'afterParty': chip2['val'], 'afterMood': chip3['val'],
                           'panelStayedClosed': not chip3['panelOn'], 'hint': chip3['hint']}
        # run the assembled query
        await page.click('#aigo')
        await page.wait_for_selector('#aiPanel .aicard, #aiPanel .aiempty', timeout=30000)
        await page.wait_for_timeout(400)
        out['chipRun'] = await page.evaluate(PANEL_JS)

        # party chip replaces previous party phrase
        await page.click('#aiChips [data-fill="4인 10만"]')
        await page.wait_for_timeout(200)
        out['chipPartyReplace'] = (await page.evaluate(INPUT_JS))['val']

        # example sentence chip runs immediately (desktop only — hidden on mobile by design)
        out['agrunVisible'] = await page.is_visible('#aiGuide .agrun')
        if out['agrunVisible']:
            await page.click('#aiGuide .agrun')
            await page.wait_for_selector('#aiPanel .aicard, #aiPanel .aiempty', timeout=30000)
            await page.wait_for_timeout(400)
            out['exampleRun'] = await page.evaluate(PANEL_JS)
        else:
            await page.fill('#aiq', '오늘 저녁 성수 2인 5만원 이하 조용한 파스타, 예약 되는 곳')
            await page.click('#aigo')
            await page.wait_for_selector('#aiPanel .aicard, #aiPanel .aiempty', timeout=30000)
            await page.wait_for_timeout(400)
            out['exampleRun'] = await page.evaluate(PANEL_JS)

        # ---- 2. parser: specific sentences ----
        qs = ['오늘 저녁 성수 2인 5만원 이하 느낌 좋은 조용한 식당',
              '강남역 4인 회식 룸 예약',
              '잠실 부모님 모시고 갈 한식']
        out['queries'] = []
        for q in qs:
            r = await ask(page, q)
            r['q'] = q
            out['queries'].append(r)
        if not mobile:
            await page.evaluate("()=>document.querySelector('#aiPanel').scrollIntoView({block:'start'})")
            await page.wait_for_timeout(350)
            await page.screenshot(path=f'{SHOT}/v5_2-desktop-specific.png')

        # stopword sanity: no filler token should reach keyword scoring
        out['stopwordKws'] = await page.evaluate("""()=>{
          const bad=['식당','맛집','곳','추천','오늘','저녁','해줘','이하'];
          return {kws:AI.intent.kws, hit:AI.intent.kws.filter(t=>bad.includes(t))}
        }""")

        # ---- 3. quick add chip re-search ----
        before = await page.evaluate(PANEL_JS)
        await page.click('#aiPanel [data-addm="value"]')
        await page.wait_for_timeout(1600)
        after = await page.evaluate(PANEL_JS)
        out['quickAdd'] = {'beforeTags': before['tags'], 'afterTags': after['tags'],
                           'afterMoods': await page.evaluate("()=>AI.intent.moods"),
                           'raw': await page.evaluate("()=>AI.intent.raw"), 'cards': after['cards']}

        # ---- 4. image save: canvas poster ----
        out['poster'] = await page.evaluate("""async()=>{
          const res={};
          try{
            const m=posterModel('ai');const c=drawPoster(m);
            const b=await new Promise(r=>c.toBlob(r,'image/png'));
            res.ai={w:c.width,h:c.height,size:b?b.size:0,type:b?b.type:''};
          }catch(e){res.ai={err:String(e)}}
          try{
            const m2=posterModel('list');const c2=drawPoster(m2);
            const b2=await new Promise(r=>c2.toBlob(r,'image/png'));
            res.list={w:c2.width,h:c2.height,size:b2?b2.size:0};
          }catch(e){res.list={err:String(e)}}
          return res;
        }""")
        # detail poster with remote photo (CORS may fail -> monogram fallback, blob must still exist)
        await page.click('#aiPanel .aicard')
        await page.wait_for_timeout(900)
        out['detail'] = await page.evaluate("""async()=>{
          const has=!!document.querySelector('#detail');
          const btns=[...document.querySelectorAll('#detail .cta button')].map(b=>b.textContent.trim());
          let res={btns:btns};
          try{
            const m=posterModel('detail');
            res.photo=!!m.photo;
            const c=drawPoster(m);
            const b=await new Promise(r=>c.toBlob(r,'image/png'));
            res.size=b?b.size:0;
          }catch(e){res.err=String(e)}
          return res;
        }""")

        # save button -> preview overlay + download attempt
        await page.click('#detail [data-saveimg]')
        await page.wait_for_timeout(1800)
        out['saveImage'] = await page.evaluate("""()=>({
          preview:!!document.querySelector('#shprev.on'),
          imgW:(document.querySelector('#shprevImg')||{}).naturalWidth||0,
          dlName:(document.querySelector('#shprevDl')||{}).getAttribute?document.querySelector('#shprevDl').getAttribute('download'):'',
          toast:(document.querySelector('#toast')||{}).textContent||''
        })""")
        out['downloads'] = dls[:6]
        if mobile:
            await page.screenshot(path=f'{SHOT}/v5_2-mobile-image.png')
        else:
            await page.screenshot(path=f'{SHOT}/v5_2-desktop-image.png')
        # close preview
        await page.click('#shprev [data-shprev="close"]')
        await page.wait_for_timeout(250)
        out['previewClosed'] = await page.evaluate("()=>!document.querySelector('#shprev.on')")

        # ---- 5. kakao send: share sheet stub + copy fallback ----
        await page.evaluate("""()=>{window.__shareCalls=[];
          Object.defineProperty(navigator,'share',{configurable:true,value:async d=>{window.__shareCalls.push(d);return undefined}});
          Object.defineProperty(navigator,'canShare',{configurable:true,value:()=>false});
        }""")
        await page.click('#aiPanel [data-share]')
        await page.wait_for_timeout(900)
        out['shareSheet'] = await page.evaluate("""()=>{
          const c=window.__shareCalls[0]||null;
          return c?{title:c.title,hasText:!!c.text,textHead:(c.text||'').slice(0,48),url:c.url}:null;
        }""")
        # fallback: no web share API at all
        await page.evaluate("""()=>{try{delete navigator.share}catch(e){};try{delete navigator.canShare}catch(e){}}""")
        await page.evaluate("()=>{try{Object.defineProperty(navigator,'share',{configurable:true,value:undefined})}catch(e){}}")
        await page.click('#aiPanel [data-share]')
        await page.wait_for_timeout(600)
        out['shareFallback'] = {'toast': await page.evaluate("()=>(document.querySelector('#toast')||{}).textContent||''"),
                                'copyOk': await page.evaluate("()=>{const s=sharePayload('ai');return !!(s.text&&s.text.length>20)}")}
        if mobile:
            await page.screenshot(path=f'{SHOT}/v5_2-mobile-share.png')

        # ---- 6. mobile specific screenshot ----
        if mobile:
            await ask(page, '오늘 저녁 성수 2인 5만원 이하 느낌 좋은 조용한 식당')
            await page.evaluate("()=>document.querySelector('#aiPanel').scrollIntoView({block:'start'})")
            await page.wait_for_timeout(400)
            await page.screenshot(path=f'{SHOT}/v5_2-mobile-specific.png')
            await page.screenshot(path=f'{SHOT}/v5_2-mobile-specific-full.png', full_page=True)
            await page.evaluate("()=>window.scrollTo(0,0)")
            await page.wait_for_timeout(400)
            out['mobileAfter'] = await page.evaluate("()=>document.documentElement.scrollWidth-innerWidth")

        out['errors'] = errs[:12]
        out['overflowX'] = await page.evaluate("()=>document.documentElement.scrollWidth-innerWidth")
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
    with open(f'{SHOT}/v5_2.json', 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


asyncio.run(main())
