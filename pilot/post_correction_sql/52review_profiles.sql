WITH refs AS (
 SELECT ref_a AS profile_ref FROM corrected_review_selection
 UNION DISTINCT SELECT ref_b FROM corrected_review_selection WHERE ref_b IS NOT NULL
)
SELECT p.profile_ref,COALESCE(e.canonical_name,p.canonical_name) AS canonical_name,e.positions,e.established,e.accounts,e.names,p.orcid,
 p.works,p.first_year,p.last_year,p.aliases_json
FROM refs r JOIN `__BASE__.author_profiles` p USING(profile_ref)
LEFT JOIN corrected_profile_evidence e USING(profile_ref)
