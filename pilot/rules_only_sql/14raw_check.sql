SELECT COUNT(*) AS works,SUM(ARRAY_LENGTH(authors)) AS positions,
 COUNTIF(ARRAY_LENGTH(authors)!=n) AS errors
FROM raw_core
