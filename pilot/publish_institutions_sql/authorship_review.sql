WITH by_author AS (
 SELECT work_id,source_updated_at,author_offset,COUNT(*) AS explicit_affiliation_claims,
  COUNTIF(affiliation_state='proposed') AS proposed_affiliations,
  COUNTIF(affiliation_state='held') AS held_affiliations,
  COUNTIF(affiliation_state='unresolved') AS unresolved_affiliations
 FROM `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.affiliation_decisions`
 GROUP BY work_id,source_updated_at,author_offset
)
SELECT a.work_id,a.source_updated_at,a.author_offset,a.slice_end,a.disposition,a.profile_state,a.profile_ref,
 IFNULL(d.explicit_affiliation_claims,0) AS explicit_affiliation_claims,
 IFNULL(d.proposed_affiliations,0) AS proposed_affiliations,IFNULL(d.held_affiliations,0) AS held_affiliations,
 IFNULL(d.unresolved_affiliations,0) AS unresolved_affiliations,d.work_id IS NULL AS missing_affiliation_evidence
FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.authorship_assignments` a
JOIN `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.work_decisions` w
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(w.work_num AS STRING)) AND a.source_updated_at=w.source_updated_at
LEFT JOIN by_author d ON a.work_id=d.work_id AND a.source_updated_at=d.source_updated_at AND a.author_offset=d.author_offset
