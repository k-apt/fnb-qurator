import os
os.environ.setdefault('LD_LIBRARY_PATH',
                      '/workspace/chromedeps/usr/lib/x86_64-linux-gnu:/workspace/syslibs/usr/lib/x86_64-linux-gnu')
import asyncio, threading, functools, http.server, socketserver, json, sys
from playwright.async_api import async_playwright

ROOT = '/workspace/fnb-curator'
SHOT = os.path.join(ROOT, 'qa_shots')
os.makedirs(SHOT, exist_ok=True)
SRV = {}

IPHONE_UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1')

SHARE_STUB = """
window.__shares=[];
try{
  Object.defineProperty(navigator,'share',{configurable:true,value:function(data){
    const d=data||{};
    window.__shares.push({keys:Object.keys(d),
      hasTitle:Object.prototype.hasOwnProperty.call(d,'title'),
      hasText:Object.prototype.hasOwnProperty.call(d,'text'),
      hasUrl:Object.prototype.hasOwnProperty.call(d,'url'),
      title:d.title==null?null:String(d.title),
      files:(d.files||[]).map(f=>({name:f.name,type:f.type,size:f.size}))});
    return Promise.resolve();
  }});
  Object.defineProperty(navigator,'canShare',{configurable:true,value:function(d){
    return !!(d&&d.files&&d.files.length);
  }});
}catch(e){window.__stubErr=String(e)}
"""


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    with socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT)) as h:
        SRV['port'] = h.server_address[1]
        h.serve_forever()


def start_server():
    t = threading.Thread(target=serve, daemon=True)
    t.start()
    import time
    for _ in range(100):
        if 'port' in SRV:
            return
        time.sleep(0.05)


STATE_JS = """()=>{
  const el=document.querySelector('#shprev');
  const im=document.querySelector('#shprevImg');
  const sh=document.querySelector('#shprevShare');
  const dl=document.querySelector('#shprevDl');
  const box=el?el.querySelector('.shprev-in'):null;
  const b=box?box.getBoundingClientRect():null;
  return {
    on:!!(el&&el.classList.contains('on')),
    src:im?(im.currentSrc||im.src||'').slice(0,32):'',
    naturalW:im?im.naturalWidth:0, naturalH:im?im.naturalHeight:0,
    loaded:!!(im&&im.complete&&im.naturalWidth>0),
    renderedW:im?Math.round(im.getBoundingClientRect().width):0,
    tip:(document.querySelector('#shprevTip')||{}).innerText||'',
    tipBg:(document.querySelector('#shprevTip')?getComputedStyle(document.querySelector('#shprevTip')).backgroundColor:''),
    shareShown:!!(sh&&sh.offsetParent!==null),
    shareText:sh?sh.textContent.trim():'',
    dlText:dl?dl.textContent.trim():'',
    dlName:dl?dl.getAttribute('download'):'',
    dlHref:dl?(dl.getAttribute('href')||'').slice(0,32):'',
    closeBtn:!!document.querySelector('[data-shprev]'),
    modalTop:b?Math.round(b.top):0, modalH:b?Math.round(b.height):0,
    vh:innerHeight, overflowX:document.documentElement.scrollWidth-innerWidth,
    toast:(document.querySelector('#toast')||{}).textContent||'',
    boxScroll:box?box.scrollTop:-1
  }
}"""


