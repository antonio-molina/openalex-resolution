CREATE TEMP TABLE bp_assignment_delta AS
WITH events AS (
 SELECT w,k,ts,source,target,rule,explanation,proof_json,phase FROM bp_events_conv
 UNION ALL SELECT w,k,ts,source,target,rule,explanation,proof_json,phase FROM bp_events_outward
 UNION ALL SELECT w,k,ts,source,target,rule,explanation,proof_json,phase FROM bp_events_adaptive
 UNION ALL SELECT w,k,ts,source,target,rule,explanation,proof_json,phase FROM bp_events_broader
 UNION ALL SELECT w,k,ts,source,target,rule,explanation,proof_json,phase FROM bp_events8
 UNION ALL SELECT w,k,ts,source,target,rule,explanation,proof_json,phase FROM bp_events9
 UNION ALL SELECT w,k,ts,source,target,rule,explanation,proof_json,phase FROM bp_events10
), history AS (
 SELECT *,
 LAG(target) OVER(PARTITION BY w,k,ts ORDER BY phase) AS prior_target,
 COUNT(*) OVER(PARTITION BY w,k,ts,phase) AS phase_duplicates
 FROM events
), last_event AS (
 SELECT w,k,ts,
 ARRAY_AGG(STRUCT(source,target,rule,explanation,proof_json,phase) ORDER BY phase DESC LIMIT 1)[OFFSET(0)] AS last,
 ARRAY_AGG(source ORDER BY phase LIMIT 1)[OFFSET(0)] AS initial_ref,
 COUNTIF(prior_target IS NOT NULL AND source!=prior_target OR phase_duplicates!=1
         OR target IS NULL OR NULLIF(TRIM(explanation),'') IS NULL OR rule IS NULL) AS invalid_history
 FROM history GROUP BY w,k,ts
)
SELECT CONCAT('https://openalex.org/W',e.w) AS work_id,e.ts AS source_updated_at,e.k AS author_offset,
 e.initial_ref AS previous_ref,e.last.target AS profile_ref,
 p.state AS profile_state,CONCAT('broader_round10_',e.last.rule) AS reason_code,
 TO_JSON(STRUCT(e.last.phase AS resolution_stage,e.last.source AS previous_profile_ref,
  e.last.target AS recipient_ref,PARSE_JSON(e.last.proof_json) AS supporting_evidence)) AS evidence,
 e.last.explanation,
 e.invalid_history+CAST(p.profile_ref IS DISTINCT FROM e.last.target AS INT64) AS invalid
FROM last_event e LEFT JOIN `__FINAL10__` p USING(w,k,ts)
