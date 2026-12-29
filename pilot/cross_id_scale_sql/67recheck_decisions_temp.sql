CREATE TEMP TABLE xid_recheck_decisions AS
WITH parsed AS (
 SELECT w,k,ref,held,established,conflicting_accounts,
 SAFE_CAST(JSON_VALUE(score,'$.points') AS INT64) AS points,
 SAFE_CAST(JSON_VALUE(score,'$.publications') AS INT64) AS publications,JSON_VALUE(score,'$.kind') AS kind,
 JSON_VALUE(score,'$.duplicate')='true' AS duplicate,JSON_VALUE(score,'$.conflict')='true' AS conflict,
 JSON_QUERY(score,'$.components') AS components,JSON_QUERY(score,'$.proof') AS proof
 FROM xid_recheck_scores
), affected AS (SELECT w,k,COUNT(*) AS reevaluated FROM parsed GROUP BY w,k),
 scores AS (
 SELECT s.* FROM (__SCORE_UNION__) s JOIN affected USING(w,k) UNION ALL SELECT * FROM parsed
), ranked AS (
 SELECT w,k,COUNT(*) AS plausible,
 ARRAY_AGG(STRUCT(ref,points,publications,kind,NOT established OR held OR conflicting_accounts AS blocked,
   components,proof) ORDER BY points DESC,ref LIMIT 2) AS ranked
 FROM scores WHERE publications>0 AND ((NOT duplicate AND NOT conflict) OR held OR conflicting_accounts)
 GROUP BY w,k
), joined AS (
 SELECT d.w,d.k,d.candidates,IFNULL(r.plausible,0) AS plausible,r.ranked[SAFE_OFFSET(0)] AS best,
 r.ranked[SAFE_OFFSET(1)] AS rival,d.pruned-a.reevaluated AS pruned
 FROM affected a JOIN (__DECISION_UNION__) d USING(w,k) LEFT JOIN ranked r USING(w,k)
)
SELECT w,k,candidates,plausible,best,rival,pruned,
 IF(pruned>0,GREATEST(IFNULL(rival.points,0),7),rival.points) AS runner_up_bound,
 pruned>0 AND IFNULL(rival.points,0)<7 AS bound_used,
 CASE WHEN best.kind IS NULL THEN 'insufficient_independent_corroboration'
      WHEN best.blocked THEN 'leading_profile_unavailable_as_anchor'
      WHEN best.points-IF(pruned>0,GREATEST(IFNULL(rival.points,0),7),rival.points)<3
          THEN 'competing_profiles_without_clear_lead'
      ELSE best.kind END AS reason
FROM joined
