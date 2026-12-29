CREATE TEMP TABLE ct_assignment_delta AS
SELECT p.w,p.k,p.ts,p.profile_ref AS prior_ref,
 COALESCE(r.target,p.profile_ref) AS profile_ref,COALESCE(r.target_state,p.state) AS profile_state,
 p.account AS prior_effective_orcid,IF(c.w IS NULL,p.account,NULL) AS effective_orcid,c.raw_orcid,
 COALESCE(r.rule,'verified_orcid_position_correction') AS reason_code,
 CASE WHEN r.source IS NOT NULL AND c.w IS NOT NULL THEN CONCAT(r.explanation,' ',c.explanation)
 ELSE COALESCE(r.explanation,c.explanation) END AS explanation,
 ARRAY_CONCAT(IFNULL(r.sources,[]),IFNULL(c.sources,[])) AS public_sources
FROM ct_histories p LEFT JOIN ct_final_routes r ON p.profile_ref=r.source
LEFT JOIN ct_corrections c ON (p.w,p.k,p.ts,p.profile_ref,p.account)=(c.w,c.k,c.ts,c.profile_ref,c.prior_effective_orcid)
WHERE r.source IS NOT NULL OR c.w IS NOT NULL
