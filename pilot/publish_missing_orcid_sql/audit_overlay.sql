WITH matched AS (
 SELECT d.*,
        a.profile_ref AS previous_profile_ref,a.profile_state AS previous_state,
        a.work_id AS baseline_work_id,g.profile_state AS anchor_state,g.replay_review_state AS anchor_hold_state
 FROM `__DEST__.assignment_delta` d
 LEFT JOIN `__BASE__.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(d.work_num AS STRING))
 AND a.source_updated_at=d.source_updated_at AND a.author_offset=d.author_offset
 LEFT JOIN `__BASE__.group_profiles` g ON g.profile_ref=d.profile_ref
), encoded AS (
 SELECT *,TO_HEX(SHA256(CONCAT(__ARCHIVE_FIELDS__))) AS sig
 FROM matched
)
SELECT COUNT(*) AS n,
       __HASH_COLUMNS__,
       COUNTIF(baseline_work_id IS NULL OR previous_state IS DISTINCT FROM 'unresolved'
            OR previous_profile_ref=profile_ref) AS invalid_source,
       COUNTIF(existing_group AND (anchor_state IS DISTINCT FROM 'grouped'
               OR anchor_hold_state IS DISTINCT FROM 'no_additional_hold')) AS invalid_anchor,
       COUNTIF(NOT existing_group AND anchor_state IS NOT NULL) AS new_ref_collision,
       COUNTIF(NULLIF(TRIM(raw_name),'') IS NULL OR
            TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(raw_name,NFKC),r'\s+',' ')) IS DISTINCT FROM normalized_name)
            AS invalid_raw_name,
       COUNTIF(existing_group) AS attached,COUNTIF(NOT existing_group) AS clustered,
       COUNT(DISTINCT IF(existing_group,profile_ref,NULL)) AS touched_profiles,
       COUNT(DISTINCT IF(NOT existing_group,profile_ref,NULL)) AS new_profiles
FROM encoded
