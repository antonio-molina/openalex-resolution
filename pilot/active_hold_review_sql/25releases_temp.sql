CREATE TEMP TABLE hold_release_overlay AS
SELECT profile_ref,reason_code AS previous_reason_code,held_bylines,decision,
 CASE WHEN decision='release_retraction_index_only'
  THEN 'The byline remains on its existing profile. The identity evidence was compatible, so the legacy retraction-index review flag was cleared.'
  ELSE 'The byline remains on its existing profile. The recorded names are compatible under the name-variation rules, so the attribution hold was cleared.'
 END AS final_explanation,
 TO_JSON_STRING(STRUCT(reason_code AS previous_reason_code,decision AS hold_review_decision,
   name_state AS name_verdict,forms AS checked_name_forms,operations AS name_operations,
   STRUCT(left_witness.raw_name AS raw_name,left_witness.w AS work_number,left_witness.k AS author_offset,
          left_witness.ts AS source_updated_at,left_witness.origin AS evidence_origin) AS left_name_witness,
   STRUCT(right_witness.raw_name AS raw_name,right_witness.w AS work_number,right_witness.k AS author_offset,
          right_witness.ts AS source_updated_at,right_witness.origin AS evidence_origin) AS right_name_witness)) AS review_evidence_json
FROM hold_review_decisions WHERE release_hold
