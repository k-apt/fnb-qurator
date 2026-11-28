import duckdb, time
con=duckdb.connect()
con.execute("SET memory_limit='620MB'; SET threads=1; SET temp_directory='/workspace/fnb-curator/work/duck'; SET preserve_insertion_order=false;")
t=time.time()

GENRE = """
CASE
 WHEN cate IS NULL THEN '기타'
 WHEN regexp_matches(cate,'스시|초밥|사시미|오마카세|일식|이자카야|돈카츠|라멘|우동|소바|덮밥|일본') THEN '일식·스시'
 WHEN regexp_matches(cate,'중식|중국|짜장|짬뽕|딤섬|마라|양꼬치') THEN '중식'
 WHEN regexp_matches(cate,'이탈리|파스타|피자|스테이크|양식|프렌치|프랑스|스페인|멕시|브런치|버거|샌드위치|델리') THEN '양식·이탈리안'
 WHEN regexp_matches(cate,'베트남|쌀국수|태국|인도|커리|아시안|동남아|퓨전') THEN '아시안'
 WHEN regexp_matches(cate,'삼겹|갈비|구이|고기|곱창|막창|대창|숯불|바베큐|정육') THEN '고기·구이'
 WHEN regexp_matches(cate,'회|횟집|해산물|조개|게|랍스터|장어|복어|생선|수산') THEN '해산물'
 WHEN regexp_matches(cate,'분식|김밥|떡볶이|국수|칼국수|만두|토스트|김치찌개|찌개|국밥|백반|한식|냉면|비빔밥|죽') THEN '한식·분식'
 WHEN regexp_matches(cate,'치킨|닭') THEN '치킨·닭'
 WHEN regexp_matches(cate,'카페|디저트|베이커리|빵|케이크|커피|아이스크림|차|브런치카페') THEN '카페·디저트'
 WHEN regexp_matches(cate,'와인|칵테일|바|펍|호프|맥주|위스키|사케|주점|술집|rum|bar') THEN '주점·와인·바'
 WHEN regexp_matches(cate,'뷔페|부페|호텔') THEN '뷔페·호텔'
 ELSE '기타'
END
"""

con.execute(f"""
CREATE TABLE base AS
SELECT c.*, y.y0,
  {GENRE} genre,
  coalesce(rv_n,0)+coalesce(rv_k,0)+coalesce(rv_d,0)+coalesce(rv_t,0) rev
FROM read_parquet('/workspace/fnb-curator/work/parts/*.parquet') c
LEFT JOIN read_parquet('/workspace/fnb-curator/work/years.parquet') y ON c.nn=y.nn AND c.gx=y.gx AND c.gy=y.gy
""")
print('base',con.execute("select count(*) from base").fetchone(), round(time.time()-t,1))

# category median price (from catchtable, 만원)
con.execute(f"""
CREATE TABLE pmed AS
SELECT {GENRE.replace('cate','food_kind')} genre, median(price) mp, count(*) n FROM (
  SELECT food_kind, price_mid_10k price
  FROM read_parquet('/workspace/catchtable_db/data/catchtable_shops.parquet')
  WHERE price_mid_10k IS NOT NULL AND price_mid_10k>0 AND price_mid_10k<40
) GROUP BY 1
""")
pm = dict(con.execute("select genre, mp from pmed").fetchall())
print('price medians', pm)

con.execute("ALTER TABLE base ADD COLUMN plev TINYINT")
con.execute("""
UPDATE base SET plev = CASE
  WHEN price IS NOT NULL AND price>0 THEN
    CASE WHEN price<1.5 THEN 1 WHEN price<3 THEN 2 WHEN price<6 THEN 3 WHEN price<10 THEN 4 ELSE 5 END
  ELSE 0 END
""")
med_sql = " ".join([f"WHEN genre='{g}' THEN {round(v)}" for g,v in pm.items()])
con.execute(f"ALTER TABLE base ADD COLUMN pest TINYINT DEFAULT 0")
con.execute(f"UPDATE base SET pest = CASE WHEN plev>0 THEN plev ELSE CASE {med_sql} ELSE 3 END END")

