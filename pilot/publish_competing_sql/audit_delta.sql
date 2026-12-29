WITH holds AS (
 SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__BASE__.multiple_orcid_holds`
), targets AS (
 SELECT d.*,CONCAT('https://openalex.org/W',CAST(work_num AS STRING)) AS work_id
 FROM `__DEST__.assignment_delta` d
)
SELECT COUNT(*) AS positions,
       COUNTIF(a.profile_ref IS DISTINCT FROM d.previous_ref OR
          a.profile_state IS DISTINCT FROM IF(d.reason_code='attach_after_profile_merge','unresolved','grouped')
          OR d.reason_code NOT IN ('attach_after_profile_merge','profile_fragment_merged')
          OR d.previous_ref=d.profile_ref OR TRIM(d.explanation)='') AS bad_baseline,
       COUNTIF(h.work_id IS NOT NULL) AS explicit_holds,
       COUNTIF((d.reason_code='profile_fragment_merged' AND r.profile_ref IS DISTINCT FROM d.profile_ref)
               OR s.previous_ref IS NOT NULL) AS bad_redirect,
       COUNT(*)-COUNT(DISTINCT TO_JSON_STRING(STRUCT(d.work_num,d.source_updated_at,d.author_offset))) AS duplicate_positions,
       COUNTIF(d.reason_code='attach_after_profile_merge') AS appended,
       COUNTIF(d.reason_code='profile_fragment_merged') AS relocated
FROM targets d LEFT JOIN `__BASE__.authorship_assignments` a USING(work_id,source_updated_at,author_offset)
LEFT JOIN holds h USING(work_id,source_updated_at,author_offset)
LEFT JOIN `__DEST__.profile_redirects` r ON r.previous_ref=d.previous_ref
LEFT JOIN `__DEST__.profile_redirects` s ON s.previous_ref=d.profile_ref
