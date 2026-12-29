SELECT a.* REPLACE(
 IF(r.previous_ref IS NULL,a.profile_ref,r.profile_ref) AS profile_ref,
 IF(r.previous_ref IS NULL OR STARTS_WITH(r.profile_ref,'scitility-provisional:'),a.profile_state,'grouped') AS profile_state,
 IF(r.previous_ref IS NULL,a.reason_code,CONCAT('equilibrium_',d.method)) AS reason_code,
 IF(r.previous_ref IS NULL,a.evidence,TO_JSON(STRUCT(
   r.previous_ref AS previous_profile_ref,r.profile_ref AS recipient_ref,d.round_number AS decision_round,
   d.decision_id AS decision_id,PARSE_JSON(d.evidence_json,wide_number_mode=>'round') AS reviewed_evidence))) AS evidence,
 IF(r.previous_ref IS NULL,a.explanation,d.explanation) AS explanation)
FROM `__BASE__.authorship_assignments` a
LEFT JOIN `__DEST__.profile_route_delta` r ON a.profile_ref=r.previous_ref
LEFT JOIN `__DEST__.route_decisions` d USING(decision_id)
