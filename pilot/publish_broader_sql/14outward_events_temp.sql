CREATE TEMP TABLE bp_events_outward AS
SELECT p.w,p.k,p.ts,p.input_ref AS source,p.profile_ref AS target,p.state,
 COALESCE(a.rule,m.decision) AS rule,COALESCE(a.explanation,m.explanation) AS explanation,
 CASE WHEN a.w IS NOT NULL THEN TO_JSON_STRING(a) ELSE TO_JSON_STRING(m) END AS proof_json,2 AS phase
FROM `__OUTWARD_FINAL__` p LEFT JOIN `__OUTWARD_ATTACH__` a ON a.w=p.w AND a.k=p.k AND a.ts=p.ts
LEFT JOIN `__OUTWARD_MERGES__` m ON m.source=p.input_ref
WHERE p.input_ref!=p.profile_ref
