import asyncio, threading, functools, http.server, socketserver, os, json
from playwright.async_api import async_playwright
ROOT='/workspace/fnb-curator'; SRV={}
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
def serve():
    with socketserver.ThreadingTCPServer(('127.0.0.1',0),functools.partial(Q,directory=ROOT)) as h:
        SRV['port']=h.server_address[1]; h.serve_forever()
async def ask(pg,q):
    await pg.fill('#aiq',''); await pg.fill('#aiq',q); await pg.click('#aigo')
    await pg.wait_for_selector('#aiPanel .aicard, #aiPanel .aiempty',timeout=30000)
    await pg.wait_for_timeout(350)
    return await pg.evaluate("()=>({names:[...document.querySelectorAll('#aiPanel .aicard .nm')].map(e=>e.textContent.replace(/^\\d\\d/,'').trim()),tags:[...document.querySelectorAll('#aiPanel .aitag b')].map(b=>b.textContent)})")
async def main():
    threading.Thread(target=serve,daemon=True).start()
    while 'port' not in SRV: await asyncio.sleep(0.05)
    pairs=[('강남역 오마카세','강남역 라멘'),('잠실 국밥','잠실 냉면'),('을지로 노포','을지로 노포 곱창'),('성수 브런치','성수 베이커리'),('강남역 오마카세','강남역 초밥','강남역 우동')]
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--no-sandbox']); pg=await b.new_page(viewport={'width':1440,'height':900})
        await pg.goto(f"http://127.0.0.1:{SRV['port']}/index.html?v=kw{os.getpid()}",wait_until='networkidle'); await pg.wait_for_timeout(900)
        for pr in pairs:
            prev=None
            for q in pr:
                R=await ask(pg,q)
                print(json.dumps({'q':q,'names':R['names'],'tags':R['tags'],'overlapPrev':(len(set(R['names'])&set(prev)) if prev else None)},ensure_ascii=False))
                prev=R['names']
            print('---')
        await b.close()
asyncio.run(main())
