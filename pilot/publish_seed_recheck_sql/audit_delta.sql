WITH holds AS (
 SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__BASE__.multiple_orcid_holds`
)
SELECT COUNT(*) AS positions,
       COUNT(DISTINCT TO_JSON_STRING(STRUCT(d.w,d.k,d.ts))) AS unique_positions,
       COUNT(DISTINCT d.profile_ref) AS profiles_touched,
       COUNTIF(d.profile_ref!=d.reviewed_profile_ref) AS rerouted,
       COUNTIF(a.profile_state IS DISTINCT FROM 'unresolved' OR a.profile_ref IS DISTINCT FROM d.previous_profile_ref
               OR d.previous_profile_ref=d.profile_ref OR h.work_id IS NOT NULL) AS invalid_source,
       COUNTIF(p.profile_state IS DISTINCT FROM 'grouped' OR p.profile_ref IS DISTINCT FROM d.profile_ref
               OR m.profile_ref IS NULL OR COALESCE(r.profile_ref,d.reviewed_profile_ref) IS DISTINCT FROM d.profile_ref
               OR retired.previous_ref IS NOT NULL) AS invalid_recipient,
       COUNTIF(d.raw_seed IS DISTINCT FROM d.seed OR d.seed=0 OR d.raw_name IS NULL OR TRIM(d.raw_name)=''
          OR d.name_operation NOT IN ('normalized_full_name','equivalent_name_tokens','initials_or_omitted_tokens')
          OR d.explanation IS DISTINCT FROM
             CONCAT('The OpenAlex author ID points to this profile. The byline name ',
                CASE d.name_operation WHEN 'normalized_full_name' THEN 'matches after normalization'
                     WHEN 'equivalent_name_tokens' THEN 'has equivalent name tokens'
                     ELSE 'agrees after matching initials or allowing omitted name parts' END,
                ' on work https://openalex.org/W',CAST(d.witness.w AS STRING),
                ', and those same two bylines report the same normalized raw affiliation.',
                IF(d.profile_ref!=d.reviewed_profile_ref,
                    ' That supporting byline now belongs to the surviving profile through its published redirect.','')))
          AS invalid_evidence
FROM `__DEST__.assignment_delta` d
LEFT JOIN `__BASE__.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING))
 AND a.source_updated_at=d.ts AND a.author_offset=d.k
LEFT JOIN holds h ON h.work_id=a.work_id AND h.source_updated_at=a.source_updated_at AND h.author_offset=a.author_offset
LEFT JOIN `__BASE__.authorship_assignments` p
 ON p.work_id=CONCAT('https://openalex.org/W',CAST(d.witness.w AS STRING))
 AND p.source_updated_at=d.witness.ts AND p.author_offset=d.witness.k
LEFT JOIN `__BASE__.group_profiles` m ON m.profile_ref=d.profile_ref
LEFT JOIN `__BASE__.profile_redirects` r ON r.previous_ref=d.reviewed_profile_ref
LEFT JOIN `__BASE__.profile_redirects` retired ON retired.previous_ref=d.profile_ref
