CREATE TEMP TABLE scale_name_flags_native AS
WITH focal AS (
 SELECT w,ARRAY_AGG(CAST(k AS FLOAT64) ORDER BY k) AS offsets
 FROM scale_core GROUP BY w
)
SELECT f.w,name_guard_native(ARRAY(
 SELECT TO_JSON_STRING([name,NORMALIZE_AND_CASEFOLD(name,NFKC),NORMALIZE(NORMALIZE_AND_CASEFOLD(name,NFKC),NFD)])
 FROM UNNEST(n.names) name WITH OFFSET j ORDER BY j
),f.offsets) AS guarded_offsets
FROM focal f JOIN scale_raw_names n USING(w)
