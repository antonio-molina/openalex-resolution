CREATE TEMP TABLE lm_preferred AS
WITH compared AS (
 SELECT source,choices[OFFSET(0)] AS best,choices[SAFE_OFFSET(1)] AS runner,ARRAY_LENGTH(choices) AS shown
 FROM lm_available
)
SELECT *,CASE
 WHEN shown=1 OR best.score>runner.score THEN TRUE
 WHEN best.same_account AND runner.same_account AND best.witness.r.block=runner.witness.r.block THEN TRUE
 WHEN best.same_id AND runner.same_id AND best.witness.r.seed=runner.witness.r.seed
      AND best.witness.r.block=runner.witness.r.block
      AND (best.name_refs<=40 OR (best.team AND runner.team) OR (best.aff AND runner.aff)) THEN TRUE
 ELSE FALSE END AS plausible_order
FROM compared
