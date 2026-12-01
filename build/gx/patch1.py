# -*- coding: utf-8 -*-
"""Patch index.html: add Greater China (cn/hk/tw) modes + global copy."""
import re, sys, io

P = '/workspace/fnb-curator/index.html'
s = open(P, encoding='utf-8').read()
orig = s
edits = []

def rep(old, new, cnt=1):
    edits.append((old, new, cnt))

# ---------------------------------------------------------------- 1. consts
rep("const PRICE_JP=['미상','~3천엔','3~8천엔','8~15천엔','15~30천엔','3만엔~'];",
    "const PRICE_JP=['미상','~3천엔','3~8천엔','8~15천엔','15~30천엔','3만엔~'];\n"
    "const GENRES_GX=['광둥·딤섬','사천·후난','상하이·장난','베이징·북방','차오조우·민난','화이양·장쑤','스시·일식','프렌치·이탈리안','아시안·에스닉','훠궈·양궈','고기·구이','타이완·분식','카페·디저트','해산물','채식','기타'];\n"
    "const PRICE_GX=['미상','$','$$','$$$','$$$$'];\n"
    "const GXC={\n"
    " cn:{ko:'중국 본토',flag:'🇨🇳',zh:'中國',cc:'CN',center:[34.6,106.6],zoom:4,\n"
    "   regionLab:'성·시',dongLab:'구·동네',stationLab:'구·거리',\n"
    "   kicker:'2026 WINTER · CHINA TABLE',title:'중국 대륙의 미식을, 데이터로 고릅니다',\n"
    "   sub:'중국 본토 405곳 × 미쉐린 가이드 별 · 흑진주 2026 · 구글맵 교차',\n"
    "   h1:'미쉐린·흑진주 등재',h2:'흑진주 3钻·2钻',h3:'성·시',lead:'중국 본토 정예 405곳. 성·시를 고르면 도시·구별로 좁혀 봅니다.'},\n"
    " hk:{ko:'홍콩·마카오',flag:'🇭🇰',zh:'香港·澳門',cc:'HK',center:[22.31,114.16],zoom:11,\n"
    "   regionLab:'권역',dongLab:'동네',stationLab:'거리',\n"
    "   kicker:'2026 WINTER · HONG KONG & MACAU',title:'홍콩과 마카오의 미식을, 데이터로 고릅니다',\n"
    "   sub:'홍콩·마카오 175곳 × 미쉐린 별 · 흑진주 2026 · 오픈라이스 · 구글맵 교차',\n"
    "   h1:'미쉐린·흑진주 등재',h2:'흑진주 3钻·2钻',h3:'권역',lead:'홍콩섬·구룡·마카오 정예 175곳. 권역을 고르면 동네별로 좁혀 봅니다.'},\n"
    " tw:{ko:'대만',flag:'🇹🇼',zh:'臺灣',cc:'TW',center:[23.75,120.95],zoom:7,\n"
    "   regionLab:'시·현',dongLab:'구',stationLab:'거리',\n"
    "   kicker:'2026 WINTER · TAIWAN TABLE',title:'대만의 한 끼를, 데이터로 고릅니다',\n"
    "   sub:'대만 5,829곳 × Just OnePick · 미쉐린 별 · 흑진주 · 구글맵 교차',\n"
    "   h1:'미쉐린·흑진주 등재',h2:'원픽 릴스·쇼츠',h3:'시·현',lead:'대만 5,829곳. 시·현을 고르면 구·거리별로 좁혀 봅니다.'}\n"
    "};\n"
    "const GX_NEIGH={cn:[{k:'상하이',l1:'상하이시',l2:'상하이'},{k:'베이징',l1:'베이징시',l2:'베이징'},{k:'광저우',l1:'광둥성',l2:'광저우'},{k:'청두',l1:'쓰촨성',l2:'청두'},{k:'항저우',l1:'저장성',l2:'항저우'}],\n"
    " hk:[{k:'센트럴',l1:'홍콩섬',l2:'센트럴'},{k:'완차이',l1:'홍콩섬',l2:'완차이'},{k:'침사추이',l1:'구룡',l2:'침사추이'},{k:'몽콕',l1:'구룡',l2:'몽콕'},{k:'마카오',l1:'마카오',l2:'마카오'}],\n"
    " tw:[{k:'타이베이',l1:'타이베이시',l2:''},{k:'타이중',l1:'타이중시',l2:''},{k:'타이난',l1:'타이난시',l2:''},{k:'신베이',l1:'신베이시',l2:''},{k:'가오슝',l1:'가오슝시',l2:''}]};")

