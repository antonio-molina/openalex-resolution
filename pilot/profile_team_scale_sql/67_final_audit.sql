WITH profile_routes AS (
 SELECT COUNT(*) AS net_profiles_retired,COUNT(DISTINCT r.source) AS unique_sources,
  COUNTIF(r.source_state='grouped') AS established_refs_retired,COUNTIF(s.held OR t.held) AS held_profiles_moved,
  COUNTIF(d.source IS NOT NULL OR r.source=r.target) AS route_chains,COUNTIF(s.profile_ref IS NULL OR t.profile_ref IS NULL) AS unknown_refs,
  SUM(r.moved_bylines) AS moved_bylines,
  SUM(IF(r.source_state='provisional' AND r.target_state='grouped',r.moved_bylines,0)) AS newly_established_bylines
 FROM ct_final_routes r LEFT JOIN ct_profiles s ON s.profile_ref=r.source LEFT JOIN ct_profiles t ON t.profile_ref=r.target
 LEFT JOIN ct_final_routes d ON d.source=r.target
), audits AS (
 SELECT COUNT(*) AS updated_positions,
  COUNTIF(prior_ref!=profile_ref) AS observed_moves,
  COUNTIF(prior_effective_orcid IS NOT NULL AND effective_orcid IS NULL) AS corrected_positions,
  COUNTIF(explanation IS NULL OR LENGTH(TRIM(explanation))=0) AS missing_explanations
 FROM ct_assignment_delta
), duplicates AS (
 SELECT COUNT(*) AS duplicate_positions FROM (
  SELECT w,k,ts,COUNT(*) AS n FROM ct_assignment_delta GROUP BY w,k,ts HAVING n!=1)
), proofs AS (
 SELECT COUNTIF(ARRAY_LENGTH(attachments)>0 OR ARRAY_LENGTH(rival_merges)>0 OR ARRAY_LENGTH(sources)>0) AS explained_routes,
  COUNT(*) AS route_explanations FROM ct_route_evidence
)
SELECT *,
 ARRAY(SELECT AS STRUCT rule,COUNT(*) AS retired_refs,SUM(moved_bylines) AS moved_bylines
   FROM ct_final_routes GROUP BY rule ORDER BY rule) AS lanes,
 (SELECT COUNT(*) FROM ct_corrections) AS expected_corrections,
 (SELECT COUNT(DISTINCT source) FROM ct_shortlist WHERE tied_count>1) AS tied_focals,
 (SELECT COUNT(DISTINCT source) FROM ct_rival_checked WHERE ARRAY_LENGTH(direct_proof)>0 AND status='eligible') AS directly_supported_tied_focals
FROM profile_routes CROSS JOIN audits CROSS JOIN duplicates CROSS JOIN proofs
