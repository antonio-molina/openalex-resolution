SELECT COUNT(*) AS evaluated_one_publication_rivals,
 COUNTIF(SAFE_CAST(JSON_VALUE(score,'$.points') AS INT64)>7
   OR SAFE_CAST(JSON_VALUE(score,'$.publications') AS INT64)>1
   OR JSON_VALUE(score,'$.kind') IS NOT NULL) AS invalid
FROM (__WEAK_SCORE_UNION__)