# ---------------------------------------------------------------- 2. mode helpers
rep("const isJP=()=>S.country==='jp';",
    "const isJP=()=>S.country==='jp';\nconst isGX=()=>S.country==='cn'||S.country==='hk'||S.country==='tw';\nconst isFK=()=>isJP()||isGX();\nconst GXD=()=>S.gx[S.country]||null;")
rep("const glist=()=>isJP()?GENRES_JP:GENRES;", "const glist=()=>isJP()?GENRES_JP:isGX()?GENRES_GX:GENRES;")
rep("const plist=()=>isJP()?PRICE_JP:PRICE;", "const plist=()=>isJP()?PRICE_JP:isGX()?PRICE_GX:PRICE;")
rep("const jArea=r=>isJP()?(r[2]||jWard(r)||''):(r[2]||'');", "const jArea=r=>isFK()?(r[2]||jWard(r)||''):(r[2]||'');")
rep("const jPlace=r=>isJP()?(r[2]||(jx(r).st?('역 '+jx(r).st):'')||jWard(r)||''):(r[2]||'');",
    "const jPlace=r=>isFK()?(r[2]||(jx(r).st?('역 '+jx(r).st):'')||jWard(r)||''):(r[2]||'');")
rep("  if(isJP()) return jpNote(r);", "  if(isJP()) return jpNote(r);\n  if(isGX()) return gxNote(r);")
rep("  if(isJP()) return jpSig(r);", "  if(isJP()) return jpSig(r);\n  if(isGX()) return gxSig(r);")
rep("const subSel=()=>{const el=$('#sigungu');return el&&isJP()?el.value:''};",
    "const subSel=()=>{const el=$('#sigungu');return el&&isFK()?el.value:''};")
rep("    if(isJP()&&subSel()) a=a.filter(r=>jWard(r)===subSel());",
    "    if(isFK()&&subSel()) a=a.filter(r=>jWard(r)===subSel());")
rep("    if(S.station) a=isJP()?a.filter(r=>jx(r).st===S.station.n):a.filter(r=>r[3]!=null&&r[4]!=null&&stationDist(r)<=R_KM);",
    "    if(S.station) a=isFK()?a.filter(r=>jx(r).st===S.station.n):a.filter(r=>r[3]!=null&&r[4]!=null&&stationDist(r)<=R_KM);")
rep("  if(S.f.cur) a=a.filter(r=>isJP()?(((r[10]>>8)&7)>0||((r[10]>>11)&3)>0):(((r[10]>>8)&7)>0||((r[10]>>11)&3)>0||((r[10]>>13)&7)>0));",
    "  if(S.f.cur) a=a.filter(r=>isFK()?(((r[10]>>8)&7)>0||((r[10]>>11)&3)>0):(((r[10]>>8)&7)>0||((r[10]>>11)&3)>0||((r[10]>>13)&7)>0));")
rep("(isJP()&&((jx(r).j||'').toLowerCase().includes(q)||(jx(r).g||'').toLowerCase().includes(q)||(jx(r).st||'').toLowerCase().includes(q)))",
    "(isFK()&&((jx(r).j||'').toLowerCase().includes(q)||(jx(r).e||'').toLowerCase().includes(q)||(jx(r).g||'').toLowerCase().includes(q)||(jx(r).st||'').toLowerCase().includes(q)))")
rep("    if(isJP()){\n      a=a.filter(r=>!jx(r).ev);",
    "    if(isFK()){\n      a=a.filter(r=>!jx(r).ev);")
