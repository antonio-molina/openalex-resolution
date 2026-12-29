CREATE TEMP TABLE xid_history AS
SELECT ref, xhistory_prepare(ARRAY_AGG(payload ORDER BY w,k)) AS payload
FROM (__EVIDENCE_UNION__) WHERE peer GROUP BY ref
