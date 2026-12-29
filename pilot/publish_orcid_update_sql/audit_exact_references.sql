WITH matched AS (
 SELECT d.profile_ref,d.is_new,d.orcid,d.canonical_name,d.work_num,b.profile_state,b.profile_ref AS baseline_ref,
        b.work_id,b.source_updated_at,b.author_offset,g.canonical_name AS group_name,g.orcid AS group_orcid,
        g.replay_review_state
 FROM `__DEST__.assignment_delta_exact` d
 LEFT JOIN `__BASE__.authorship_assignments` b
   ON b.work_id=CONCAT('https://openalex.org/W',CAST(d.work_num AS STRING))
     AND b.source_updated_at=d.source_updated_at AND b.author_offset=d.author_offset
 LEFT JOIN `__BASE__.group_profiles` g ON d.profile_ref=g.profile_ref
), signatures AS (
 SELECT *,TO_HEX(SHA256(CONCAT(CAST(work_num AS STRING),':',CAST(author_offset AS STRING),':',UPPER(baseline_ref))))
          AS ref_hash
 FROM matched
)
SELECT COUNT(*) AS rows_joined,COUNTIF(work_id IS NULL OR profile_state IS DISTINCT FROM 'unresolved'
              OR baseline_ref=profile_ref) AS invalid_source,
       COUNTIF(is_new AND group_orcid IS NOT NULL) AS new_ref_collision,
       COUNTIF(NOT is_new AND (group_name IS DISTINCT FROM canonical_name OR
              REPLACE(group_orcid,'-','') IS DISTINCT FROM orcid OR
              replay_review_state IS DISTINCT FROM 'no_additional_hold')) AS invalid_anchor,
       COUNTIF(is_new) AS clustered,COUNTIF(NOT is_new) AS attached,
       COUNT(DISTINCT IF(is_new,profile_ref,NULL)) AS new_profiles,
       COUNT(DISTINCT IF(NOT is_new,profile_ref,NULL)) AS existing_profiles,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(ref_hash,1,15)) AS INT64)) AS ref_h1,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(ref_hash,16,15)) AS INT64)) AS ref_h2,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(ref_hash,31,15)) AS INT64)) AS ref_h3,
       BIT_XOR(CAST(CONCAT('0x',SUBSTR(ref_hash,46,15)) AS INT64)) AS ref_h4
FROM signatures
