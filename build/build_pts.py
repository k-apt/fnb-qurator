import duckdb, os, time
os.makedirs('/workspace/fnb-curator/work', exist_ok=True)
os.makedirs('/workspace/tmp/duck', exist_ok=True)
con = duckdb.connect('/workspace/fnb-curator/work/build.duckdb')
con.execute("SET memory_limit='420MB'; SET threads=1; SET temp_directory='/workspace/tmp/duck'; SET preserve_insertion_order=false;")
t=time.time()

con.execute("DROP TABLE IF EXISTS pts")
con.execute("""
CREATE TABLE pts AS
WITH k AS (
  SELECT 'k'::VARCHAR src, place_id::VARCHAR pid, name, sido, sigungu, dong,
    coalesce(road_address, jibun_address) addr, cate_l2 cate,
    try_cast(lat AS DOUBLE) lat, try_cast(lon AS DOUBLE) lon,
    try_cast(rating AS DOUBLE) rating, try_cast(rating_cnt AS INT) rating_cnt, try_cast(review_cnt AS INT) reviews,
    CASE WHEN has_appointment='true' THEN 1 ELSE 0 END reservable, 0 waiting, 0 wait_cnt,
    NULL::DOUBLE price, NULL::DOUBLE dako, NULL::DOUBLE cs_rating, NULL::INT cs_reviews, 0 cs_book, 0 cs_wait,
    NULL::DOUBLE tb_rating, NULL::INT tb_reviews, 0 tb_wait, 0 tb_reserve,
    brand, NULL::VARCHAR menu, NULL::VARCHAR tagline, NULL::VARCHAR badges, phone
  FROM read_parquet('/workspace/kakaomap_food_db/data/kakaomap_food_master.parquet')
  WHERE open_status='Y' AND lat IS NOT NULL
), n AS (
  SELECT 'n' src, place_id::VARCHAR pid, 식당명 name, 시도 sido, 시군구 sigungu, 동 dong,
    coalesce(도로명주소, 전체주소, 지번주소) addr, 카테고리 cate,
    try_cast(위도 AS DOUBLE) lat, try_cast(경도 AS DOUBLE) lon,
    try_cast(별점 AS DOUBLE) rating, 0 rating_cnt,
    coalesce(try_cast(방문자리뷰수 AS INT),0)+coalesce(try_cast(블로그리뷰수 AS INT),0) reviews,
    CASE WHEN try_cast(예약 AS INT)>0 OR try_cast(네이버예약 AS INT)>0 THEN 1 ELSE 0 END reservable,
    0 waiting, 0 wait_cnt,
    CASE WHEN try_cast(평균결제_총 AS DOUBLE)>0 THEN try_cast(평균결제_총 AS DOUBLE)/10000.0 END price,
    NULL::DOUBLE dako, NULL::DOUBLE cs_rating, NULL::INT cs_reviews, 0 cs_book, 0 cs_wait,
    NULL::DOUBLE tb_rating, NULL::INT tb_reviews, 0 tb_wait, 0 tb_reserve,
    NULL::VARCHAR brand, 대표메뉴 menu, NULL::VARCHAR tagline, NULL::VARCHAR badges, NULL::VARCHAR phone
  FROM read_parquet('/workspace/naver_place_db/data/naver_place_전국.parquet')
  WHERE 위도 IS NOT NULL AND (영업상태 IS NULL OR 영업상태 LIKE '%영업%')
), d AS (
  SELECT 'd' src, v_rid::VARCHAR pid, coalesce(nullif(name_full,''), name) name, sido, sigungu, dong,
    coalesce(road_addr, addr) addr, category1 cate,
    try_cast(lat AS DOUBLE) lat, try_cast(lng AS DOUBLE) lon,
    NULL::DOUBLE rating, 0 rating_cnt, coalesce(try_cast(review_cnt AS INT),0) reviews,
    0 reservable, 0 waiting, 0 wait_cnt,
    NULL::DOUBLE price, try_cast(dako_score AS DOUBLE) dako,
    try_cast(user_score AS DOUBLE) cs_rating, try_cast(review_cnt AS INT) cs_reviews, 0 cs_book, 0 cs_wait,
    NULL::DOUBLE tb_rating, NULL::INT tb_reviews, 0 tb_wait, 0 tb_reserve,
    NULL::VARCHAR brand, NULL::VARCHAR menu, NULL::VARCHAR tagline, keywords badges, NULL::VARCHAR phone
  FROM read_parquet('/workspace/diningcode_full_db/data/diningcode_all.parquet')
  WHERE lat IS NOT NULL
), t AS (
  SELECT 't' src, store_id::VARCHAR pid, name, sido, sigungu, dong, coalesce(address_road,address_full,address_jibun) addr, category cate,
    try_cast(lat AS DOUBLE) lat, try_cast(lng AS DOUBLE) lon,
    NULL::DOUBLE rating, 0 rating_cnt, coalesce(try_cast(review_cnt AS INT),0) reviews,
    use_reservation reservable, use_waiting waiting, coalesce(try_cast(waiting_count AS INT),0) wait_cnt,
    CASE WHEN try_cast(menu_med_price AS DOUBLE)>0 THEN try_cast(menu_med_price AS DOUBLE)/10000.0 END price,
    NULL::DOUBLE dako, NULL::DOUBLE cs_rating, NULL::INT cs_reviews, 0 cs_book, 0 cs_wait,
    try_cast(polle_rating AS DOUBLE) tb_rating, try_cast(polle_review_cnt AS INT) tb_reviews, use_waiting tb_wait, use_reservation tb_reserve,
    NULL::VARCHAR brand, main_menu menu, excerpt tagline, service_tags badges, tel phone
  FROM read_parquet('/workspace/tabling_db/data/tabling_stores.parquet')
  WHERE lat IS NOT NULL
), c AS (
  SELECT 'c' src, (source_key||'_'||place_id)::VARCHAR pid, place_name name, sido, sigungu, region dong,
    address addr, category cate,
    try_cast(lat AS DOUBLE) lat, try_cast(lng AS DOUBLE) lon,
    try_cast(rating AS DOUBLE) rating, 0 rating_cnt, coalesce(try_cast(reviews AS INT),0) reviews,
    0 reservable, 0 waiting, 0 wait_cnt,
    NULL::DOUBLE price, NULL::DOUBLE dako, NULL::DOUBLE cs_rating, NULL::INT cs_reviews, 0 cs_book, 0 cs_wait,
    NULL::DOUBLE tb_rating, NULL::INT tb_reviews, 0 tb_wait, 0 tb_reserve,
    NULL::VARCHAR brand, NULL::VARCHAR menu, theme tagline, curation_tag badges, NULL::VARCHAR phone
  FROM read_parquet('/workspace/fnb_curation10_db/data/curation10_all.parquet')
  WHERE lat IS NOT NULL
), m AS (
  SELECT 'm' src, michelin_id::VARCHAR pid, 매장명 name, 도시 sido, NULL::VARCHAR sigungu, NULL::VARCHAR dong,
    주소 addr, 음식종류 cate,
    try_cast(위도 AS DOUBLE) lat, try_cast(경도 AS DOUBLE) lon,
    try_cast(카카오별점 AS DOUBLE) rating, 0 rating_cnt, coalesce(try_cast(카카오리뷰수 AS INT),0) reviews,
    0 reservable, 0 waiting, 0 wait_cnt,
    NULL::DOUBLE price, NULL::DOUBLE dako, NULL::DOUBLE cs_rating, NULL::INT cs_reviews, 0 cs_book, 0 cs_wait,
    NULL::DOUBLE tb_rating, NULL::INT tb_reviews, 0 tb_wait, 0 tb_reserve,
    NULL::VARCHAR brand, NULL::VARCHAR menu, 등급 tagline, 등급 badges, 전화 phone
  FROM read_parquet('/workspace/food_ontology_ext/data/michelin_2026_selection.parquet')
  WHERE 위도 IS NOT NULL
), ct AS (
  SELECT 'x' src, alias::VARCHAR pid, shop_name name, sido, sigungu, dong, address addr, food_kind cate,
    try_cast(kakao_lat AS DOUBLE) lat, try_cast(kakao_lon AS DOUBLE) lon,
    NULL::DOUBLE rating, 0 rating_cnt, coalesce(try_cast(review_cnt AS INT),0) reviews,
    coalesce(try_cast(online_bookable AS INT),0) reservable, coalesce(try_cast(waiting AS INT),0) waiting, 0 wait_cnt,
    try_cast(price_mid_10k AS DOUBLE) price,
    NULL::DOUBLE dako, try_cast(rating AS DOUBLE) cs_rating, try_cast(review_cnt AS INT) cs_reviews,
    coalesce(try_cast(online_bookable AS INT),0) cs_book, coalesce(try_cast(waiting AS INT),0) cs_wait,
    NULL::DOUBLE tb_rating, NULL::INT tb_reviews, 0 tb_wait, 0 tb_reserve,
    NULL::VARCHAR brand, menu_sample menu, tagline, badges, phone
  FROM read_parquet('/workspace/food_ontology_ext/data/catchtable_with_kakao.parquet')
  WHERE false
)
SELECT * FROM k UNION ALL SELECT * FROM n UNION ALL SELECT * FROM d UNION ALL SELECT * FROM t UNION ALL SELECT * FROM c UNION ALL SELECT * FROM m
""")
print('pts raw', con.execute("select src, count(*) from pts group by 1 order by 2 desc").fetchall())

