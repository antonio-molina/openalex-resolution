WITH final_assignments AS (
 SELECT a.work_id,a.source_updated_at,a.author_offset,COALESCE(d.profile_ref,a.profile_ref) AS profile_ref,
        IF(d.profile_ref IS NULL,a.profile_state,'grouped') AS profile_state,
        COALESCE(d.reason_code,a.reason_code) AS reason_code,
        IF(d.profile_ref IS NULL,a.evidence,TO_JSON(STRUCT(
          d.seed AS openalex_author_number,d.target_name AS normalized_reported_name,d.peer_name AS normalized_peer_name,
          d.name_operation,CONCAT('https://openalex.org/W',CAST(d.witness.w AS STRING)) AS peer_work_id,
          d.witness.ts AS peer_source_updated_at,d.witness.k AS peer_author_offset,d.affiliation_offset,
          d.witness.affiliation_offset AS peer_affiliation_offset))) AS evidence,
        COALESCE(d.explanation,a.explanation) AS explanation,d.profile_ref IS NOT NULL AS changed
 FROM `singular-ally-404614.openalex_resolution_sept26_missing_orcid_2014_2026_v1.authorship_assignments` a
 LEFT JOIN p2_delta d ON a.work_id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING))
    AND a.source_updated_at=d.ts AND a.author_offset=d.k
)
SELECT COUNT(*) AS positions,COUNTIF(changed) AS changed,
       COUNTIF(profile_state='unresolved') AS unresolved,
       COUNTIF(profile_state IN ('held','grouped_on_hold')) AS held,
       COUNTIF(profile_state='grouped' OR profile_state='grouped_on_hold') AS grouped,
       COUNTIF(explanation IS NULL OR TRIM(explanation)='' OR profile_ref IS NULL OR reason_code IS NULL) AS missing
FROM final_assignments