rep("  if(isJP()) return filtered().filter(r=>r[3]!=null&&r[4]!=null&&(((r[10]>>8)&7)>0||((r[10]>>11)&3)>0||r[9]>=52||r[6]>=200));",
    "  if(isFK()) return filtered().filter(r=>r[3]!=null&&r[4]!=null&&(((r[10]>>8)&7)>0||((r[10]>>11)&3)>0||r[9]>=52||r[6]>=200));")
rep("const ranked=()=>{const a=filtered().slice();return isJP()?a.sort((x,y)=>jpScore(y)-jpScore(x)||y[6]-x[6]):a.sort((a,b)=>b[9]-a[9]||b[6]-a[6])};",
    "const ranked=()=>{const a=filtered().slice();return isFK()?a.sort((x,y)=>jpScore(y)-jpScore(x)||y[6]-x[6]):a.sort((a,b)=>b[9]-a[9]||b[6]-a[6])};")
rep("  if(isJP()&&S.preset==='tenure') return [Math.max(3,Math.min(4.8,r[5]||3)),r[9]];",
    "  if(isFK()&&S.preset==='tenure') return [Math.max(3,Math.min(4.8,r[5]||3)),r[9]];")
rep("  if(isJP()&&S.preset==='tenure') return [[3,4.8],", "  if(isFK()&&S.preset==='tenure') return [[3,4.8],")
rep("  const cand=arr.filter(r=>{if(isJP())return ((r[10]>>8)&7)>=3||((r[10]>>11)&3)>=2;const f=flagsOf(r);return f.mi>=3||f.bb>=3}).sort((a,b)=>isJP()?jpScore(b)-jpScore(a):b[9]-a[9]).slice(0,wide?6:4);",
    "  const cand=arr.filter(r=>{if(isFK())return ((r[10]>>8)&7)>=3||((r[10]>>11)&3)>=2;const f=flagsOf(r);return f.mi>=3||f.bb>=3}).sort((a,b)=>isFK()?jpScore(b)-jpScore(a):b[9]-a[9]).slice(0,wide?6:4);")
rep("    (isJP()?['~3천','3~8천','8~15천','15~30천','3만↑']:['1만↓','1~3','3~6','6~10','10만+']).forEach(",
    "    (isJP()?['~3천','3~8천','8~15천','15~30천','3만↑']:isGX()?['$','$$','$$$','$$$$','']:['1만↓','1~3','3~6','6~10','10만+']).forEach(")
rep("    (isJP()?[3.0,3.5,4.0,4.5]:[0,10,20,30,40]).forEach(v=>{ctx.textAlign='center';ctx.fillText(isJP()?v.toFixed(1):(v===40?'40년+':String(v)),X(v),padT+ph+13)});",
    "    (isFK()?[3.0,3.5,4.0,4.5]:[0,10,20,30,40]).forEach(v=>{ctx.textAlign='center';ctx.fillText(isFK()?v.toFixed(1):(v===40?'40년+':String(v)),X(v),padT+ph+13)});")
rep("  if(isJP()) return jpLinks(r,true);", "  if(isJP()) return jpLinks(r,true);\n  if(isGX()) return gxLinks(r,true);")
rep("  if(isJP()) return jpLinks(r,false);", "  if(isJP()) return jpLinks(r,false);\n  if(isGX()) return gxLinks(r,false);")
rep("  if(isJP()) return detailHtmlJP(r);", "  if(isJP()) return detailHtmlJP(r);\n  if(isGX()) return detailHtmlGX(r);")
rep("    const tag=(isJP()?(mi>=3||aw>=2):(mi>=3||bb>=3))?'<i>◆ </i>':'';",
    "    const tag=(isFK()?(mi>=3||aw>=2):(mi>=3||bb>=3))?'<i>◆ </i>':'';")
