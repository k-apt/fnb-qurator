# -*- coding: utf-8 -*-
"""Patch 2: insert the Greater China JS block, country UI wiring, global copy + OG."""
import sys

P = '/workspace/fnb-curator/index.html'
s = open(P, encoding='utf-8').read()
block = open('/workspace/fnb-curator/build/gx/gx_block.js', encoding='utf-8').read()
edits = []

def rep(old, new, cnt=1):
    edits.append((old, new, cnt))

# 1. state slot for the three data sets
rep("lmap:null,points:[],lmark:[]};", "lmap:null,points:[],lmark:[],gx:{}};")

# 2. AI state slot
rep("const AI={gaz:null,gazP:null,stMap:null,cache:{},intent:null,res:null,busy:false,seq:0,page:0,pages:1,view:null,avoid:null,avoidOn:false,avoidPen:9,lastTags:'',lastRaw:'',seenSig:'',seen:null};",
    "const AI={gaz:null,gazP:null,stMap:null,cache:{},intent:null,res:null,busy:false,seq:0,page:0,pages:1,view:null,avoid:null,avoidOn:false,avoidPen:9,lastTags:'',lastRaw:'',seenSig:'',seen:null,gx:null};")

# 3. insert the GX block before the Japan mode section
rep("/* ================= Japan mode ================= */", block + "\n/* ================= Japan mode ================= */")

# 4. applyCountryUI: GX branch first
rep("function applyCountryUI(){\n  const jp=isJP();",
    "function applyCountryUI(){\n  if(isGX()){applyGXUI();return}\n  const jp=isJP();")

# 5. fillSidoOptions: GX branch
rep("function fillSidoOptions(){\n  const sel=$('#sido');\n  sel.innerHTML='<option value=\"\">'+(isJP()?'전체':'전국')+'</option>';",
    "function fillSidoOptions(){\n  const sel=$('#sido');\n  if(isGX()){\n    const c=GXC[S.country];\n    sel.innerHTML='<option value=\"\">'+c.ko+' 전체</option>';\n    const D=GXD();\n    if(D)D.idx.regions.slice().sort((a,b)=>b.n-a.n).forEach(R=>{\n      const o=document.createElement('option');o.value=R.ko;o.textContent=R.ko+(R.zh&&R.zh!==R.ko?' ('+R.zh+')':'')+' · '+fmt(R.n);sel.appendChild(o);\n    });\n    return;\n  }\n  sel.innerHTML='<option value=\"\">'+(isJP()?'전체':'전국')+'</option>';")

# 6. setCountry: load the GX data
rep("  document.documentElement.lang=c==='jp'?'ja':'ko';\n  if(c==='jp'){showLoad(true);await loadJPData();showLoad(false)}",
    "  document.documentElement.lang=c==='jp'?'ja':(c==='cn'?'zh-Hans':c==='hk'?'zh-Hant':c==='tw'?'zh-Hant':'ko');\n  if(c==='jp'){showLoad(true);await loadJPData();showLoad(false)}\n  if(c==='cn'||c==='hk'||c==='tw'){showLoad(true);await loadGXData();showLoad(false)}")

# 7. hash routes
rep("    if(location.hash==='#jp'){setCountry('jp')}",
    "    if(location.hash==='#jp'){setCountry('jp')}\n    else if(location.hash==='#cn'||location.hash==='#hk'||location.hash==='#tw'){setCountry(location.hash.slice(1))}")

# 8. AI card click for GX
rep("    const jcard=e.target.closest('.aicard[data-jp]');",
    "    const gcard=e.target.closest('.aicard[data-gx]');\n    if(gcard){\n      const i=+gcard.dataset.gx,r=(AI.gx&&AI.gx.res)?AI.gx.res[i]:null;\n      if(!r)return;\n      if(S.view!=='home')setView('home');\n      select(r,'note');\n      const el=$('#detail');if(el)el.scrollIntoView({behavior:'smooth',block:'center'});\n      return;\n    }\n    const jcard=e.target.closest('.aicard[data-jp]');")

for old, new, cnt in edits:
    n = s.count(old)
    if n != cnt:
        print(f'!! {n} occurrences (want {cnt}): {old[:80]}')
        sys.exit(1)
    s = s.replace(old, new)

open(P, 'w', encoding='utf-8').write(s)
print('patched2', len(edits), 'blocks; size', len(s))
