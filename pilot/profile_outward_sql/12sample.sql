SELECT size_stratum,account_stratum,ANY_VALUE(cohort_population) AS population,COUNT(*) AS anchors,SUM(n) AS published_bylines
FROM po_anchors GROUP BY size_stratum,account_stratum ORDER BY size_stratum,account_stratum
