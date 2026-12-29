CREATE TEMP TABLE lm_direct_conflicts AS
WITH source_positions AS (
 SELECT a.source,a.target,p.w,p.k FROM lm_mapped a JOIN lm_positions p ON p.ref=a.source
 WHERE a.constraint_result='eligible'
)
SELECT DISTINCT a.source,a.target
FROM source_positions a JOIN lm_positions p ON p.ref=a.target AND p.w=a.w AND p.k!=a.k
