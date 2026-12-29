SELECT COUNT(*) AS positions,COUNTIF(NULLIF(TRIM(a.explanation),'') IS NULL) AS empty_explanations,
 COUNTIF(STARTS_WITH(a.reason_code,'equilibrium_')) AS updated_explanations
FROM `__DEST__.authorship_assignments` a
