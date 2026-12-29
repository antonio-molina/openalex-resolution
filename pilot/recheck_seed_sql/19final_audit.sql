WITH final_assignments AS (
 SELECT a.work_id,a.source_updated_at,a.author_offset,
        COALESCE(d.profile_ref,a.profile_ref) AS profile_ref,
        IF(d.w IS NULL,a.profile_state,'grouped') AS profile_state,
        IF(d.w IS NULL,a.reason_code,'attach_seed_name_raw_affiliation') AS reason_code,
        IF(d.w IS NULL,a.evidence,TO_JSON(STRUCT(
           d.seed AS openalex_author_number,d.target_name AS normalized_reported_name,d.peer_name AS normalized_peer_name,
           d.name_operation,CONCAT('https://openalex.org/W',CAST(d.witness.w AS STRING)) AS peer_work_id,
           d.witness.ts AS peer_source_updated_at,d.witness.k AS peer_author_offset,d.affiliation_offset,
           d.witness.affiliation_offset AS peer_affiliation_offset,d.reviewed_profile_ref,
           TO_HEX(d.affiliation_key) AS normalized_affiliation_key
        ))) AS evidence,
        COALESCE(d.explanation,a.explanation) AS explanation,d.w IS NOT NULL AS changed,
        a.profile_state IN ('held','grouped_on_hold') AND d.w IS NOT NULL AS changed_hold
 FROM `__RELEASE__.authorship_assignments` a LEFT JOIN seed_recheck_draft d
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING))
 AND a.source_updated_at=d.ts AND a.author_offset=d.k
)
SELECT COUNT(*) AS positions,COUNTIF(changed) AS changed,
       COUNTIF(profile_state IN ('grouped','grouped_on_hold')) AS grouped,
       COUNTIF(profile_state IN ('held','grouped_on_hold')) AS held,
       COUNTIF(profile_state='unresolved') AS unresolved,
       COUNTIF(changed_hold) AS changed_holds,
       COUNTIF(explanation IS NULL OR TRIM(explanation)='' OR profile_ref IS NULL OR reason_code IS NULL) AS missing
FROM final_assignments