# ---- scores ----
con.execute("ALTER TABLE base ADD COLUMN rating2 DOUBLE")
con.execute("""
UPDATE base SET rating2 = CASE
  WHEN rcnt>=20 THEN rsum/rcnt
  WHEN rcnt>0 THEN (rsum/rcnt)*0.7 + 4.3*0.3
  ELSE coalesce(cs_r, tb_r, mc_r, nv_r, kk_r)
END
""")
con.execute("ALTER TABLE base ADD COLUMN pop REAL")
con.execute("""
UPDATE base SET pop = least(100, 100*pow(least(1.0, ln(1+rev)/ln(1+9000.0)), 0.55) + least(8, (nsrc-1)*2.0)
  + CASE WHEN rev=0 AND (mflag>0 OR cur_n>0 OR has_ct=1 OR has_tb=1) THEN 6 ELSE 0 END)
""")

# ---- sens v2 (라이브 배포본과 같은 스케일) ----
# 두 축의 합: (1) 평점 축 — rating2 3.85 미만 0, 4.80 이상 58까지 선형
#             (2) 큐레이션 축 — 미쉐린 16·블루리본 18·큐레이션 목록 7·다코(50↑3/65↑6)·캐치(4.5↑5/4.7↑8)·테이블링(4.3↑3/4.6↑6), 최대 55
# 평점 미상은 3.9로 두어 3.05에서 시작하고, 프랜차이즈는 -10. 총합 0~100.
con.execute("ALTER TABLE base ADD COLUMN sens REAL")
con.execute("""
UPDATE base SET sens = greatest(0, least(100,
   least(58, greatest(0, (coalesce(rating2,3.9)-3.85)*58.0/0.95))
   + least(55,
       coalesce(mflag,0)*16 + coalesce(bbr,0)*18 + coalesce(cur_n,0)*7
       + CASE WHEN dako>=65 THEN 6 WHEN dako>=50 THEN 3 ELSE 0 END
       + CASE WHEN cs_r>=4.7 THEN 8 WHEN cs_r>=4.5 THEN 5 ELSE 0 END
       + CASE WHEN tb_r>=4.6 THEN 6 WHEN tb_r>=4.3 THEN 3 ELSE 0 END)
   - franchise*10
))
""")
print('score stats', con.execute("select round(avg(pop),1), round(avg(sens),1), sum(case when sens>=50 then 1 else 0 end), sum(case when sens>=35 then 1 else 0 end) from base").fetchone(), round(time.time()-t,1))

con.execute("""
COPY (
 SELECT nn,name,genre,cate,sido,sigungu,dong,addr,lat,lon,rating2 rating,rev reviews,plev,pest,pest as price_level,
   pop,sens,mflag,bbr,cur_n,cs_r,tb_r,dako,reserv,waitf,franchise,y0,menu,tagline,nsrc
 FROM base
) TO '/workspace/fnb-curator/work/final.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
# final2 = 청크 빌더가 읽는 산출물 (sens 컬럼을 마지막에 둔 기존 레이아웃 유지)
con.execute("""
COPY (
 SELECT nn,name,genre,cate,sido,sigungu,dong,addr,lat,lon,rating,reviews,plev,pest,price_level,
   pop,mflag,bbr,cur_n,cs_r,tb_r,dako,reserv,waitf,franchise,y0,menu,tagline,nsrc,sens
 FROM read_parquet('/workspace/fnb-curator/work/final.parquet')
) TO '/workspace/fnb-curator/work/final2.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
print('final rows',con.execute("select count(*) from read_parquet('/workspace/fnb-curator/work/final2.parquet')").fetchone(), round(time.time()-t,1))
