SELECT COUNT(*) AS works,COUNT(DISTINCT w) AS distinct_works,SUM(n) AS positions,
 COUNTIF(NOT eligible OR w IS NULL OR y IS NULL OR y NOT BETWEEN 2014 AND 2026 OR doi IS NULL
         OR LENGTH(dispositions) IS DISTINCT FROM n) AS errors
FROM work_scope
