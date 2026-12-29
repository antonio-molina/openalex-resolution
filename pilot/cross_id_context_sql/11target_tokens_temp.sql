CREATE TEMP TABLE xctx_target_tokens AS
SELECT f.w,f.k,f.ts,f.cohort,f.y
FROM `__FRAME__` f JOIN UNNEST([__TARGETS__]) p USING(w,k)
