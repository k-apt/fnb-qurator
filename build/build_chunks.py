import duckdb, json, os, time, math, collections
con=duckdb.connect(); con.execute("SET memory_limit='600MB'; SET threads=1; SET temp_directory='/workspace/fnb-curator/work/duck';")
SRC='/workspace/fnb-curator/work/final2.parquet'
OUT='/workspace/fnb-curator/public/data'
os.makedirs(OUT, exist_ok=True)
t=time.time()

GENRES=['한식·분식','일식·스시','중식','양식·이탈리안','아시안','고기·구이','해산물','치킨·닭','카페·디저트','주점·와인·바','뷔페·호텔','기타']
GI={g:i for i,g in enumerate(GENRES)}

rows=con.execute(f"""
SELECT sido, coalesce(nullif(trim(sigungu),''),'기타') sg, count(*) n, avg(lat) lat, avg(lon) lon,
  sum(CASE WHEN sens>=50 THEN 1 ELSE 0 END) curated
FROM '{SRC}' GROUP BY 1,2 ORDER BY 1, n DESC
""").fetchall()
print('regions', len(rows), round(time.time()-t,1))

index={'generated':'2026-11-27','genres':GENRES,'total':0,'sidos':[]}
sido_map=collections.OrderedDict()
regions=[]
for i,(sido,sg,n,lat,lon,cur) in enumerate(rows):
    rid=f"r{i:03d}"
    regions.append((rid,sido,sg))
    sido_map.setdefault(sido, {'name':sido,'regions':[],'n':0})
    sido_map[sido]['regions'].append({'id':rid,'sg':sg,'n':n,'lat':round(lat,3),'lon':round(lon,3),'curated':cur})
    sido_map[sido]['n']+=n
    index['total']+=n

ORDER='ORDER BY sens DESC, reviews DESC'
stats={}
cols="name, genre, coalesce(dong,'') dong, lat, lon, coalesce(rating,0) rating, reviews, plev, pop, sens, reserv, waitf, franchise, mflag, bbr, cur_n, CASE WHEN cs_r IS NOT NULL THEN 1 ELSE 0 END has_ct, CASE WHEN tb_r IS NOT NULL THEN 1 ELSE 0 END has_tb, y0, coalesce(menu,'') menu, coalesce(addr,'') addr"
for i,(sido,sg,n,lat,lon,cur) in enumerate(rows):
    rid=f"r{i:03d}"
    data=con.execute(f"SELECT {cols} FROM '{SRC}' WHERE sido=? AND coalesce(nullif(trim(sigungu),''),'기타')=? {ORDER}",[sido,sg]).fetchall()
    out=[]
    for (name,genre,dong,lat2,lon2,rating,reviews,plev,pop,sens,reserv,waitf,franchise,mflag,bbr,cur_n,has_ct,has_tb,y0,menu,addr) in data:
        flags=0
        if reserv: flags|=1
        if waitf or (False): flags|=2
        if franchise: flags|=4
        if mflag: flags|=8
        if bbr: flags|=16
        if cur_n: flags|=32
        if has_ct: flags|=64
        if has_tb: flags|=128
        flags |= (min(mflag,5))<<8
        flags |= (min(bbr,3))<<11
        flags |= (min(cur_n,7))<<13
        out.append([
            name, GI.get(genre,11), dong[:14], round(lat2,5), round(lon2,5),
            round(rating,1), int(reviews) if reviews else 0, int(plev or 0),
            int(round(pop)), int(round(sens)), flags, int(y0) if y0 else 0,
            menu[:40], addr[:60]
        ])
    with open(f"{OUT}/{rid}.json",'w',encoding='utf-8') as f:
        json.dump(out,f,ensure_ascii=False,separators=(',',':'))
    stats[rid]=n

index['sidos']=[v for v in sido_map.values()]
with open(f"{OUT}/index.json",'w',encoding='utf-8') as f:
    json.dump(index,f,ensure_ascii=False,separators=(',',':'))
print('chunks', len(rows), 'total', index['total'], round(time.time()-t,1))

# ---- nationwide featured ----
feat=con.execute(f"""
SELECT name, genre, sido, sigungu, dong, addr, lat, lon, rating, reviews, plev, pop, sens,
  mflag, bbr, cur_n, reserv, waitf, (cs_r IS NOT NULL) has_ct, (tb_r IS NOT NULL) has_tb, menu, tagline
FROM '{SRC}'
WHERE sens>=35 AND (reviews>=15 OR mflag>0 OR bbr>0 OR cur_n>0)
ORDER BY (sens*1.0 + least(reviews,3000)/300.0) DESC
LIMIT 600
""").fetchall()
fs=[]
for (name,genre,sido,sg,dong,addr,lat,lon,rating,reviews,plev,pop,sens,mflag,bbr,cur_n,reserv,waitf,has_ct,has_tb,menu,tagline) in feat:
    fs.append({'n':name,'g':GI.get(genre,11),'sido':sido,'sg':sg or '','dong':dong or '','addr':addr or '',
      'lat':round(lat,5),'lon':round(lon,5),'r':round(rating or 0,1),'rc':int(reviews or 0),
      'p':int(plev or 0),'pop':int(round(pop)),'sens':int(round(sens)),
      'mi':int(mflag or 0),'bb':int(bbr or 0),'cu':int(cur_n or 0),
      'bk':int(reserv or 0),'wt':int(waitf or 0),'ct':int(has_ct or 0),'tb':int(has_tb or 0),
      'menu':(menu or '')[:50],'tg':(tagline or '')[:60]})
json.dump(fs,open(f'{OUT}/featured.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))

# ---- stats ----
st=con.execute(f"""SELECT count(*) total,
 sum(CASE WHEN nsrc>1 THEN 1 ELSE 0 END) multi,
 sum(CASE WHEN nsrc=1 THEN 1 ELSE 0 END) single,
 sum(CASE WHEN mflag>0 THEN 1 ELSE 0 END) mi, sum(CASE WHEN bbr>0 THEN 1 ELSE 0 END) bb,
 sum(CASE WHEN cur_n>0 THEN 1 ELSE 0 END) cu, sum(franchise) fr,
 sum(CASE WHEN plev>0 THEN 1 ELSE 0 END) priced,
 sum(CASE WHEN y0>0 THEN 1 ELSE 0 END) yr
 FROM '{SRC}'""").fetchone()
keys=['total','multi','single','michelin','blueribbon','curation10','franchise','priced','years']
sdict=dict(zip(keys,st))
json.dump(sdict,open(f'{OUT}/stats.json','w'),ensure_ascii=False)
print(sdict)
print('featured',len(fs),'elapsed',round(time.time()-t,1))
