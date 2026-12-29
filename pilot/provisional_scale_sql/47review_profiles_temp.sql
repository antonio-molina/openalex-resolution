CREATE TEMP TABLE review_profiles AS
WITH kind AS (
 SELECT case_id,considered_ref AS profile_ref FROM review_selection WHERE considered_ref IS NOT NULL
 UNION DISTINCT
 SELECT s.case_id,c.profile_ref FROM review_selection s JOIN context_hits c USING(w,k)
 WHERE s.outcome='competing_existing_profiles'
 QUALIFY ROW_NUMBER() OVER(PARTITION BY s.case_id ORDER BY c.profile_ref)<=5
)
SELECT k.case_id,k.profile_ref,g.canonical_name,g.orcid,g.works,g.first_year,g.last_year,g.aliases_json
FROM kind k JOIN `__BASE__.group_profiles` g USING(profile_ref)
