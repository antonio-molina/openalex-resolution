SELECT COUNT(*) AS positions,COUNTIF(NULLIF(TRIM(explanation),'') IS NULL) AS empty_explanations,
 COUNTIF(STARTS_WITH(reason_code,'broader_round10_')) AS broader_reason_codes
FROM `__DEST__.assignment_delta`
