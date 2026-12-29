WITH totals AS (
 SELECT h.profile_ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT account) AS accounts
 FROM `__DEST__.merged_profile_history` h GROUP BY h.profile_ref
), expected AS (
 SELECT target,SUM(bylines)+ANY_VALUE(target_bylines) AS n FROM `__DEST__.account_merge_routes` GROUP BY target
)
SELECT COUNT(*) AS profiles,SUM(COALESCE(t.n,0)) AS bylines,
 COUNTIF(t.n IS DISTINCT FROM e.n OR t.n IS DISTINCT FROM t.works OR t.accounts!=1) AS errors
FROM totals t FULL JOIN expected e ON t.profile_ref=e.target