# catchtable has no coordinates -> attach via kakao_id join
con.execute("""
CREATE TABLE ct AS
SELECT 'x'::VARCHAR src, c.alias::VARCHAR pid, c.shop_name name, c.sido, c.sigungu, c.dong, c.address addr, c.food_kind cate,
  k.lat, k.lon,
  try_cast(c.rating AS DOUBLE) rating, 0 rating_cnt, coalesce(try_cast(c.review_cnt AS INT),0) reviews,
  coalesce(try_cast(c.online_bookable AS INT),0) reservable, coalesce(try_cast(c.waiting AS INT),0) waiting, 0 wait_cnt,
  try_cast(c.price_mid_10k AS DOUBLE) price,
  NULL::DOUBLE dako, try_cast(c.rating AS DOUBLE) cs_rating, try_cast(c.review_cnt AS INT) cs_reviews,
  coalesce(try_cast(c.online_bookable AS INT),0) cs_book, coalesce(try_cast(c.waiting AS INT),0) cs_wait,
  NULL::DOUBLE tb_rating, NULL::INT tb_reviews, 0 tb_wait, 0 tb_reserve,
  NULL::VARCHAR brand, c.menu_sample menu, c.tagline tagline, c.badges badges, c.phone phone
FROM read_parquet('/workspace/food_ontology_ext/data/catchtable_with_kakao.parquet') c
JOIN read_parquet('/workspace/kakaomap_food_db/data/kakaomap_food_master.parquet') k
  ON k.place_id = c.kakao_id
WHERE k.lat IS NOT NULL
""")
print('ct matched', con.execute("select count(*) from ct").fetchone())
con.execute("INSERT INTO pts SELECT * FROM ct")

con.execute("ALTER TABLE pts ADD COLUMN nn VARCHAR")
con.execute("ALTER TABLE pts ADD COLUMN gx INT")
con.execute("ALTER TABLE pts ADD COLUMN gy INT")
con.execute("UPDATE pts SET nn = regexp_replace(lower(coalesce(name,'')), '[^0-9a-z가-힣]', '', 'g')")
con.execute("UPDATE pts SET gx = CAST(floor(lat/0.002) AS INT), gy = CAST(floor(lon/0.002) AS INT)")
con.execute("DELETE FROM pts WHERE nn='' OR lat IS NULL OR lon IS NULL OR lat<33 OR lat>39.5 OR lon<124 OR lon>132")
con.execute("COPY pts TO '/workspace/fnb-curator/work/pts.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)")
print('pts final', con.execute("select src, count(*) from pts group by 1 order by 2 desc").fetchall())
print('distinct nn+grid', con.execute("select count(*) from (select distinct nn,gx,gy from pts)").fetchone())
print('elapsed', round(time.time()-t,1))
