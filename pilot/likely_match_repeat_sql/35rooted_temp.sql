CREATE TEMP TABLE lm_rooted AS
SELECT * FROM lm_rooted_paths UNION ALL SELECT * FROM lm_fallback
