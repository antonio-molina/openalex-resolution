CREATE TEMP TABLE ct_final_routes AS
SELECT r.*,
 CASE rule
 WHEN 'unique_recurring_team' THEN 'The byline name matches and at least two distinctive collaborators recur on separate papers.'
 WHEN 'competing_supported_subset' THEN 'The merged profiles share compatible names and recurring collaborators on their own separate papers, with additional institutional or topic evidence.'
 ELSE 'The competing profiles share compatible names and recurring collaborators on separate papers. Their direct supporting evidence converges on one profile, which also matches the incoming byline.'
 END AS explanation,CAST([] AS ARRAY<STRING>) AS sources
FROM ct_routes_standard r
UNION ALL
SELECT p.bundle,p.focal,p.profile_ref AS source,p.survivor AS target,p.outcome AS rule,p.state AS source_state,
 t.state AS target_state,p.n AS moved_bylines,
 IF(p.origin='tied_profile_merge' AND p.profile_ref=p.focal,
  CONCAT(p.explanation,' The incoming byline shares the compatible name and recurring team and joins the resulting profile.'),
  p.explanation),p.sources
FROM ct_public_members p JOIN ct_public_guard b USING(bundle)
JOIN ct_profiles t ON t.profile_ref=p.survivor
WHERE b.safe AND p.profile_ref!=p.survivor
