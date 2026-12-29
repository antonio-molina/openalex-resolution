SELECT COUNT(*) AS rechecks,COUNT(DISTINCT FORMAT('%d:%d',w,k)) AS bylines,COUNT(DISTINCT ref) AS profiles
FROM (__RECHECK_UNION__)
