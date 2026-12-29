WITH candidates AS (
 SELECT a.work_id,a.source_updated_at,a.author_offset,a.profile_ref AS baseline_ref,
        a.profile_state AS baseline_state,a.reason_code AS baseline_reason,
        a.evidence AS baseline_evidence,a.explanation AS baseline_explanation,
        d.profile_ref,d.explanation,COALESCE(d.reason_code,u.reason_code) AS reason_code,
        d.rule,d.normalized_name,d.peer_w,d.peer_source_updated_at,d.peer_k,
        d.affiliation_offset,d.peer_affiliation_offset,d.collaborators_json,d.openalex_candidate_hint
 FROM `__BASE__.authorship_assignments` a
 LEFT JOIN `__DEST__.assignment_delta` d
   ON a.work_id=CONCAT('https://openalex.org/W',CAST(d.work_num AS STRING))
   AND a.source_updated_at=d.source_updated_at AND a.author_offset=d.author_offset
 LEFT JOIN `__DEST__.unresolved_reasons` u
   ON a.work_id=u.work_id AND a.source_updated_at=u.source_updated_at AND a.author_offset=u.author_offset
)
SELECT c.work_id,c.source_updated_at,c.author_offset,COALESCE(c.profile_ref,c.baseline_ref) AS profile_ref,
       IF(c.profile_ref IS NULL,c.baseline_state,'grouped') AS profile_state,
       COALESCE(c.reason_code,c.baseline_reason) AS reason_code,
       IF(c.reason_code IS NULL,TO_JSON(c.baseline_evidence),TO_JSON(STRUCT(
         c.normalized_name AS normalized_name,
         IF(c.peer_w IS NULL,NULL,CONCAT('https://openalex.org/W',CAST(c.peer_w AS STRING))) AS peer_work_id,
         c.peer_source_updated_at,c.peer_k AS peer_author_offset,c.rule,
         c.affiliation_offset,c.peer_affiliation_offset,JSON_VALUE_ARRAY(c.collaborators_json) AS collaborators,
         c.openalex_candidate_hint))) AS evidence,
       COALESCE(c.explanation,__REVIEWED_EXPLANATION__) AS explanation
FROM candidates c
