SELECT (SELECT COUNT(*) FROM established_candidates) AS unique_candidate_proposals,
       (SELECT COUNT(*) FROM established_rejections) AS duplicate_guard_rejections,
       (SELECT COUNT(*) FROM established_candidates)-(SELECT COUNT(*) FROM established_rejections)-COUNT(*) AS multi_destination_deferrals,
       (SELECT COUNT(*) FROM (SELECT w,k FROM context_hits GROUP BY w,k HAVING COUNT(*)>1)) AS competing_positions,
       COUNT(*) AS attachments,COUNTIF(reason_code='same_orcid_compatible_name') AS orcid_attachments,
       COUNTIF(reason_code='same_seed_name_affiliation_topic') AS context_attachments,
       COUNT(DISTINCT profile_ref) AS profiles
FROM established_delta
