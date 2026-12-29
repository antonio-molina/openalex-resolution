WITH histories AS (
 SELECT ref,COUNT(*) AS actual,COUNT(DISTINCT FORMAT('%d:%d',w,k)) AS distinct_actual
 FROM (__EVIDENCE_UNION__) WHERE peer GROUP BY ref
)
SELECT COUNTIF(p.bylines IS DISTINCT FROM h.actual OR h.actual IS DISTINCT FROM h.distinct_actual)
 AS incomplete_histories
FROM xid_wanted w JOIN xid_profiles p USING(ref) LEFT JOIN histories h USING(ref)
