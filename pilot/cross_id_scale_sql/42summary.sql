WITH decisions AS (
 SELECT w,k,reason FROM (__DECISION_UNION__)
), counts AS (
 SELECT reason,COUNT(*) AS bylines FROM decisions GROUP BY reason
), draft AS (
 SELECT COUNTIF(NOT batch_collision) AS accepted,COUNTIF(batch_collision) AS batch_declines,
 COUNT(DISTINCT IF(NOT batch_collision,profile_ref,NULL)) AS recipients
 FROM xid_draft
)
SELECT *, (SELECT ARRAY_AGG(STRUCT(reason,bylines) ORDER BY reason) FROM counts) AS candidate_outcomes,
 (SELECT SUM(bylines) FROM counts) AS counted_targets
FROM draft