async def run(name, w, h, mobile, stub=True):
    out = {'name': name, 'w': w, 'h': h, 'mobile': mobile, 'stub': stub}
    async with async_playwright() as p:
        br = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await br.new_context(viewport={'width': w, 'height': h},
                                   device_scale_factor=3 if mobile else 1,
                                   is_mobile=mobile, has_touch=mobile,
                                   user_agent=IPHONE_UA if mobile else None)
        if stub:
            await ctx.add_init_script(SHARE_STUB)
        page = await ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
        dls = []
        page.on('download', lambda d: dls.append(d.suggested_filename))
        await page.goto(f"http://127.0.0.1:{SRV['port']}/index.html?qa=saveux{name}-{os.getpid()}",
                        wait_until='networkidle')
        await page.wait_for_timeout(1400)

        out['ua'] = await page.evaluate("()=>navigator.userAgent.slice(0,60)")
        out['isIOS'] = await page.evaluate("()=>isIOSDevice()")

        # open a detail card the way a user does
        await page.click('.ncard')
        await page.wait_for_selector('#detail [data-saveimg]', timeout=15000)
        await page.wait_for_timeout(400)
        out['saveBtnText'] = (await page.inner_text('#detail [data-saveimg]')).strip()

        # click 📷 이미지 저장
        await page.click('#detail [data-saveimg]')
        await page.wait_for_selector('#shprev.on', timeout=45000)
        await page.wait_for_timeout(900)
        st = await page.evaluate(STATE_JS)
        out['afterClick'] = st
        out['downloadsBeforeButton'] = dls[:]

        # the big image must be a real inline PNG and fully within the modal
        out['imgCheck'] = await page.evaluate("""()=>{
          const im=document.querySelector('#shprevImg');
          const box=im.closest('.shprev-in');
          const ib=im.getBoundingClientRect(), bb=box.getBoundingClientRect();
          return {srcHead:(im.src||'').slice(0,30), len:(im.src||'').length,
                  inBox: ib.width<=bb.width+1, fitH: ib.height<=bb.height+2,
                  longPressOK: getComputedStyle(im).webkitTouchCallout||'n/a',
                  pointerEvents:getComputedStyle(im).pointerEvents};
        }""")

        # tap the share button -> must be files-only
        if st['shareShown']:
            await page.click('#shprevShare')
            await page.wait_for_timeout(700)
            out['shares'] = await page.evaluate("()=>window.__shares||[]")
        else:
            out['shares'] = 'button hidden'
        await page.screenshot(path=f'{SHOT}/saveux-{name}-modal.png')

        # tap download button -> a file download must fire (not before)
        await page.click('#shprevDl')
        await page.wait_for_timeout(1200)
        out['downloadsAfterButton'] = dls[:]

        # close
        await page.click('.shprev-close')
        await page.wait_for_timeout(300)
        out['closedOnX'] = await page.evaluate("()=>!document.querySelector('#shprev.on')")

        # second open: AI panel save path also goes through the same modal
        await page.evaluate("()=>{S.view='home';}")
        try:
            await page.fill('#aiq', '성수 조용한 파스타 2인 5만')
            await page.click('#aigo')
            await page.wait_for_selector('#aiPanel .aicard', timeout=30000)
            await page.wait_for_timeout(500)
            await page.click('#aiPanel [data-saveimg]')
            await page.wait_for_selector('#shprev.on', timeout=45000)
            await page.wait_for_timeout(700)
            out['aiPanel'] = await page.evaluate(STATE_JS)
            await page.screenshot(path=f'{SHOT}/saveux-{name}-ai.png')
            await page.click('.shprev-close')
        except Exception as e:
            out['aiPanel'] = 'ERR ' + str(e)

        # backdrop tap closes
        await page.evaluate("()=>{S.sel=S.all[0];renderDetail();}")
        await page.wait_for_timeout(200)
        await page.click('#detail [data-saveimg]')
        await page.wait_for_selector('#shprev.on', timeout=45000)
        await page.wait_for_timeout(500)
        await page.mouse.click(6, 6)
        await page.wait_for_timeout(300)
        out['closedOnBackdrop'] = await page.evaluate("()=>!document.querySelector('#shprev.on')")

        out['errors'] = errs
        await br.close()
    return out


async def main():
    start_server()
    res = []
    res.append(await run('mobile-iphone', 390, 844, True, stub=True))
    res.append(await run('desktop', 1280, 900, False, stub=True))
    res.append(await run('mobile-nostub', 390, 844, True, stub=False))
    print(json.dumps(res, ensure_ascii=False, indent=1))


asyncio.run(main())
