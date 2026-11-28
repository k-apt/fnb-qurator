import duckdb, time
con=duckdb.connect()
con.execute("SET memory_limit='600MB'; SET threads=1; SET temp_directory='/workspace/fnb-curator/work/duck'; SET preserve_insertion_order=false;")
t=time.time()
con.execute("""
CREATE TABLE yr AS
SELECT regexp_replace(lower(coalesce(사업장명,'')), '[^0-9a-z가-힣]', '', 'g') nn,
  CAST(floor(try_cast(위도 AS DOUBLE)/0.002) AS INT) gx,
  CAST(floor(try_cast(경도 AS DOUBLE)/0.002) AS INT) gy,
  min(try_cast(left(인허가일자,4) AS INT)) y0,
  count(*) cnt
FROM read_parquet('/workspace/localdata_food_db/data/localdata_food_master.parquet')
WHERE 위도 IS NOT NULL AND 인허가일자 IS NOT NULL AND (영업상태명 IS NULL OR 영업상태명 LIKE '%영업%')
GROUP BY 1,2,3
""")
con.execute("COPY yr TO '/workspace/fnb-curator/work/years.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)")
print(con.execute("select count(*), avg(y0) from yr").fetchone(), round(time.time()-t,1))
