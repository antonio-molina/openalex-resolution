WITH scores AS (
 SELECT w,k,ref,SAFE_CAST(JSON_VALUE(score,'$.publications') AS INT64) AS publications,
 SAFE_CAST(JSON_VALUE(score,'$.points') AS INT64) AS points
 FROM xid_recheck_scores
), combined AS (
 SELECT r.w,r.k,r.ref,s.publications,s.points,s.ref AS scored_ref
 FROM (__RECHECK_UNION__) r LEFT JOIN scores s USING(w,k,ref)
)
SELECT COUNT(*) AS rechecks,COUNTIF(scored_ref IS NULL) AS missing_scores,
 COUNTIF(publications>1 OR points>7) AS bound_exceptions_reevaluated,
 (SELECT COUNTIF(pruned<0) FROM xid_recheck_decisions) AS invalid_remaining_bound,
 (SELECT COUNT(*) FROM xid_recheck_decisions) AS bylines,
 (SELECT COUNT(*) FROM xid_recheck_scores) AS actual
FROM combined
