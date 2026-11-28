import duckdb, json, os
con=duckdb.connect(); con.execute("SET memory_limit='400MB'")
SRC='/workspace/fnb-curator/work/final2.parquet'; OUT='/workspace/fnb-curator/public/data'
GENRES=['한식·분식','일식·스시','중식','양식·이탈리안','아시안','고기·구이','해산물','치킨·닭','카페·디저트','주점·와인·바','뷔페·호텔','기타']
GI={g:i for i,g in enumerate(GENRES)}
sidos=[r[0] for r in con.execute(f"select distinct sido from '{SRC}' order by 1").fetchall()]
idx={}
for i,sd in enumerate(sidos):
    rows=con.execute(f"""SELECT name,genre,dong,lat,lon,coalesce(rating,0),reviews,plev,pop,sens,reserv,waitf,franchise,mflag,bbr,cur_n,
      CASE WHEN cs_r IS NOT NULL THEN 1 ELSE 0 END, CASE WHEN tb_r IS NOT NULL THEN 1 ELSE 0 END, y0, coalesce(menu,''), coalesce(addr,'')
      FROM '{SRC}' WHERE sido=? ORDER BY sens DESC, reviews DESC LIMIT 2500""",[sd]).fetchall()
    out=[]
    for (name,genre,dong,lat,lon,rating,reviews,plev,pop,sens,reserv,waitf,franchise,mflag,bbr,cur_n,ct,tb,y0,menu,addr) in rows:
        fl=(1 if reserv else 0)|(2 if waitf else 0)|(4 if franchise else 0)|(8 if mflag else 0)|(16 if bbr else 0)|(32 if cur_n else 0)|(64 if ct else 0)|(128 if tb else 0)|(min(mflag,5)<<8)|(min(bbr,3)<<11)|(min(cur_n,7)<<13)
        out.append([name,GI.get(genre,11),(dong or "")[:14],round(lat,5),round(lon,5),round(rating,1),int(reviews or 0),int(plev or 0),int(round(pop)),int(round(sens)),fl,int(y0 or 0),(menu or "")[:40],(addr or "")[:60]])
    fn=f"s{i:02d}.json"; json.dump(out,open(f"{OUT}/{fn}",'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
    idx[sd]={'f':fn,'n':len(out)}
    print(sd,len(out))
json.dump(idx,open(f'{OUT}/sido_index.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
