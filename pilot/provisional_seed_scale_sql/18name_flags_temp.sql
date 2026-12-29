CREATE TEMP TABLE scale_name_flags AS
WITH focal AS (
 SELECT w,ARRAY_AGG(CAST(k AS FLOAT64) ORDER BY k) AS offsets
 FROM scale_core GROUP BY w
)
SELECT f.w,name_guard_v2(n.names,f.offsets) AS guarded_offsets
FROM focal f JOIN scale_raw_names n USING(w)
