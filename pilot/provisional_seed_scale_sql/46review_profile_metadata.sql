SELECT p.profile_ref,p.canonical_name,p.orcid,p.works,p.first_year,p.last_year
FROM scale_profiles p JOIN (
 SELECT DISTINCT UPPER(final_ref) AS profile_ref FROM scale_review_cases WHERE final_ref IS NOT NULL
) s USING(profile_ref)
ORDER BY p.profile_ref
