CREATE TEMP TABLE ct_review_positions AS
WITH needed AS (SELECT source AS profile_ref FROM ct_review_cases UNION DISTINCT SELECT target FROM ct_review_cases)
SELECT p.profile_ref,p.w,p.k,p.ts,p.block,p.state,p.account,h.published
FROM ct_histories p JOIN needed USING(profile_ref) JOIN `__WORKS__` h USING(w,ts)
QUALIFY ROW_NUMBER() OVER(PARTITION BY p.profile_ref ORDER BY h.published DESC,w DESC,k)<=5
