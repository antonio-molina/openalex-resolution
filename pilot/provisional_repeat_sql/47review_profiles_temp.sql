CREATE TEMP TABLE review_profiles AS
WITH competition AS (
 SELECT s.case_id,c.profile_ref FROM review_selection s JOIN context_hits c USING(w,k)
 WHERE s.outcome='competing_existing_profiles'
 QUALIFY ROW_NUMBER() OVER(PARTITION BY s.case_id ORDER BY c.profile_ref)<=5
), kinds AS (
 SELECT case_id,considered_ref AS profile_ref FROM review_selection WHERE considered_ref IS NOT NULL
 UNION DISTINCT SELECT case_id,final_ref FROM review_selection WHERE outcome='provisional_group'
 UNION DISTINCT SELECT case_id,previous_ref FROM review_selection WHERE outcome='provisional_split'
 UNION DISTINCT SELECT s.case_id,c.profile_ref FROM review_selection s JOIN split_delta d USING(previous_ref)
 CROSS JOIN UNNEST(d.children) c WHERE s.outcome='provisional_split'
 UNION DISTINCT SELECT * FROM competition
), established AS (
 SELECT k.case_id,k.profile_ref,g.canonical_name,g.orcid,g.works,g.first_year,g.last_year,g.aliases_json
 FROM kinds k JOIN `__BASE__.group_profiles` g USING(profile_ref)
), provisional AS (
 SELECT k.case_id,k.profile_ref,g.canonical_name,g.orcid,g.works,g.first_year,g.last_year,g.aliases_json
 FROM kinds k JOIN `__BASE__.provisional_profiles` g USING(profile_ref)
 WHERE STARTS_WITH(k.profile_ref,'scitility-provisional:')
), all_profiles AS (
 SELECT * FROM established UNION ALL SELECT * FROM provisional
)
SELECT * FROM all_profiles
QUALIFY ROW_NUMBER() OVER(PARTITION BY case_id ORDER BY profile_ref)<=5
