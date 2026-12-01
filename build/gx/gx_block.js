/* ================= Greater China mode (cn / hk / tw) ================= */
function mapCenter(){if(isGX())return GXC[S.country].center;return isJP()?[36.2,138.0]:[36.5,127.8]}
function mapZoom(){if(isGX())return GXC[S.country].zoom;return isJP()?5:6}
const gxAlt=r=>{const e=jx(r);return e.j||e.e||''};
function subLabelAll(){return isGX()?('전체'):'시·군·구 전체'}
function gxMapUrl(r){
  const q=[r[0],gxAlt(r),r[13],(GXC[S.country]||{}).zh||''].filter(Boolean).join(' ');
  return 'https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(q||r[0]||'restaurant');
}
function gxAwardText(r){
  const e=jx(r),mi=(r[10]>>8)&7,aw=(r[10]>>11)&3,t=[];
  if(mi>=3)t.push('미쉐린 '+['','','','1★','2★','3★'][mi]);
  else if(mi===2)t.push('빕구르망');
  if(aw===3)t.push('흑진주 3钻');
  else if(aw===2)t.push('흑진주 2钻');
  else if(aw===1)t.push((e.aw&&String(e.aw).indexOf('오픈')>=0)?'오픈라이스':'흑진주 1钻');
  return t.join(' · ');
}
function gxNote(r){
  const e=jx(r),g=gName(r),mi=(r[10]>>8)&7;
  const aw=gxAwardText(r);
  const where=[jWard(r),r[2]].filter(Boolean).join(' ')||'이 동네';
  const rate=r[5]?('구글 ★'+r[5].toFixed(1)+(r[6]?'('+fmt(r[6])+')':'')):'';
  const p=r[7]?priceTxt(r):'가격 미공개';
  if(mi>=5)return `미쉐린 ★★★ — ${g}. ${where}에서도 손꼽히는 자리입니다. ${rate?rate+'.':''} 예약은 몇 달 전에 닫히는 편입니다.`;
  if(mi===4)return `미쉐린 ★★ — ${g} ${p}. ${rate?rate+'.':''} 기념일·접대 자리에서 무리 없는 선택입니다.`;
  if(mi===3)return `미쉐린 ★ — ${g}, ${p}. ${rate?rate+'.':''} 한 끼 제대로 해볼 만한 집입니다.`;
  if(mi===2)return `빕구르망 — 합리적인 ${g} ${p}. ${rate?rate+'.':''} 가격 대비 만족도로 뽑힌 집입니다.`;
  const aw3=(r[10]>>11)&3;
  if(aw3>=3)return `흑진주 3钻 — ${g} ${p}. ${where} 최상위로 꼽히는 집입니다. ${rate?rate+'.':''}`;
  if(aw3===2)return `흑진주 2钻 — ${g} ${p}. ${rate?rate+'.':''} 상위권에서도 앞자리입니다.`;
  if(aw3===1)return `${aw||'흑진주'} — ${g}, ${p}. ${rate?rate+'.':''} 한 번은 가볼 만한 집입니다.`;
  if(r[5]>=4.6)return `${where} ${g} · ${rate} · ${p}. 구글에서 상위 평가를 받는 집입니다.`;
  if(r[5]>=4.2)return `${where} ${g} · ${rate} · ${p}. 현지에서 꾸준히 평가받는 집.`;
  if(r[6]>=500)return `${where} ${g} · 리뷰 ${fmt(r[6])}건. 대중 검증이 끝난 집입니다.`;
  if(r[17])return `${where} ${g}${p!=='가격 미공개'?' · '+p:''}. ${e.rp||'온라인'}에서 예약을 받습니다.`;
  return `${where} ${g}${r[7]?' · '+p:''}${rate?' · '+rate:''}.`;
}
function gxSig(r){
  const e=jx(r),t=[],mi=(r[10]>>8)&7,aw=(r[10]>>11)&3;
  if(mi>=3)t.push('미쉐린 '+['','','','1★','2★','3★'][mi]);
  else if(mi===2)t.push('빕구르망');
  if(aw===3)t.push('흑진주 3钻');else if(aw===2)t.push('흑진주 2钻');else if(aw===1)t.push((e.aw&&String(e.aw).indexOf('오픈')>=0)?'오픈라이스':'흑진주 1钻');
  if(e.g)t.push(e.g);
  if(r[5])t.push('★'+r[5].toFixed(1));
  if((e.n||1)>=2)t.push('출처 '+e.n);
  return t.slice(0,5);
}
function gxLinks(r,compact){
  const e=jx(r);
  let h='<div class="cta">';
  h+=`<a href="${esc(gxMapUrl(r))}" target="_blank" rel="noopener">구글맵</a>`;
  if(e.gm)h+=`<a href="${esc(e.gm)}" target="_blank" rel="noopener">구글 장소</a>`;
  if(e.u)h+=`<a href="${esc(e.u)}" target="_blank" rel="noopener">${esc(String(e.aw||'').indexOf('미쉐린')>=0?'미쉐린':'원문')}</a>`;
  if(e.web)h+=`<a href="${esc(e.web)}" target="_blank" rel="noopener">홈페이지</a>`;
  if(!compact){
    h+=`<button class="fav ${isFav(r)?'on':''}" data-k="${esc(kKey(r))}" data-fav="1" aria-pressed="${isFav(r)?'true':'false'}">찜</button>`;
    h+=`<button data-copy="1">복사</button>`;
    h+=`<button data-share="1">💬 카톡</button>`;
    h+=`<button data-saveimg="1">📷 이미지</button>`;
  }
  return h+'</div>';
}
function detailHtmlGX(r){
  const e=jx(r),sig=gxSig(r),zn=gxAlt(r),cover=rCover(r),mi=(r[10]>>8)&7,aw=(r[10]>>11)&3;
  let img='';
  if(cover)img=`<span class="thumb dimg" style="display:block;height:180px;border:1px solid var(--line)"><img src="${esc(cover)}" alt="${esc(r[0])}" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.style.display='none'"><i aria-hidden="true">${esc((r[0]||'·').slice(0,1))}</i></span>`;
  const meta=[];
  if(e.h)meta.push(['영업시간',esc(e.h).replace(/ \/ /g,'<br>')+' <span class="jpn">현지시간</span>']);
  if(e.p)meta.push(['전화',`<a href="tel:${esc(String(e.p).replace(/[^0-9+]/g,''))}" style="color:var(--burgundy)">${esc(e.p)}</a>`]);
  if(e.web)meta.push(['홈페이지',`<a href="${esc(e.web)}" target="_blank" rel="noopener" style="color:var(--burgundy)">바로가기</a>`]);
  if(e.g)meta.push(['업종',esc(e.g)]);
  if(e.aw)meta.push(['수상',esc(e.aw)]);
  meta.push(['평가',(r[5]?'구글 ★'+r[5].toFixed(1):'평점 없음')+(r[6]?' · 리뷰 '+fmt(r[6])+'건':'')]);
  return `<div class="dk">SELECTED · ${esc((GXC[S.country]||{}).ko||'')}${mi?' · '+esc(gxAwardText(r)):''}${r[6]?' · 리뷰 '+fmt(r[6]):''}</div>
    <div class="dn">${esc(r[0])}${zn?`<span class="jpn">${esc(zn)}</span>`:''}</div>
    <div class="dm">${[jWard(r),r[2],gName(r),priceTxt(r)].filter(Boolean).map(esc).join(' · ')}</div>
    ${(e.wj||e.t)?`<div class="djp">${[e.wj,e.t,e.g].filter(Boolean).map(esc).join(' · ')}</div>`:''}
    <div class="dnote">${gxNote(r)}</div>
    ${img}
    ${sig.length?`<div class="dsig">${sig.map(t=>`<span>${esc(t)}</span>`).join('')}</div>`:''}
    ${r[13]?`<div class="dmenu"><b>주소</b> ${esc(r[13])}</div>`:''}
    <dl class="dmeta">${meta.map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>
    ${gxLinks(r,false)}`;
}
async function loadGXData(){
  const c=S.country;
  if(!S.gx[c]){
    const [idx,feat,places]=await Promise.all([
      fetch('data/'+c+'/index.json').then(r=>r.json()),
      fetch('data/'+c+'/featured.json').then(r=>r.json()),
      fetch('data/'+c+'/places.json').then(r=>r.json())
    ]);
    S.gx[c]={idx:idx,feat:feat,places:places};
  }
  return S.gx[c];
}
async function loadRegionGX(keepDong){
  showLoad(true);
  try{
    const D=await loadGXData();
    const lv1=$('#sido').value,lv2=($('#sigungu')||{}).value||'';
    let raw=D.places;
    if(lv1)raw=raw.filter(r=>jx(r).l1===lv1);
    if(lv1&&lv2)raw=raw.filter(r=>jx(r).l2===lv2);
    if(!lv1)raw=D.feat||raw;
    S.all=raw;S.sel=null;S.listLimit=40;S.course=[];
    if(!keepDong){S.dongSel=[];S.station=null;S.neighDongs=null}
    renderStrips();render();
  }catch(e){console.error('loadRegionGX',e);S.all=[];renderStrips();render()}
  showLoad(false);
}
function applyGXUI(){
  const c=GXC[S.country],D=GXD();
  $('#footKr').classList.add('hide');
  $('#footJp').classList.add('hide');
  document.title='맛.zip — '+c.ko+' 미식 큐레이션';
  $('#regionLab').textContent=c.regionLab;
  $('#dongLab').textContent=c.dongLab;
  $('#stationLab').textContent=c.stationLab;
  $('#preset3').textContent='평점 × 감도';
  $('#legend1').textContent='미쉐린 스타';
  $('#legend2').textContent='흑진주·원픽';
  $('#legend3').textContent='일반 매장';
  const ex=$('#aiGuide .agrun');
  if(ex)ex.dataset.ex=(S.country==='cn'?'상하이 2인 500위안 이하 광둥요리':S.country==='hk'?'홍콩 센트럴 2인 800HKD 이하 광둥요리':S.country==='tw'?'타이베이 다안구 2인 1,500원 이하 타이완요리':'상하이 광둥요리');
  renderAIExamplesGX();
  $('#toggles').innerHTML='<button class="chip tog" data-f="cur">수상·선정</button><button class="chip tog" data-f="all">전체 매장 포함</button>';
  $('#heroKicker').textContent=c.kicker;
  $('#heroTitle').textContent=c.title;
  $('#heroSub').textContent=c.sub;
  $('#hTotalLbl').textContent='통합 매장';
  $('#hMultiLbl').textContent=c.h1;
  $('#hCurLbl').textContent=c.h2;
  $('#hRegionLbl').textContent=c.h3;
  if(D){
    $('#hTotal').textContent=fmt(D.idx.total);
    $('#hMulti').textContent=fmt(D.idx.michelin||0);
    $('#hCur').textContent=fmt(S.country==='tw'?(D.idx.onepick||0):(D.idx.blackpearl||0));
    $('#hRegion').textContent=fmt(D.idx.regions.length);
    $('#topCount').textContent=c.ko+' '+fmt(D.idx.total)+'곳';
  }
  syncToggles();
}
function renderAIExamplesGX(){
  const box=$('#aiChips');if(!box)return;
  const c=S.country;
  const regs=c==='cn'?['상하이','베이징','광저우','청두','항저우']:c==='hk'?['센트럴','완차이','침사추이','마카오','몽콕']:['타이베이','타이중','타이난','신베이','가오슝'];
  const gens=c==='tw'?['타이완요리','소고기국수','훠궈','카페','해산물']:['광둥요리','딤섬','훠궈','사천요리','카페'];
  box.innerHTML='<span class="ailab">+ 조건</span>'+regs.map(t=>`<button type="button" class="f" data-fill="${t}">${t}</button>`).join('')
    +'<span class="aiseg"></span>'+gens.map(t=>`<button type="button" class="f" data-fill="${t}">${t}</button>`).join('')
    +'<span class="aiseg"></span>'+['2인 8만원','예약','조용한','기념일'].map(t=>`<button type="button" class="f" data-fill="${t}">${t}</button>`).join('');
  const q=$('#aiq');if(q)q.placeholder=(GXC[c]||{}).ko+' 어디서 무엇을 먹을지 한 문장으로';
}
const GX_GENRE_KW=[['딤섬',0],['광둥',0],['点心',0],['點心',0],['粤菜',0],['사천',1],['마라',1],['쓰촨',1],['훠궈',9],['火锅',9],['상하이',2],['본방',2],['베이징덕',3],['베이징',3],['차오저우',4],['潮',4],['스시',6],['일식',6],['寿司',6],['프렌치',7],['이탈리안',7],['파스타',7],['아시안',8],['태국',8],['베트남',8],['고기',10],['구이',10],['燒肉',10],['타이완',11],['牛肉麵',11],['牛肉面',11],['小吃',11],['국수',11],['카페',12],['디저트',12],['커피',12],['咖啡',12],['해산물',13],['海鮮',13],['海鲜',13],['채식',14],['素',14]];
function aiRunGX(raw){
  const q=(raw||'').trim();
  const panel=$('#aiPanel');panel.classList.add('on');
  if(!q){toast('먹고 싶은 걸 한 문장으로 적어 주세요');$('#aiq').focus();return}
  const D=GXD();
  if(!D){panel.innerHTML='<div class="aiempty">데이터를 불러오는 중입니다. 잠시 후 다시 시도해 주세요.</div>';return}
  const lo=q.toLowerCase();
  const it={raw:q,tags:[],genres:[],regions:[],maxBucket:0,book:false};
  GX_GENRE_KW.forEach(([k,g])=>{if(lo.includes(k.toLowerCase())&&!it.genres.includes(g)){it.genres.push(g);it.tags.push({id:'genre',label:k})}});
  D.idx.regions.forEach(R=>{
    if(lo.includes(String(R.ko).toLowerCase())||(R.zh&&lo.includes(String(R.zh).toLowerCase()))){it.regions.push(R.ko);it.tags.push({id:'region',label:R.ko})}
    (R.regions||[]).forEach(S2=>{if(S2.ko&&lo.includes(String(S2.ko).toLowerCase())){it.regions.push(R.ko);it.subs=(it.subs||[]).concat([S2.ko]);it.tags.push({id:'region',label:S2.ko})}});
  });
  if(/예약/.test(q)){it.book=true;it.tags.push({id:'mood',label:'예약'})}
  if(/(조용|한적|데이트|기념일)/.test(q)){it.tags.push({id:'mood',label:'조용한'})}
  const pm=q.match(/(\d+)\s*(만원|원|위안|元|홍콩달러|HKD|대만달러|NT)/);
  if(pm){const v=+pm[1];it.maxBucket=v<=20000?1:v<=60000?2:v<=150000?3:4;it.tags.push({id:'price',label:pm[0]})}
  let pool=D.places;
  if(it.regions.length)pool=pool.filter(r=>it.regions.includes(jx(r).l1));
  if(it.subs&&it.subs.length)pool=pool.filter(r=>it.subs.includes(jx(r).l2));
  let out=pool.filter(r=>{
    if(it.genres.length&&!it.genres.includes(r[1]))return false;
    if(it.maxBucket&&(!r[7]||r[7]>it.maxBucket))return false;
    if(it.book&&!r[17])return false;
    return true;
  });
  if(out.length<5&&it.genres.length)out=pool.slice();
  out=out.slice().sort((a,b)=>jpScore(b)-jpScore(a)).slice(0,30);
  AI.gx={it:it,res:out};
  if(!out.length){
    panel.innerHTML=`<div class="aiph"><div><span class="k">AI PICK · ${esc((GXC[S.country]||{}).ko||'')}</span><h2>조건을 조금 바꿔 볼까요</h2><div class="q">“${esc(q)}”</div></div><button class="aix" aria-label="닫기">×</button></div><div class="aiempty">이 조건에 맞는 집을 찾지 못했습니다. 지역이나 음식을 조금 넓혀 다시 시도해 보세요.</div>`;
    return;
  }
  const cards=out.slice(0,5).map((r,i)=>`<button class="aicard" data-gx="${i}" aria-label="${esc(r[0])} 상세 보기">
      ${thumb(rImg(r),'',r[0])}
      <div class="aiin"><div class="nm"><i class="rank">${String(i+1).padStart(2,'0')}</i>${esc(r[0])}${gxAlt(r)?`<span class="jpn">${esc(gxAlt(r))}</span>`:''}</div>
      <div class="mt">${esc([jWard(r),r[2],gName(r),priceTxt(r)].filter(Boolean).join(' · '))}${r[5]?' · ★'+r[5].toFixed(1):''}</div>
      <div class="rs">${esc(gxNote(r))}</div>
      <div class="sc">감도 ${r[9]}</div></div></button>`).join('');
  panel.innerHTML=`<div class="aiph"><div><span class="k">AI PICK · ${esc((GXC[S.country]||{}).ko||'')} TOP ${Math.min(5,out.length)}</span><h2>이런 곳은 어떠세요</h2><div class="q">“${esc(q)}” — ${esc(it.tags.map(t=>t.label).join(' · ')||'추천')}</div></div>
    <div class="aiph-act"><button class="aix" aria-label="닫기">×</button></div></div>
    <div class="aicards">${cards}</div>
    <div class="aifoot"><span class="note">카드를 누르면 지도·리스트·비서 노트가 같은 조건으로 맞춰집니다.</span>
    <button data-aiview="map">지도에서 보기</button><button data-aiview="list">리스트로 보기</button>
    <button class="dark" data-aiview="reset">조건 초기화</button></div>`;
  toast(out.length+'곳을 골랐습니다');
}
