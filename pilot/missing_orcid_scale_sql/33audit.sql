WITH new_groups AS (SELECT DISTINCT profile_ref FROM m_delta WHERE NOT existing_group),
collisions AS (
 SELECT COUNT(*) AS n FROM new_groups g
 JOIN `singular-ally-404614.openalex_resolution_sept26_orcid_2014_2026_v1.author_profiles` a USING(profile_ref)
), invalid AS (
 SELECT COUNTIF(i.w IS NULL OR i.role!='target' OR i.valid_account IS NOT NULL OR i.gate!='eligible'
              OR i.profile_state!='unresolved' OR i.profile_ref IS DISTINCT FROM d.previous_profile_ref
              OR i.ts IS DISTINCT FROM d.ts OR i.profile_ref=d.profile_ref) AS invalid_source,
        COUNTIF(d.existing_group AND (p.role IS DISTINCT FROM 'anchor' OR p.profile_ref IS DISTINCT FROM d.profile_ref
              OR p.valid_account IS DISTINCT FROM REPLACE(g.orcid,'-',''))
              OR NOT d.existing_group AND p.role IS DISTINCT FROM 'target'
              OR p.w IS NULL OR p.block IS DISTINCT FROM d.normalized_name
              OR i.block IS DISTINCT FROM d.normalized_name OR p.ts IS DISTINCT FROM d.peer_ts
              OR d.w=d.peer_w OR i.doi=p.doi OR v.w IS NOT NULL OR pv.w IS NOT NULL
              OR LENGTH(d.explanation)=0 OR d.explanation IS NULL
              OR ARRAY_LENGTH(d.collaborators)<IF(d.rule='exact_raw_affiliation_and_team',2,3))
               AS invalid_evidence
 FROM m_delta d LEFT JOIN m_inventory i ON i.w=d.w AND i.k=d.k
 LEFT JOIN m_inventory p ON p.w=d.peer_w AND p.k=d.peer_k
 LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_orcid_2014_2026_v1.group_profiles` g
   ON g.profile_ref=p.profile_ref AND d.existing_group
 LEFT JOIN m_version_guards v ON v.w=d.w LEFT JOIN m_version_guards pv ON pv.w=d.peer_w
)
SELECT COUNT(*) AS changes,COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,ts,k))) AS unique_positions,
       COUNTIF(existing_group) AS attached,COUNTIF(NOT existing_group) AS clustered,
       COUNT(DISTINCT IF(existing_group,profile_ref,NULL)) AS touched_profiles,
       COUNT(DISTINCT IF(NOT existing_group,profile_ref,NULL)) AS new_profiles,
       COUNTIF(openalex_candidate_hint) AS cited_same_seed,
       COUNTIF(rule='exact_raw_affiliation_and_team') AS exact_affiliation,
       COUNTIF(rule='shared_raw_affiliation_phrase_and_team') AS phrase_affiliation,
       (SELECT IFNULL(SUM(target_count),0) FROM m_clique_policy WHERE decision='accepted') AS expected_changes,
       (SELECT n FROM collisions) AS collisions,
       (SELECT invalid_source FROM invalid) AS invalid_source,
       (SELECT invalid_evidence FROM invalid) AS invalid_evidence
FROM m_delta
