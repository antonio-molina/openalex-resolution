SELECT a.* REPLACE(
 COALESCE(r.profile_ref,a.profile_ref) AS profile_ref,
 COALESCE(r.target_state,IF(a.profile_state='grouped_on_hold','grouped',a.profile_state)) AS profile_state,
 CASE WHEN r.previous_ref IS NOT NULL THEN CONCAT('likely_match_',r.rule)
  WHEN a.profile_state='grouped_on_hold' THEN 'likely_match_legacy_hold_lifted'
  ELSE a.reason_code END AS reason_code,
 CASE WHEN r.previous_ref IS NOT NULL THEN TO_JSON(STRUCT(
   r.previous_ref AS previous_profile_ref,r.profile_ref AS recipient_ref,
   r.score,r.runner_score,r.signals,r.support,r.signal,r.witness_profile,r.incoming,r.supporting,
   IF(a.profile_state='grouped_on_hold',a.reason_code,NULL) AS previous_hold_reason))
  WHEN a.profile_state='grouped_on_hold' THEN TO_JSON(STRUCT(a.reason_code AS previous_hold_reason,
   a.evidence AS reviewed_hold_evidence))
  ELSE a.evidence END AS evidence,
 COALESCE(r.explanation,IF(a.profile_state='grouped_on_hold',
  'The legacy hold was lifted for matching. No stronger compatible assignment displaced the existing profile.',
  a.explanation)) AS explanation)
FROM `__BASE__.authorship_assignments` a
LEFT JOIN `__DEST__.profile_route_delta` r ON a.profile_ref=r.previous_ref
