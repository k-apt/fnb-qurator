import duckdb, json, time
con=duckdb.connect(); con.execute("SET memory_limit='700MB'; SET threads=1; SET temp_directory='/workspace/fnb-curator/work/duck';")
SRC='/workspace/fnb-curator/work/final2.parquet'
OUT='/workspace/fnb-curator/public/data/national_sample.json'
GENRES=['한식·분식','일식·스시','중식','양식·이탈리안','아시안','고기·구이','해산물','치킨·닭','카페·디저트','주점·와인·바','뷔페·호텔','기타']
GI={g:i for i,g in enumerate(GENRES)}
t=time.time()
rows=con.execute(f"""
WITH r AS (
  SELECT *, row_number() OVER (PARTITION BY sido, coalesce(nullif(trim(sigungu),''),'기타')
                            ORDER BY sens DESC, reviews DESC) rnk,
            row_number() OVER (PARTITION BY sido, coalesce(nullif(trim(sigungu),''),'기타')
                            ORDER BY md5(name || lat::VARCHAR) ) rnd
  FROM '{SRC}'
  WHERE name IS NOT NULL AND name<>'' AND lat BETWEEN 33 AND 39.5 AND lon BETWEEN 124 AND 132
)
SELECT name, genre, coalesce(dong,''), lat, lon, coalesce(rating,0), coalesce(reviews,0), coalesce(plev,0),
  pop, sens, reserv, waitf, franchise, mflag, bbr, cur_n,
  CASE WHEN cs_r IS NOT NULL THEN 1 ELSE 0 END, CASE WHEN tb_r IS NOT NULL THEN 1 ELSE 0 END,
  y0, coalesce(menu,''), coalesce(addr,'')
FROM r WHERE rnk<=3 OR rnd<=20
""").fetchall()
print('rows',len(rows), round(time.time()-t,1))
out=[]
for (name,genre,dong,lat,lon,rating,reviews,plev,pop,sens,reserv,waitf,franchise,mflag,bbr,cur_n,has_ct,has_tb,y0,menu,addr) in rows:
    flags=0
    if reserv: flags|=1
    if waitf: flags|=2
    if franchise: flags|=4
    if mflag: flags|=8
    if bbr: flags|=16
    if cur_n: flags|=32
    if has_ct: flags|=64
    if has_tb: flags|=128
    flags|=(min(int(mflag),5))<<8
    flags|=(min(int(bbr),3))<<11
    flags|=(min(int(cur_n),7))<<13
    out.append([name, GI.get(genre,11), (dong or '')[:14], round(lat,5), round(lon,5),
                round(rating,1), int(reviews or 0), int(plev or 0),
                int(round(pop)), int(round(sens)), flags, int(y0) if y0 else 0,
                (menu or '')[:40], (addr or '')[:60]])
json.dump(out, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
print('saved', OUT, len(out), 'elapsed', round(time.time()-t,1))
import collections
print('sens dist', collections.Counter(min(100,x[9]//10*10) for x in out).most_common())
print('pop dist', collections.Counter(min(100,x[8]//10*10) for x in out).most_common())