rep("<div>${isJP()?'동네':'동'}</div>", "<div>${isFK()?'동네':'동'}</div>")
rep("<span class=\"rn\">${esc(r[0])}${isJP()&&jJa(r)?`<span class=\"jpn\">${esc(jJa(r))}</span>`:''}</span><span class=\"rs\">",
    "<span class=\"rn\">${esc(r[0])}${isFK()&&jJa(r)?`<span class=\"jpn\">${esc(gxAlt(r))}</span>`:''}</span><span class=\"rs\">")
rep("  S.lmap=L.map(el,{scrollWheelZoom:true,zoomControl:true}).setView(isJP()?[36.2,138.0]:[36.5,127.8],isJP()?5:6);",
    "  S.lmap=L.map(el,{scrollWheelZoom:true,zoomControl:true}).setView(...mapCenter(),mapZoom());")
rep("  if(!ptsL.length){S.lmap.setView(isJP()?[36.2,138.0]:[36.5,127.8],isJP()?5:6);return}",
    "  if(!ptsL.length){S.lmap.setView(...mapCenter(),mapZoom());return}")
rep("function colorOf(r){if(isJP()){const mi=(r[10]>>8)&7,aw=(r[10]>>11)&3;if(mi>=3)return'#6D1D2A';if(mi>=2||aw>=2)return'#8A2B3A';return'#162138'}",
    "function colorOf(r){if(isFK()){const mi=(r[10]>>8)&7,aw=(r[10]>>11)&3;if(mi>=3)return'#6D1D2A';if(mi>=2||aw>=2)return'#8A2B3A';return'#162138'}")
rep("  const arr=filtered().slice().sort((a,b)=>isJP()?jpScore(b)-jpScore(a):b[9]-a[9]||b[6]-a[6]);",
    "  const arr=filtered().slice().sort((a,b)=>isFK()?jpScore(b)-jpScore(a):b[9]-a[9]||b[6]-a[6]);")
rep("  const years=isJP()?null:(r[11]?2026-r[11]:null);", "  const years=isFK()?null:(r[11]?2026-r[11]:null);")
rep("  if(isJP()){buildCourseJP(arr);return}", "  if(isFK()){buildCourseJP(arr);return}")
rep("function mapLink(r){return isJP()?jpMapUrl(r):'https://map.kakao.com/link/map/'+encodeURIComponent(r[0])+','+r[3]+','+r[4]}",
    "function mapLink(r){if(isGX())return gxMapUrl(r);return isJP()?jpMapUrl(r):'https://map.kakao.com/link/map/'+encodeURIComponent(r[0])+','+r[3]+','+r[4]}")
rep("  const jn=isJP()&&jJa(r)?' ('+jJa(r)+')':'';", "  const jn=isFK()&&jJa(r)?' ('+gxAlt(r)+')':'';")
rep("      sub:(isJP()?[jJa(r),jWard(r),r[2],gName(r),priceTxt(r),r[5]?'★ '+r[5].toFixed(2):'']",
    "      sub:(isFK()?[gxAlt(r),jWard(r),r[2],gName(r),priceTxt(r),r[5]?'★ '+r[5].toFixed(2):'']")
rep("    const jline=isJP()?[jJa(r),jWard(r),r[2],gName(r),priceTxt(r),r[5]?'★'+r[5].toFixed(2):'']",
    "    const jline=isFK()?[gxAlt(r),jWard(r),r[2],gName(r),priceTxt(r),r[5]?'★'+r[5].toFixed(2):'']")
rep("  if(!sido)return isJP()?'일본 '+fmt(S.all.length)+'곳 상위':'전국 큐레이션 '+fmt(S.all.length)+'선';",
    "  if(!sido)return isFK()?((isGX()?GXC[S.country].ko:'일본')+' '+fmt(S.all.length)+'곳 상위'):'전국 큐레이션 '+fmt(S.all.length)+'선';")
