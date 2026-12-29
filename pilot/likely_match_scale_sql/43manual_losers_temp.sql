CREATE TEMP TABLE lm_manual_losers AS
WITH compared AS (
 SELECT k.*,a.source AS source_a,a.best.score AS score_a,b.source AS source_b,b.best.score AS score_b,
  COALESCE(a.target,k.a) AS result_a,COALESCE(b.target,k.b) AS result_b
 FROM lm_manual k LEFT JOIN lm_safe_names a ON k.a=a.source LEFT JOIN lm_safe_names b ON k.b=b.source
)
SELECT DISTINCT IF(source_b IS NULL OR (source_a IS NOT NULL AND (score_a<score_b OR (score_a=score_b AND source_a>source_b))),
 source_a,source_b) AS source
FROM compared WHERE result_a=result_b
