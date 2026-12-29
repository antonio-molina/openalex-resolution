CREATE TEMP TABLE bp_events_conv AS
SELECT p.w,p.k,p.ts,p.previous_ref AS source,p.profile_ref AS target,p.profile_state AS state,
 r.rule,p.final_explanation AS explanation,TO_JSON_STRING(r) AS proof_json,1 AS phase
FROM `__CONV_FINAL__` p JOIN `__CONV_ROUTES__` r ON r.source=p.previous_ref
WHERE p.merged AND p.profile_ref=r.target