rep("    if(S.station)p.push(S.station.n+(isJP()?'':'역 720m'));", "    if(S.station)p.push(S.station.n+(isFK()?'':'역 720m'));")
rep("    if(!sido&&!S.neigh)p.push(isJP()?'일본 대표':'전국');", "    if(!sido&&!S.neigh)p.push(isFK()?(isGX()?GXC[S.country].ko+' 대표':'일본 대표'):'전국');")
rep("  if(S.f.cur)p.push(isJP()?'수상·선정':'큐레이션');", "  if(S.f.cur)p.push(isFK()?'수상·선정':'큐레이션');")
rep("  $('#mapTitle').textContent=S.preset==='budget'?'가격 × 감도':S.preset==='tenure'?(isJP()?'타베로그 평점 × 감도':'업력 × 인기'):'대중성 × 감도';",
    "  $('#mapTitle').textContent=S.preset==='budget'?'가격 × 감도':S.preset==='tenure'?(isFK()?((isJP()?'타베로그':'구글')+' 평점 × 감도'):'업력 × 인기'):'대중성 × 감도';")
rep("  $('#axX').textContent=S.preset==='budget'?'← 1인 가격대 (왼쪽이 저렴)':S.preset==='tenure'?(isJP()?'← 타베로그 3.0 · 4.8 →':'← 개업 연차 (왼쪽이 신규)'):'← 리뷰 적음 · 대중성 · 많음 →';",
    "  $('#axX').textContent=S.preset==='budget'?'← 1인 가격대 (왼쪽이 저렴)':S.preset==='tenure'?(isFK()?'← 평점 3.0 · 4.8 →':'← 개업 연차 (왼쪽이 신규)'):'← 리뷰 적음 · 대중성 · 많음 →';")
rep("  $('#axY').textContent=S.preset==='budget'?'↑ 감도·큐레이션':S.preset==='tenure'?(isJP()?'↑ 감도·큐레이션':'↑ 리뷰·인기'):'↑ 감도·큐레이션';",
    "  $('#axY').textContent=S.preset==='budget'?'↑ 감도·큐레이션':S.preset==='tenure'?(isFK()?'↑ 감도·큐레이션':'↑ 리뷰·인기'):'↑ 감도·큐레이션';")
rep("if(!S.f.nofr&&!isJP())n++;", "if(!S.f.nofr&&!isFK())n++;")
rep("  const box=$('#neigh'),NL=isJP()?JP_NEIGH:NEIGH;", "  const box=$('#neigh'),NL=isGX()?GX_NEIGH[S.country]:isJP()?JP_NEIGH:NEIGH;")
rep("  h+=`<button class=\"chip\" data-all=\"1\" style=\"color:#8A8272\">${isJP()?'일본 전체':'전국'}</button>`;",
    "  h+=`<button class=\"chip\" data-all=\"1\" style=\"color:#8A8272\">${isJP()?'일본 전체':isGX()?GXC[S.country].ko+' 전체':'전국'}</button>`;")
rep("  if(isJP()) return loadRegionJP(keepDong);", "  if(isJP()) return loadRegionJP(keepDong);\n  if(isGX()) return loadRegionGX(keepDong);")
rep("function fillSigungu(){\n  const sido=$('#sido').value,sg=$('#sigungu');\n  if(isJP()){",
    "function fillSigungu(){\n  const sido=$('#sido').value,sg=$('#sigungu');\n  if(isGX()){\n    sg.innerHTML='<option value=\"\">'+(subLabelAll())+'</option>';\n    const D=GXD();\n    if(sido&&D){\n      const R=D.idx.regions.find(x=>x.ko===sido);\n      if(R)R.regions.slice().sort((a,b)=>b.n-a.n).forEach(r=>{\n        const o=document.createElement('option');o.value=r.ko;o.textContent=r.ko+(r.zh&&r.zh!==r.ko?' ('+r.zh+')':'')+' · '+fmt(r.n);sg.appendChild(o);\n      });\n    }\n    return;\n  }\n  if(isJP()){")
