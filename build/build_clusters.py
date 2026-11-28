import duckdb, time, os, glob
con = duckdb.connect()   # in-memory, no big file
con.execute("SET memory_limit='600MB'; SET threads=1; SET temp_directory='/workspace/fnb-curator/work/duck'; SET preserve_insertion_order=false;")
t=time.time()
os.makedirs('/workspace/fnb-curator/work/parts', exist_ok=True)
for f in glob.glob('/workspace/fnb-curator/work/parts/*.parquet'): os.remove(f)

con.execute("CREATE VIEW p0 AS SELECT * FROM read_parquet('/workspace/fnb-curator/work/pts.parquet')")
# ---- enriched points (flags), materialized once ----
con.execute("""
CREATE TABLE pts2 AS
SELECT p.*, coalesce(mf.grade,0)::SMALLINT mflag, coalesce(bb.ribbon,0)::SMALLINT bbr,
  regexp_replace(lower(coalesce(p.name,'')), '[^0-9a-z가-힣]', '', 'g') nn2
FROM p0 p
LEFT JOIN (
  SELECT try_cast(카카오ID AS VARCHAR) kid, max(CASE 등급 WHEN '미쉐린 3스타' THEN 5 WHEN '미쉐린 2스타' THEN 4 WHEN '미쉐린 1스타' THEN 3 WHEN '빕구르망' THEN 2 ELSE 1 END)::SMALLINT grade
  FROM read_parquet('/workspace/food_ontology_ext/data/michelin_2026_selection.parquet') WHERE 카카오ID IS NOT NULL GROUP BY 1
) mf ON p.pid=mf.kid AND p.src='k'
LEFT JOIN (
  SELECT v_rid, max(CASE WHEN ribbon='3' THEN 3 WHEN ribbon='2' THEN 2 ELSE 1 END)::SMALLINT ribbon
  FROM read_csv_auto('/workspace/blueribbon_full_db/data/blueribbon_public_matched.csv') WHERE matched=1 GROUP BY 1
) bb ON p.pid=bb.v_rid AND p.src='d'
""")
# michelin rows themselves: carry grade from name join is unnecessary if matched through kakao; unmatched michelin kept with own src
con.execute("""
UPDATE pts2 SET mflag = CASE WHEN tagline LIKE '%3스타%' THEN 5 WHEN tagline LIKE '%2스타%' THEN 4 WHEN tagline LIKE '%1스타%' THEN 3 WHEN tagline='빕구르망' THEN 2 ELSE 1 END
WHERE src='m'
""")
con.execute("UPDATE pts2 SET sido = CASE sido WHEN 'Seoul' THEN '서울' WHEN 'Busan' THEN '부산' ELSE sido END")
con.execute("UPDATE pts2 SET sido='기타' WHERE sido IS NULL OR sido='' OR sido='해외'")

# ---- franchise brand prefixes ----
con.execute("""
CREATE TABLE fbr AS SELECT DISTINCT regexp_replace(lower(브랜드명), '[^0-9a-z가-힣]', '', 'g') bn
FROM read_parquet('/workspace/franchise_ftc_db/data/brand_master_full.parquet')
WHERE 업종대분류='외식' AND coalesce(가맹점수,0)>=20 AND length(regexp_replace(lower(브랜드명),'[^0-9a-z가-힣]','','g'))>=2
""")
con.execute("CREATE TABLE fbr4 AS SELECT DISTINCT left(bn,4) b4 FROM fbr")
con.execute("ALTER TABLE pts2 ADD COLUMN c4 VARCHAR")
con.execute("UPDATE pts2 SET c4=left(nn2,4)")

sidos=[r[0] for r in con.execute("select sido, count(*) c from pts2 group by 1 order by c desc").fetchall()]
print('sidos',sidos, round(time.time()-t,1))

