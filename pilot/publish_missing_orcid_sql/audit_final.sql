SELECT profile_state,reason_code,COUNT(*) AS positions,
       COUNTIF(reason_code IN ('attach_context_corroborated','cluster_context_corroborated')) AS changed,
       COUNTIF(explanation IS NULL OR TRIM(explanation)='' OR profile_ref IS NULL OR reason_code IS NULL) AS missing
FROM `__DEST__.authorship_assignments`
GROUP BY profile_state,reason_code ORDER BY profile_state,reason_code
