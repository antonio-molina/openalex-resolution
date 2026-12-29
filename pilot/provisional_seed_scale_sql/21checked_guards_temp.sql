CREATE TEMP TABLE scale_checked_guards AS
WITH guard_rows AS (
 SELECT c.seed,c.w,c.k,
        c.held OR c.repeated OR COUNT(*) OVER(PARTITION BY c.w,c.seed)>1
          OR CAST(c.k AS FLOAT64) IN UNNEST(g.guarded_offsets) AS is_guarded
 FROM scale_core c JOIN scale_name_flags_native g USING(w)
)
SELECT seed,ARRAY_AGG(CONCAT(w,':',k) ORDER BY w,k) AS keys
FROM guard_rows WHERE is_guarded GROUP BY seed
