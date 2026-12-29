WITH rated AS (
 SELECT e.a,e.b,e.best.strength,e.best.reason,
 likely_name_guard(TO_JSON_STRING(STRUCT(p.names AS a,q.names AS b))) AS verdict
 FROM ar_e__R__ e JOIN ar_p__P__ p ON p.ref=e.a JOIN ar_p__P__ q ON q.ref=e.b
 WHERE e.constraint_result='incompatible_or_unconfirmed_names'
)
SELECT verdict,COUNT(*) AS edges,COUNT(DISTINCT a) AS distinct_sources,
 COUNT(DISTINCT IF(strength=100,a,NULL)) AS sources_with_same_effective_orcid,
 COUNT(DISTINCT IF(strength>=65,a,NULL)) AS sources_with_strong_context
FROM rated GROUP BY verdict ORDER BY edges DESC
