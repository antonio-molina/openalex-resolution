CREATE TEMP TABLE ct_review_cases AS
WITH sampled_moves AS (
 SELECT 'proposed' AS outcome,r.rule,r.source,r.target,r.focal,
 CASE r.rule WHEN 'unique_recurring_team' THEN 'The byline name matches and at least two distinctive collaborators recur on separate papers.'
 WHEN 'competing_supported_subset' THEN 'A supported subset of tied profiles shares compatible names and evidence on separate papers.'
 ELSE 'The competing profile histories support a single surviving identity, to which the incoming byline is attached.'
 END AS explanation
 FROM ct_routes_standard r
 QUALIFY ROW_NUMBER() OVER(PARTITION BY r.rule ORDER BY FARM_FINGERPRINT(CONCAT('moves:',r.source)),r.source)<=15
), candidates AS (
 SELECT 'retained' AS outcome,
 CASE WHEN s.tied_count>1 THEN 'competing_candidates' ELSE r.status END AS rule,
 r.source,r.target,r.source AS focal,r.shared_collaborators,r.supporting_papers,
 CASE WHEN s.tied_count>1 THEN 'Multiple candidates had similarly strong evidence but the proposed group did not pass the direct comparison or final group checks.'
  WHEN r.status='orcid_conflict' THEN 'The profiles report different effective ORCIDs. No accepted correction or independently supported same-identity account resolution is available for this route.'
  ELSE CONCAT('The case remains separate under ',REPLACE(r.status,'_',' '),'.') END AS explanation
 FROM ct_ranked r LEFT JOIN ct_shortlist s USING(source,target)
 LEFT JOIN ct_routes_standard f ON f.source=r.source
 WHERE f.source IS NULL AND (s.tied_count>1 OR r.status IN ('same_paper_overlap','orcid_conflict','hold_or_explicit_separation'))
), declined AS (
 SELECT * EXCEPT(shared_collaborators,supporting_papers) FROM candidates
 QUALIFY DENSE_RANK() OVER(PARTITION BY rule ORDER BY FARM_FINGERPRINT(CONCAT('retained:',source)),source)<=12
 AND ROW_NUMBER() OVER(PARTITION BY source ORDER BY shared_collaborators DESC,supporting_papers DESC,target)<=5
)
SELECT * FROM sampled_moves UNION ALL SELECT * FROM declined
