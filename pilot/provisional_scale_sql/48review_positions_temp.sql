CREATE TEMP TABLE review_positions AS
WITH member_keys AS (
 SELECT r.case_id,r.profile_ref,a.w,a.k,a.ts
 FROM review_profiles r JOIN inventory a USING(profile_ref)
), headers AS (
 SELECT member_row.case_id,member_row.profile_ref,member_row.w,member_row.k,member_row.ts,raw.publication_date
 FROM member_keys member_row JOIN `__RAW__` raw ON raw.id=CONCAT('https://openalex.org/W',CAST(member_row.w AS STRING)) AND raw.updated_date=member_row.ts
 QUALIFY ROW_NUMBER() OVER(PARTITION BY case_id,profile_ref ORDER BY raw.publication_date DESC,member_row.w,member_row.k)<=5
)
SELECT case_id,profile_ref,'recent' AS role,w,k,ts FROM headers
UNION ALL SELECT case_id,final_ref,'incoming',w,k,ts FROM review_selection
UNION ALL SELECT case_id,considered_ref,'established_witness',peer.* FROM review_selection WHERE peer.w IS NOT NULL
UNION ALL SELECT case_id,final_ref,'provisional_anchor',anchor.* FROM review_selection WHERE anchor.w IS NOT NULL
