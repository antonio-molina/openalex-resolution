CREATE TEMP TABLE ct_histories AS
WITH refs AS (SELECT source AS profile_ref FROM ct_candidates UNION DISTINCT SELECT target FROM ct_candidates)
SELECT p.profile_ref,p.w,p.k,p.ts,p.paper,p.account,p.block,p.state,p.held
FROM `__FINAL__` p JOIN refs USING(profile_ref)