def build_part(sd, i):
    con.execute(f"CREATE OR REPLACE TABLE pp AS SELECT * FROM pts2 WHERE sido='{sd}'")
    con.execute("""
    CREATE OR REPLACE TABLE cl AS
    SELECT nn2 nn, gx, gy,
      arg_max(name, (CASE src WHEN 'm' THEN 7 WHEN 'x' THEN 6 WHEN 'c' THEN 5 WHEN 't' THEN 4 WHEN 'd' THEN 3 WHEN 'n' THEN 2 ELSE 1 END)*1000 + least(length(coalesce(name,'')),900)) name,
      arg_max(cate, (CASE src WHEN 'x' THEN 6 WHEN 'm' THEN 5 WHEN 'c' THEN 4 WHEN 't' THEN 3 WHEN 'd' THEN 2 ELSE 1 END)*1000 + least(length(coalesce(cate,'')),900)) cate,
      arg_max(sido, CASE src WHEN 'k' THEN 5 WHEN 'n' THEN 4 WHEN 'x' THEN 3 WHEN 'd' THEN 2 ELSE 1 END) sido,
      arg_max(sigungu, CASE src WHEN 'k' THEN 5 WHEN 'n' THEN 4 WHEN 'x' THEN 3 WHEN 'd' THEN 2 ELSE 1 END) sigungu,
      arg_max(dong, CASE src WHEN 'k' THEN 5 WHEN 'n' THEN 4 WHEN 'x' THEN 3 WHEN 'd' THEN 2 ELSE 1 END) dong,
      arg_max(addr, CASE src WHEN 'k' THEN 5 WHEN 'n' THEN 4 WHEN 'x' THEN 3 WHEN 'd' THEN 2 ELSE 1 END) addr,
      avg(lat)::DOUBLE lat, avg(lon)::DOUBLE lon,
      count(DISTINCT src)::TINYINT nsrc,
      max(CASE WHEN src='n' THEN reviews END)::INT rv_n, max(CASE WHEN src='k' THEN reviews END)::INT rv_k,
      max(CASE WHEN src='d' THEN reviews END)::INT rv_d, max(CASE WHEN src='t' THEN reviews END)::INT rv_t,
      max(CASE WHEN src='x' THEN reviews END)::INT rv_x,
      max(rating_cnt)::INT kcnt,
      sum(CASE WHEN rating>0 AND coalesce(rating_cnt,0)>0 THEN rating*rating_cnt END)::DOUBLE rsum,
      sum(CASE WHEN rating>0 AND coalesce(rating_cnt,0)>0 THEN rating_cnt END)::INT rcnt,
      max(CASE WHEN src='x' AND rating>0 THEN rating END)::DOUBLE cs_r,
      max(CASE WHEN src='t' AND tb_rating>0 THEN tb_rating END)::DOUBLE tb_r,
      max(CASE WHEN src='m' AND rating>0 THEN rating END)::DOUBLE mc_r,
      max(CASE WHEN src='n' AND rating>0 THEN rating END)::DOUBLE nv_r,
      max(CASE WHEN src='k' AND rating>0 THEN rating END)::DOUBLE kk_r,
      max(CASE WHEN src='d' AND dako>0 THEN dako END)::DOUBLE dako,
      max(mflag)::TINYINT mflag, max(bbr)::TINYINT bbr,
      count(CASE WHEN src='c' THEN 1 END)::TINYINT cur_n,
      max(reservable)::TINYINT reserv, max(waiting)::TINYINT waitf, max(wait_cnt)::INT wcnt,
      avg(price)::DOUBLE price,
      arg_max(menu, CASE src WHEN 'x' THEN 5 WHEN 'n' THEN 4 WHEN 't' THEN 3 ELSE 1 END || least(length(coalesce(menu,'')),900)) menu,
      any_value(tagline) tagline,
      max(CASE WHEN src='x' THEN 1 ELSE 0 END)::TINYINT has_ct,
      max(CASE WHEN src='t' THEN 1 ELSE 0 END)::TINYINT has_tb,
      max(CASE WHEN src='k' THEN 1 ELSE 0 END)::TINYINT has_k,
      max(CASE WHEN src='n' THEN 1 ELSE 0 END)::TINYINT has_n,
      max(CASE WHEN src='d' THEN 1 ELSE 0 END)::TINYINT has_dc,
      max(brand) kbrand
    FROM pp GROUP BY nn2,gx,gy
    """)
    con.execute("ALTER TABLE cl ADD COLUMN franchise TINYINT DEFAULT 0")
    con.execute("ALTER TABLE cl ADD COLUMN c4 VARCHAR")
    con.execute("UPDATE cl SET c4=left(nn,4)")
    con.execute("""
      UPDATE cl SET franchise=1 FROM (
        SELECT DISTINCT c.nn,c.gx,c.gy FROM cl c JOIN fbr4 f ON c.c4=f.b4 JOIN fbr b ON starts_with(c.nn,b.bn)
      ) x WHERE cl.nn=x.nn AND cl.gx=x.gx AND cl.gy=x.gy
    """)
    con.execute("""UPDATE cl SET franchise=1 WHERE kbrand IS NOT NULL AND length(kbrand)>=2 AND nn LIKE '%'||regexp_replace(lower(kbrand),'[^0-9a-z가-힣]','','g')||'%'""")
    con.execute(f"COPY cl TO '/workspace/fnb-curator/work/parts/{i:02d}.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)")
    n=con.execute("select count(*) from cl").fetchone()[0]; fr=con.execute("select sum(franchise) from cl").fetchone()[0]
    print(sd,n,'franchise',fr, round(time.time()-t,1), flush=True)

for i,sd in enumerate(sidos): build_part(sd,i)
print('parts done', round(time.time()-t,1))