rep("const cnt=new Map(), minN=isJP()?3:5;", "const cnt=new Map(), minN=isFK()?3:5;")
rep("if(isJP()){cnt.set(d,(cnt.get(d)||0)+1);return}", "if(isFK()){cnt.set(d,(cnt.get(d)||0)+1);return}")
rep("limit=S.dongAll?items.length:(isJP()?24:30);", "limit=S.dongAll?items.length:(isFK()?24:30);")
rep("  if(isJP())return buildStationStripJP();", "  if(isJP()||isGX())return buildStationStripJP();")
rep("S.f={cur:false,book:false,wait:false,nofr:!isJP(),priced:false,all:isJP()};", "S.f={cur:false,book:false,wait:false,nofr:!isFK(),priced:false,all:isFK()};", 2)
rep("    const n=(isJP()?JP_NEIGH:NEIGH).find(x=>x.k===b.dataset.k),on=S.neigh===n.k;", "    const n=(isGX()?GX_NEIGH[S.country]:isJP()?JP_NEIGH:NEIGH).find(x=>x.k===b.dataset.k),on=S.neigh===n.k;")
rep("${r[5]?' · ★ '+r[5].toFixed(isJP()?2:1):''}`;", "${r[5]?' · ★ '+r[5].toFixed(isJP()?2:1):''}`;")  # noop keep
rep("  if(it.neigh&&!it.station){const n=(isJP()?JP_NEIGH:NEIGH).find(x=>x.k===it.neigh);if(n)S.neighDongs=n.dongs.slice()}",
    "  if(it.neigh&&!it.station){const n=(isGX()?GX_NEIGH[S.country]:isJP()?JP_NEIGH:NEIGH).find(x=>x.k===it.neigh);if(n)S.neighDongs=n.dongs.slice()}")
rep("  if(form)form.addEventListener('submit',e=>{e.preventDefault();isJP()?aiRunJP($('#aiq').value):aiRunQuery($('#aiq').value)});",
    "  if(form)form.addEventListener('submit',e=>{e.preventDefault();isJP()?aiRunJP($('#aiq').value):isGX()?aiRunGX($('#aiq').value):aiRunQuery($('#aiq').value)});")
rep("    const b=e.target.closest('[data-ex]');if(!b)return;isJP()?aiRunJP(b.dataset.ex):aiRunQuery(b.dataset.ex);",
    "    const b=e.target.closest('[data-ex]');if(!b)return;isJP()?aiRunJP(b.dataset.ex):isGX()?aiRunGX(b.dataset.ex):aiRunQuery(b.dataset.ex);")
rep("  if(guide)guide.addEventListener('click',e=>{const b=e.target.closest('[data-ex]');if(!b)return;isJP()?aiRunJP(b.dataset.ex):aiRunQuery(b.dataset.ex)});",
    "  if(guide)guide.addEventListener('click',e=>{const b=e.target.closest('[data-ex]');if(!b)return;isJP()?aiRunJP(b.dataset.ex):isGX()?aiRunGX(b.dataset.ex):aiRunQuery(b.dataset.ex)});")

# ---------------------------------------------------------------- 3. country switch buttons
rep('<span class="ccy" id="ccy" role="group" aria-label="국가 선택"><button type="button" data-c="kr" class="on" aria-pressed="true">한국</button><button type="button" data-c="jp" aria-pressed="false">일본</button></span>',
    '<span class="ccy" id="ccy" role="group" aria-label="국가 선택"><button type="button" data-c="kr" class="on" aria-pressed="true">한국</button><button type="button" data-c="jp" aria-pressed="false">일본</button><button type="button" data-c="cn" aria-pressed="false">중국</button><button type="button" data-c="hk" aria-pressed="false">홍콩·마카오</button><button type="button" data-c="tw" aria-pressed="false">대만</button></span>')

# ---------------------------------------------------------------- apply each
for old, new, cnt in edits:
    n = s.count(old)
    if n != cnt:
        print(f'!! {n} occurrences (want {cnt}): {old[:70]}')
        sys.exit(1)
    s = s.replace(old, new)

open(P, 'w', encoding='utf-8').write(s)
print('patched', len(edits), 'blocks; size', len(s))
